"""
EXIF & Fotoğraf Analizcisi - Python Arka Plan Araç Sınıfı
Pillow (PIL) ve PyQt6 kullanarak fotoğraf üstverilerini (EXIF, GPS, kamera, pozlama)
derinlemesine çıkarır, Google Haritalar entegrasyonu sağlar ve şık PDF raporları üretir.
"""

import os
import io
import time
import json
import base64
import hashlib
import datetime
import webbrowser
from typing import Dict, Any, Optional, Tuple, List
from PIL import Image, ExifTags
import webview


# EXIF Sözlükleri ve İnsan Tarafından Okunabilir Eşleştirmeler
EXPOSURE_PROGRAMS = {
    0: "Tanımsız",
    1: "Manuel",
    2: "Normal Program (P)",
    3: "Diyafram Öncelikli (Av/A)",
    4: "Enstantane Öncelikli (Tv/S)",
    5: "Yaratıcı Program (Geniş Alan Derinliği)",
    6: "Aksiyon Programı (Hızlı Enstantane)",
    7: "Portre Modu (Arka Plan Bulanık)",
    8: "Manzara Modu (Derin Netlik)",
}

METERING_MODES = {
    0: "Bilinmiyor",
    1: "Ortalama (Average)",
    2: "Merkez Ağırlıklı Ortalama",
    3: "Noktasal (Spot)",
    4: "Çok Noktalı (Multi-Spot)",
    5: "Çok Segmentli (Matris / Değerlendirmeli)",
    6: "Kısmi (Partial)",
    255: "Diğer",
}

WHITE_BALANCE_MODES = {
    0: "Otomatik Beyaz Dengesi (AWB)",
    1: "Manuel Beyaz Dengesi",
}

SCENE_CAPTURE_TYPES = {
    0: "Standart",
    1: "Manzara",
    2: "Portre",
    3: "Gece Sahnesi",
}

ORIENTATIONS = {
    1: "Yatay (Normal - 0°)",
    2: "Yatay Çevrilmiş (Ayna)",
    3: "180° Ters Çevrilmiş",
    4: "Dikey Çevrilmiş",
    5: "90° Saat Yönü Ters + Dikey",
    6: "90° Saat Yönünde Döndürülmüş",
    7: "90° Saat Yönü + Dikey",
    8: "90° Saatin Tersi Yönünde Döndürülmüş",
}

COLOR_SPACES = {
    1: "sRGB",
    2: "Adobe RGB",
    65535: "Kalibre Edilmemiş / Geniş Renk Uzayı (Uncalibrated)",
}


class Tool:
    """EXIF & Fotoğraf Üstveri Analizcisi."""

    def __init__(self):
        pass

    def select_and_analyze_file(self) -> Dict[str, Any]:
        """
        Sistem dosya seçici penceresini açar ve seçilen fotoğrafı analiz eder.
        """
        try:
            if not webview.windows:
                return {"success": False, "error": "Uygulama penceresi bulunamadı."}

            window = webview.windows[0]
            file_types = (
                "Desteklenen Fotoğraflar (*.jpg;*.jpeg;*.png;*.webp;*.tiff;*.tif;*.heic;*.dng;*.cr2;*.nef;*.arw)",
                "JPEG Fotoğraflar (*.jpg;*.jpeg)",
                "PNG / WEBP Görseller (*.png;*.webp)",
                "RAW & TIFF Fotoğraflar (*.tiff;*.tif;*.dng;*.cr2;*.nef;*.arw)",
                "Tüm Dosyalar (*.*)",
            )

            chosen = window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=file_types,
            )

            if not chosen:
                return {"success": False, "cancelled": True}

            file_path = chosen[0] if isinstance(chosen, (list, tuple)) else chosen
            if not os.path.isfile(file_path):
                return {"success": False, "error": "Seçilen dosya bulunamadı."}

            return self.analyze_file_path(file_path)

        except Exception as e:
            return {"success": False, "error": f"Dosya seçilirken hata: {str(e)}"}

    def analyze_image_data(self, data_url: str, file_name: str = "yuklenen_gorsel.jpg") -> Dict[str, Any]:
        """
        Base64 kodlanmış görsel verisini (sürükle-bırak veya panodan yapıştırılan) analiz eder.
        """
        try:
            if "," in data_url:
                header, base64_data = data_url.split(",", 1)
            else:
                base64_data = data_url

            bytes_data = base64.b64decode(base64_data)
            return self._extract_metadata_from_bytes(bytes_data, file_name=file_name, file_path=None)

        except Exception as e:
            return {"success": False, "error": f"Görsel verisi çözümlenirken hata: {str(e)}"}

    def analyze_file_path(self, file_path: str) -> Dict[str, Any]:
        """
        Doğrudan yerel dosya yolundan fotoğrafı okur ve ayrıntılı analiz üretir.
        """
        try:
            if not os.path.isfile(file_path):
                return {"success": False, "error": "Dosya bulunamadı."}

            with open(file_path, "rb") as f:
                bytes_data = f.read()

            file_name = os.path.basename(file_path)
            return self._extract_metadata_from_bytes(bytes_data, file_name=file_name, file_path=file_path)

        except Exception as e:
            return {"success": False, "error": f"Fotoğraf okunurken hata: {str(e)}"}

    def paste_clipboard(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanan fotoğraf dosyasını veya ekran alıntısını analiz eder."""
        try:
            import clipboard_helper
            clip = clipboard_helper.get_clipboard_data()
            files = clip.get("files", [])

            for f in files:
                if os.path.isfile(f):
                    res = self.analyze_file_path(f)
                    if res.get("success"):
                        return res

            if clip.get("has_image") and clip.get("image_path"):
                img_path = clip["image_path"]
                if os.path.isfile(img_path):
                    return self.analyze_file_path(img_path)

            return {"success": False, "error": "Panoda geçerli bir fotoğraf veya görsel bulunamadı."}
        except Exception as e:
            return {"success": False, "error": f"Pano analiz hatası: {str(e)}"}

    def _extract_metadata_from_bytes(
        self, bytes_data: bytes, file_name: str, file_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Görsel byte dizisinden tüm EXIF, GPS, kamera, pozlama ve dosya üstverilerini çıkarır.
        """
        try:
            pil_img = Image.open(io.BytesIO(bytes_data))
        except Exception as e:
            return {"success": False, "error": f"Görsel formatı desteklenmiyor veya bozuk: {str(e)}"}

        file_size_bytes = len(bytes_data)
        file_size_formatted = self._format_size(file_size_bytes)
        sha256_hash = hashlib.sha256(bytes_data).hexdigest()

        # Çözünürlük ve boyutlar
        width, height = pil_img.size
        megapixels = round((width * height) / 1_000_000.0, 2)
        aspect_ratio = self._calculate_aspect_ratio(width, height)
        img_format = pil_img.format or "Bilinmiyor"
        img_mode = pil_img.mode

        # DPI / Çözünürlük
        dpi_info = pil_img.info.get("dpi")
        dpi_str = f"{round(dpi_info[0])} x {round(dpi_info[1])} DPI" if dpi_info else "72 x 72 DPI (Standart)"

        # Dosya tarihleri (eğer yerel dosya yolu varsa)
        created_time_str = "Bilinmiyor"
        modified_time_str = "Bilinmiyor"
        if file_path and os.path.isfile(file_path):
            try:
                st = os.stat(file_path)
                created_time_str = datetime.datetime.fromtimestamp(st.st_ctime).strftime("%d.%m.%Y %H:%M:%S")
                modified_time_str = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M:%S")
            except Exception:
                pass

        # Thumbnail (Küçük görsel önizlemesi Data URL)
        thumb_data_url = self._create_thumbnail_data_url(pil_img, max_dim=480)

        # EXIF çıkarma
        raw_exif = None
        has_exif = False
        try:
            raw_exif = pil_img.getexif()
            if raw_exif and len(raw_exif) > 0:
                has_exif = True
        except Exception:
            raw_exif = None

        # IFD Alt sözlüklerini al (Exif IFD, GPS IFD)
        exif_ifd = {}
        gps_ifd = {}
        if has_exif and raw_exif:
            try:
                exif_ifd = raw_exif.get_ifd(ExifTags.IFD.Exif) or {}
            except Exception:
                exif_ifd = {}
            try:
                gps_ifd = raw_exif.get_ifd(ExifTags.IFD.GPSInfo) or {}
            except Exception:
                gps_ifd = {}

        # Tüm ham etiketleri birleştir ve isimlendir
        parsed_tags: Dict[str, Any] = {}
        all_tags_list: List[Dict[str, Any]] = []

        # 1. Ana IFD0 etiketleri
        if has_exif and raw_exif:
            for tag_id, val in raw_exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
                formatted_val = self._clean_exif_value(val)
                parsed_tags[tag_name] = formatted_val
                all_tags_list.append({
                    "id": tag_id,
                    "hex": f"0x{tag_id:04X}" if isinstance(tag_id, int) else str(tag_id),
                    "name": tag_name,
                    "category": "Genel (IFD0)",
                    "value": str(formatted_val),
                })

        # 2. Exif IFD etiketleri
        for tag_id, val in exif_ifd.items():
            tag_name = ExifTags.TAGS.get(tag_id, f"ExifTag_{tag_id}")
            formatted_val = self._clean_exif_value(val)
            parsed_tags[tag_name] = formatted_val
            all_tags_list.append({
                "id": tag_id,
                "hex": f"0x{tag_id:04X}" if isinstance(tag_id, int) else str(tag_id),
                "name": tag_name,
                "category": "Pozlama / Kamera (ExifIFD)",
                "value": str(formatted_val),
            })

        # 3. GPS IFD etiketleri
        gps_named_tags = {}
        for tag_id, val in gps_ifd.items():
            tag_name = ExifTags.GPSTAGS.get(tag_id, f"GPSTag_{tag_id}")
            formatted_val = self._clean_exif_value(val)
            gps_named_tags[tag_name] = formatted_val
            all_tags_list.append({
                "id": tag_id,
                "hex": f"0x{tag_id:04X}" if isinstance(tag_id, int) else str(tag_id),
                "name": f"GPS_{tag_name}",
                "category": "Konum (GPSInfo)",
                "value": str(formatted_val),
            })

        # GPS Koordinatlarını Hesapla
        has_gps, lat, lon, lat_dms, lon_dms, alt, gps_date, maps_urls = self._parse_gps_details(gps_named_tags)

        # Kamera & Cihaz Bilgileri
        make = str(parsed_tags.get("Make") or "Belirtilmemiş").strip()
        model = str(parsed_tags.get("Model") or "Belirtilmemiş").strip()
        software = str(parsed_tags.get("Software") or "Belirtilmemiş").strip()
        lens_model = str(parsed_tags.get("LensModel") or "Belirtilmemiş").strip()
        lens_make = str(parsed_tags.get("LensMake") or "").strip()
        body_serial = str(parsed_tags.get("BodySerialNumber") or "").strip()
        lens_serial = str(parsed_tags.get("LensSerialNumber") or "").strip()
        orientation_val = parsed_tags.get("Orientation")
        orientation_str = ORIENTATIONS.get(orientation_val, f"Değer: {orientation_val}") if orientation_val else "Normal (0°)"

        # Pozlama Parametreleri
        f_number = self._format_f_number(parsed_tags.get("FNumber"))
        exposure_time = self._format_exposure_time(parsed_tags.get("ExposureTime"))
        iso = self._format_iso(parsed_tags.get("ISOSpeedRatings") or parsed_tags.get("PhotographicSensitivity"))
        focal_length = self._format_focal_length(parsed_tags.get("FocalLength"))
        focal_35mm = self._format_focal_35mm(parsed_tags.get("FocalLengthIn35mmFilm"))

        exp_program = EXPOSURE_PROGRAMS.get(parsed_tags.get("ExposureProgram"), "Tanımsız / Standart")
        metering_mode = METERING_MODES.get(parsed_tags.get("MeteringMode"), "Bilinmiyor")
        white_balance = WHITE_BALANCE_MODES.get(parsed_tags.get("WhiteBalance"), "Otomatik (AWB)")
        scene_type = SCENE_CAPTURE_TYPES.get(parsed_tags.get("SceneCaptureType"), "Standart")
        flash_str = self._format_flash(parsed_tags.get("Flash"))
        exp_bias = self._format_exposure_bias(parsed_tags.get("ExposureBiasValue"))
        digital_zoom = f"{parsed_tags.get('DigitalZoomRatio')}x" if parsed_tags.get("DigitalZoomRatio") else "Yok (1.0x)"

        # Renk Uzayı
        color_space_val = parsed_tags.get("ColorSpace")
        color_space_str = COLOR_SPACES.get(color_space_val, f"sRGB / {img_mode}")

        # Tarih Bilgileri
        date_original = self._format_date(parsed_tags.get("DateTimeOriginal") or parsed_tags.get("DateTime"))
        date_digitized = self._format_date(parsed_tags.get("DateTimeDigitized"))
        offset_time = str(parsed_tags.get("OffsetTimeOriginal") or parsed_tags.get("OffsetTime") or "").strip()
        subsec_time = str(parsed_tags.get("SubsecTimeOriginal") or "").strip()

        # Telif & Yazar
        artist = str(parsed_tags.get("Artist") or "").strip()
        copyright_str = str(parsed_tags.get("Copyright") or "").strip()
        image_desc = str(parsed_tags.get("ImageDescription") or "").strip()
        user_comment = str(parsed_tags.get("UserComment") or "").strip()

        # Hızlı Özet Dizilimi
        device_summary = f"{make} {model}".strip()
        if not device_summary or device_summary == "Belirtilmemiş Belirtilmemiş":
            device_summary = "Bilinmeyen Cihaz"

        exposure_summary = " • ".join(filter(None, [f_number, exposure_time, iso, focal_length]))

        result_data = {
            "success": True,
            "has_exif": has_exif,
            "thumbnail": thumb_data_url,
            "file_name": file_name,
            "file_path": file_path or "Yüklenen Görsel",
            "file_size": file_size_formatted,
            "file_size_bytes": file_size_bytes,
            "sha256": sha256_hash,
            "format": img_format,
            "dimensions": f"{width} x {height} px",
            "width": width,
            "height": height,
            "megapixels": f"{megapixels} MP",
            "aspect_ratio": aspect_ratio,
            "color_mode": img_mode,
            "color_space": color_space_str,
            "dpi": dpi_str,
            "created_date": created_time_str,
            "modified_date": modified_time_str,

            # Kamera & Cihaz
            "make": make,
            "model": model,
            "device_summary": device_summary,
            "software": software,
            "lens_model": lens_model,
            "lens_make": lens_make,
            "body_serial": body_serial,
            "lens_serial": lens_serial,
            "orientation": orientation_str,

            # Pozlama
            "f_number": f_number,
            "exposure_time": exposure_time,
            "iso": iso,
            "focal_length": focal_length,
            "focal_35mm": focal_35mm,
            "exposure_summary": exposure_summary,
            "exposure_program": exp_program,
            "metering_mode": metering_mode,
            "white_balance": white_balance,
            "scene_type": scene_type,
            "flash": flash_str,
            "exposure_bias": exp_bias,
            "digital_zoom": digital_zoom,

            # Tarih
            "date_original": date_original,
            "date_digitized": date_digitized,
            "offset_time": offset_time,
            "subsec_time": subsec_time,

            # GPS & Konum
            "has_gps": has_gps,
            "latitude": lat,
            "longitude": lon,
            "latitude_dms": lat_dms,
            "longitude_dms": lon_dms,
            "altitude": alt,
            "gps_datetime": gps_date,
            "maps": maps_urls,

            # Telif & Notlar
            "artist": artist,
            "copyright": copyright_str,
            "image_description": image_desc,
            "user_comment": user_comment,

            # Tüm Ham Etiketler (Arama için)
            "total_tags_count": len(all_tags_list),
            "all_tags": all_tags_list,
        }

        return result_data

    # --- GPS Ayrıştırma Yardımcıları ---

    def _parse_gps_details(self, gps_data: dict) -> Tuple[bool, Optional[float], Optional[float], str, str, str, str, dict]:
        """GPS etiketlerini derece, dakika, saniye ve Google Haritalar bağlantılarına dönüştürür."""
        if not gps_data:
            return False, None, None, "", "", "", "", {}

        lat_val = gps_data.get("GPSLatitude")
        lat_ref = gps_data.get("GPSLatitudeRef")
        lon_val = gps_data.get("GPSLongitude")
        lon_ref = gps_data.get("GPSLongitudeRef")

        if not lat_val or not lon_val or not lat_ref or not lon_ref:
            return False, None, None, "", "", "", "", {}

        def to_deg(val):
            try:
                d = float(val[0])
                m = float(val[1])
                s = float(val[2])
                return d + (m / 60.0) + (s / 3600.0)
            except Exception:
                return None

        def to_dms_str(val, ref):
            try:
                d = int(val[0])
                m = int(val[1])
                s = round(float(val[2]), 2)
                return f"{d}° {m}' {s}\" {ref}"
            except Exception:
                return f"{val} {ref}"

        lat_deg = to_deg(lat_val)
        lon_deg = to_deg(lon_val)

        if lat_deg is None or lon_deg is None:
            return False, None, None, "", "", "", "", {}

        if str(lat_ref).strip().upper() == "S":
            lat_deg = -lat_deg
        if str(lon_ref).strip().upper() == "W":
            lon_deg = -lon_deg

        lat_deg = round(lat_deg, 6)
        lon_deg = round(lon_deg, 6)

        lat_dms = to_dms_str(lat_val, lat_ref)
        lon_dms = to_dms_str(lon_val, lon_ref)

        # Rakım (Altitude)
        alt_val = gps_data.get("GPSAltitude")
        alt_ref = gps_data.get("GPSAltitudeRef", 0)
        alt_str = "Belirtilmemiş"
        if alt_val is not None:
            try:
                alt_num = round(float(alt_val), 1)
                ref_text = "Deniz Seviyesi Altı" if alt_ref == 1 else "Deniz Seviyesi Üstü"
                alt_str = f"{alt_num} metre ({ref_text})"
            except Exception:
                alt_str = f"{alt_val} m"

        # GPS Zamanı
        gps_date = str(gps_data.get("GPSDateStamp") or "")
        gps_time = gps_data.get("GPSTimeStamp")
        time_str = ""
        if gps_time and isinstance(gps_time, (tuple, list)) and len(gps_time) == 3:
            try:
                time_str = f"{int(gps_time[0]):02d}:{int(gps_time[1]):02d}:{int(gps_time[2]):02d} UTC"
            except Exception:
                time_str = str(gps_time)
        gps_full_date = f"{gps_date} {time_str}".strip() or "Belirtilmemiş"

        # Harita Linkleri
        maps_urls = {
            "google": f"https://www.google.com/maps?q={lat_deg},{lon_deg}",
            "osm": f"https://www.openstreetmap.org/?mlat={lat_deg}&mlon={lon_deg}&zoom=16",
            "apple": f"https://maps.apple.com/?q={lat_deg},{lon_deg}",
            "embed_lat": lat_deg,
            "embed_lon": lon_deg,
        }

        return True, lat_deg, lon_deg, lat_dms, lon_dms, alt_str, gps_full_date, maps_urls

    def open_map_url(self, url: str) -> Dict[str, Any]:
        """Varsayılan web tarayıcısında harita bağlantısını açar."""
        try:
            if not url or not (url.startswith("http://") or url.startswith("https://")):
                return {"success": False, "error": "Geçersiz harita bağlantısı."}
            webbrowser.open(url)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- PDF Raporu Oluşturma (PyQt6 QTextDocument + QPdfWriter) ---

    def export_pdf_report(self, metadata: dict, default_name: str = "exif_analiz_raporu.pdf") -> Dict[str, Any]:
        """
        Kullanıcıya kaydetme diyaloğu açar ve fotoğraf üstverilerini zengin formatlı bir PDF raporuna dönüştürür.
        """
        try:
            if not webview.windows:
                return {"success": False, "error": "Pencere bulunamadı."}

            window = webview.windows[0]
            save_path = window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=default_name,
                file_types=("PDF Belgesi (*.pdf)", "Tüm Dosyalar (*.*)"),
            )

            if not save_path:
                return {"success": False, "cancelled": True}

            chosen_path = save_path if isinstance(save_path, str) else save_path[0]
            if not chosen_path.lower().endswith(".pdf"):
                chosen_path += ".pdf"

            # PyQt6 ile PDF yazıcı oluştur
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtGui import QTextDocument, QPdfWriter, QPageSize, QPageLayout
            from PyQt6.QtCore import QMarginsF

            app = QApplication.instance() or QApplication([])

            # Rapor HTML'i oluştur
            report_html = self._generate_report_html(metadata)

            doc = QTextDocument()
            doc.setHtml(report_html)

            writer = QPdfWriter(chosen_path)
            writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            layout = QPageLayout()
            layout.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            layout.setMargins(QMarginsF(12, 12, 12, 12))
            writer.setPageLayout(layout)

            doc.print(writer)

            return {"success": True, "saved_path": chosen_path}

        except Exception as e:
            return {"success": False, "error": f"PDF raporu oluşturulamadı: {str(e)}"}

    def _generate_report_html(self, m: dict) -> str:
        """PDF raporu için estetik, düzenli ve profesyonel HTML içeriği üretir."""
        date_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        file_name = m.get("file_name", "Görsel")
        device_summary = m.get("device_summary", "Bilinmeyen Cihaz")
        dimensions = m.get("dimensions", "-")
        megapixels = m.get("megapixels", "-")
        exposure = m.get("exposure_summary", "Pozlama Bilgisi Yok")
        date_taken = m.get("date_original", "Bilinmiyor")

        gps_html = ""
        if m.get("has_gps"):
            lat = m.get("latitude")
            lon = m.get("longitude")
            lat_dms = m.get("latitude_dms")
            lon_dms = m.get("longitude_dms")
            alt = m.get("altitude", "-")
            gps_date = m.get("gps_datetime", "-")
            google_map_url = f"https://www.google.com/maps?q={lat},{lon}"

            gps_html = f"""
            <div style="margin-top: 14px; padding: 12px; background-color: #f0fdf4; border: 1px solid #86efac; border-radius: 6px;">
                <h3 style="color: #166534; margin: 0 0 8px 0; font-size: 14px;">GPS & Coğrafi Konum Bilgileri</h3>
                <table style="width: 100%; font-size: 11px; border-collapse: collapse;">
                    <tr>
                        <td style="padding: 3px 0; font-weight: bold; width: 25%;">Ondalık Koordinatlar:</td>
                        <td style="padding: 3px 0;">{lat}, {lon}</td>
                        <td style="padding: 3px 0; font-weight: bold; width: 25%;">Rakım / Yükseklik:</td>
                        <td style="padding: 3px 0;">{alt}</td>
                    </tr>
                    <tr>
                        <td style="padding: 3px 0; font-weight: bold;">DMS Koordinatlar:</td>
                        <td style="padding: 3px 0;">{lat_dms} / {lon_dms}</td>
                        <td style="padding: 3px 0; font-weight: bold;">GPS Zaman Damgası:</td>
                        <td style="padding: 3px 0;">{gps_date}</td>
                    </tr>
                    <tr>
                        <td style="padding: 5px 0 0 0; font-weight: bold;">Harita Bağlantısı:</td>
                        <td colspan="3" style="padding: 5px 0 0 0;">
                            <a href="{google_map_url}" style="color: #2563eb; font-weight: bold; text-decoration: underline;">
                                Google Haritalar'da Aç ({lat}, {lon})
                            </a>
                        </td>
                    </tr>
                </table>
            </div>
            """

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #1e293b; font-size: 11px; line-height: 1.4; }}
                h1 {{ font-size: 18px; color: #0f172a; margin: 0 0 4px 0; }}
                h2 {{ font-size: 13px; color: #334155; margin: 14px 0 6px 0; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; }}
                .badge-box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; margin-bottom: 12px; }}
                table.data-table {{ width: 100%; border-collapse: collapse; margin-top: 4px; font-size: 10.5px; }}
                table.data-table th, table.data-table td {{ padding: 5px 8px; border: 1px solid #e2e8f0; text-align: left; }}
                table.data-table th {{ background-color: #f1f5f9; color: #475569; font-weight: 600; width: 30%; }}
                table.data-table td {{ background-color: #ffffff; color: #0f172a; }}
                .footer {{ margin-top: 20px; font-size: 9px; color: #94a3b8; text-align: center; border-top: 1px solid #e2e8f0; padding-top: 8px; }}
            </style>
        </head>
        <body>
            <table style="width: 100%; margin-bottom: 10px;">
                <tr>
                    <td>
                        <h1>Fotoğraf EXIF & Üstveri Analiz Raporu</h1>
                        <span style="color: #64748b; font-size: 10px;">Dosya: <strong>{file_name}</strong> | Rapor Tarihi: {date_str}</span>
                    </td>
                    <td style="text-align: right; color: #5865F2; font-weight: bold; font-size: 13px;">
                        Alet Çantası Desktop
                    </td>
                </tr>
            </table>

            <!-- Hızlı Bakış Kartı -->
            <div class="badge-box">
                <table style="width: 100%; font-size: 11px;">
                    <tr>
                        <td style="width: 50%;"><strong>Cihaz:</strong> {device_summary}</td>
                        <td style="width: 50%;"><strong>Çekim Tarihi:</strong> {date_taken}</td>
                    </tr>
                    <tr>
                        <td><strong>Lens:</strong> {m.get('lens_model', 'Standart Lens')}</td>
                        <td><strong>Pozlama:</strong> {exposure}</td>
                    </tr>
                    <tr>
                        <td><strong>Çözünürlük:</strong> {dimensions} ({megapixels})</td>
                        <td><strong>Dosya Boyutu:</strong> {m.get('file_size', '-')} ({m.get('format', '-')})</td>
                    </tr>
                </table>
            </div>

            {gps_html}

            <!-- 1. Dosya & Görsel Özellikleri -->
            <h2>Dosya ve Görsel Özellikleri</h2>
            <table class="data-table">
                <tr><th>Dosya Adı & Yolu</th><td>{file_name} ({m.get('file_path', '-')})</td></tr>
                <tr><th>Dosya Boyutu</th><td>{m.get('file_size', '-')} ({m.get('file_size_bytes', '-')} bayt)</td></tr>
                <tr><th>Görsel Çözünürlüğü</th><td>{dimensions} • {megapixels}</td></tr>
                <tr><th>En-Boy Oranı</th><td>{m.get('aspect_ratio', '-')}</td></tr>
                <tr><th>Renk Modu & Uzayı</th><td>{m.get('color_mode', '-')} • {m.get('color_space', '-')}</td></tr>
                <tr><th>Çözünürlük (DPI)</th><td>{m.get('dpi', '-')}</td></tr>
                <tr><th>SHA-256 Özeti</th><td style="font-family: monospace; font-size: 9px;">{m.get('sha256', '-')}</td></tr>
            </table>

            <!-- 2. Kamera & Donanım -->
            <h2>Kamera ve Cihaz Bilgileri</h2>
            <table class="data-table">
                <tr><th>Cihaz Üreticisi</th><td>{m.get('make', '-')}</td></tr>
                <tr><th>Cihaz Modeli</th><td>{m.get('model', '-')}</td></tr>
                <tr><th>Yazılım / İşletim Sistemi</th><td>{m.get('software', '-')}</td></tr>
                <tr><th>Lens Modeli</th><td>{m.get('lens_model', '-')}</td></tr>
                <tr><th>Görsel Yönelimi</th><td>{m.get('orientation', '-')}</td></tr>
                <tr><th>Seri Numaraları</th><td>Gövde: {m.get('body_serial') or 'Yok'} | Lens: {m.get('lens_serial') or 'Yok'}</td></tr>
            </table>

            <!-- 3. Çekim & Pozlama Ayarları -->
            <h2>Çekim ve Pozlama Parametreleri</h2>
            <table class="data-table">
                <tr><th>Diyafram Açıklığı (Aperture)</th><td><strong>{m.get('f_number', '-')}</strong></td></tr>
                <tr><th>Enstantane Hızı (Shutter Speed)</th><td><strong>{m.get('exposure_time', '-')}</strong></td></tr>
                <tr><th>ISO Duyarlılığı</th><td><strong>{m.get('iso', '-')}</strong></td></tr>
                <tr><th>Odak Uzaklığı</th><td>{m.get('focal_length', '-')} ({m.get('focal_35mm', '-')})</td></tr>
                <tr><th>Pozlama Programı</th><td>{m.get('exposure_program', '-')}</td></tr>
                <tr><th>Pozlama Telafisi (EV)</th><td>{m.get('exposure_bias', '-')}</td></tr>
                <tr><th>Işık Ölçüm Modu</th><td>{m.get('metering_mode', '-')}</td></tr>
                <tr><th>Flaş Durumu</th><td>{m.get('flash', '-')}</td></tr>
                <tr><th>Beyaz Dengesi</th><td>{m.get('white_balance', '-')}</td></tr>
                <tr><th>Dijital Yakınlaştırma</th><td>{m.get('digital_zoom', '-')}</td></tr>
            </table>

            <!-- 4. Tarih Bilgileri -->
            <h2>Tarih ve Zaman Bilgileri</h2>
            <table class="data-table">
                <tr><th>Orijinal Çekim Tarihi</th><td><strong>{date_taken}</strong></td></tr>
                <tr><th>Dijitalleştirme Tarihi</th><td>{m.get('date_digitized', '-')}</td></tr>
                <tr><th>Saat Dilimi Farkı (UTC)</th><td>{m.get('offset_time') or 'Belirtilmemiş'}</td></tr>
            </table>

            <div class="footer">
                Bu rapor Alet Çantası (Desktop Toolbox) Fotoğraf Analiz Motoru tarafından oluşturulmuştur.
            </div>
        </body>
        </html>
        """
        return html

    def export_json_report(self, metadata: dict, default_name: str = "exif_verileri.json") -> Dict[str, Any]:
        """Tüm üstverileri JSON dosyası olarak kaydeder."""
        try:
            if not webview.windows:
                return {"success": False, "error": "Pencere bulunamadı."}

            window = webview.windows[0]
            save_path = window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=default_name,
                file_types=("JSON Dosyası (*.json)", "Tüm Dosyalar (*.*)"),
            )

            if not save_path:
                return {"success": False, "cancelled": True}

            chosen_path = save_path if isinstance(save_path, str) else save_path[0]
            if not chosen_path.lower().endswith(".json"):
                chosen_path += ".json"

            # Thumbnail datasını JSON'a dahil etmeyelim (çok büyük olmaması için)
            clean_data = dict(metadata)
            clean_data.pop("thumbnail", None)

            with open(chosen_path, "w", encoding="utf-8") as f:
                json.dump(clean_data, f, ensure_ascii=False, indent=2)

            return {"success": True, "saved_path": chosen_path}

        except Exception as e:
            return {"success": False, "error": f"JSON dosyası kaydedilemedi: {str(e)}"}

    def copy_summary_to_clipboard(self, text: str) -> Dict[str, Any]:
        """Windows Panosuna özet metni kopyalar."""
        try:
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            app.clipboard().setText(text)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- Biçimlendirme Yardımcı Fonksiyonları ---

    def _clean_exif_value(self, val: Any) -> Any:
        """EXIF IFDRational, bytes veya karmaşık nesneleri güvenli JSON/string formatına dönüştürür."""
        if val is None:
            return ""
        if isinstance(val, bytes):
            try:
                return val.decode("utf-8", errors="ignore").strip().replace("\x00", "")
            except Exception:
                return f"<Bytes: {len(val)} bayt>"
        if hasattr(val, "numerator") and hasattr(val, "denominator"):
            # IFDRational nesnesi
            if val.denominator == 0:
                return 0
            if val.denominator == 1:
                return val.numerator
            return round(val.numerator / val.denominator, 4)
        if isinstance(val, (tuple, list)):
            return [self._clean_exif_value(x) for x in val]
        return val

    def _format_f_number(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        try:
            num = float(val)
            return f"f/{num:.1f}" if num % 1 != 0 else f"f/{int(num)}"
        except Exception:
            return f"f/{val}"

    def _format_exposure_time(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        try:
            num = float(val)
            if num <= 0:
                return f"{val} s"
            if num < 0.95:
                inv = round(1.0 / num)
                return f"1/{inv} s"
            return f"{num:.1f} s" if num % 1 != 0 else f"{int(num)} s"
        except Exception:
            return f"{val} s"

    def _format_iso(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        if isinstance(val, (list, tuple)) and len(val) > 0:
            return f"ISO {val[0]}"
        return f"ISO {val}"

    def _format_focal_length(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        try:
            num = float(val)
            return f"{num:.1f} mm" if num % 1 != 0 else f"{int(num)} mm"
        except Exception:
            return f"{val} mm"

    def _format_focal_35mm(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        return f"{val} mm eşdeğeri"

    def _format_flash(self, val: Any) -> str:
        if val is None:
            return "Bilinmiyor"
        try:
            v = int(val)
            if v == 0:
                return "Flaş Patlamadı"
            if v in (1, 5, 7):
                return "Flaş Patladı (Açık)"
            if v == 16:
                return "Flaş Kapalı Modu"
            if v in (24, 25):
                return "Otomatik Mod (Flaş Patladı)" if v == 25 else "Otomatik Mod (Patlamadı)"
            return f"Flaş Kodu: {v}"
        except Exception:
            return str(val)

    def _format_exposure_bias(self, val: Any) -> str:
        if val is None:
            return "0 EV"
        try:
            num = float(val)
            sign = "+" if num > 0 else ""
            return f"{sign}{num:.2f} EV"
        except Exception:
            return f"{val} EV"

    def _format_date(self, val: Any) -> str:
        if not val:
            return "Bilinmiyor"
        s = str(val).strip()
        # "2024:09:21 14:32:05" -> "21.09.2024 14:32:05"
        try:
            if len(s) >= 19 and s[4] == ":" and s[7] == ":":
                dt = datetime.datetime.strptime(s[:19], "%Y:%m:%d %H:%M:%S")
                return dt.strftime("%d.%m.%Y %H:%M:%S")
        except Exception:
            pass
        return s

    def _format_size(self, size_bytes: int) -> str:
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024.0:.1f} KB"
        else:
            return f"{size_bytes / (1024.0 * 1024.0):.2f} MB"

    def _calculate_aspect_ratio(self, w: int, h: int) -> str:
        import math
        gcd = math.gcd(w, h)
        rw, rh = w // gcd, h // gcd
        if rw > 30 or rh > 30:
            val = w / float(h)
            if abs(val - 16 / 9) < 0.05: return "16:9 (Geniş Ekran)"
            if abs(val - 4 / 3) < 0.05: return "4:3 (Standart)"
            if abs(val - 3 / 2) < 0.05: return "3:2 (Klasik Foto)"
            if abs(val - 1.0) < 0.05: return "1:1 (Kare)"
            return f"{val:.2f}:1"
        return f"{rw}:{rh}"

    def _create_thumbnail_data_url(self, pil_img: Image.Image, max_dim: int = 480) -> str:
        try:
            w, h = pil_img.size
            scale = max_dim / float(max(w, h)) if max(w, h) > max_dim else 1.0
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            thumb = pil_img.resize((nw, nh), Image.Resampling.LANCZOS)
            if thumb.mode != "RGB":
                thumb = thumb.convert("RGB")
            buf = io.BytesIO()
            thumb.save(buf, format="JPEG", quality=85)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
        except Exception:
            return ""
