"""
Resim Dönüştürücü (Image Converter) Aracı.
Tekil, çoklu ve klasör bazlı görsel dönüştürme, yeniden boyutlandırma,
sıkıştırma ve çok sayfalı PDF birleştirme desteği sunar.
Pillow (PIL) ve sistemdeki ImageMagick (magick.exe) ile yüksek hızlı işlem.
"""

import os
import sys
import io
import time
import math
import shutil
import base64
import threading
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from PIL import Image, ImageOps, ImageEnhance

try:
    import webview
except ImportError:
    webview = None

# Desteklenen Giriş Uzantıları
IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif",
    ".gif", ".ico", ".ppm", ".tga", ".svg", ".heic", ".heif",
    ".avif", ".jfif", ".dib"
}

# Yeniden Örnekleme Filtreleri
RESAMPLE_FILTERS = {
    "lanczos": Image.Resampling.LANCZOS,
    "bicubic": Image.Resampling.BICUBIC,
    "bilinear": Image.Resampling.BILINEAR,
    "nearest": Image.Resampling.NEAREST,
}


def format_bytes(size: int) -> str:
    """Bayt miktarını okunabilir metne dönüştürür."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.2f} GB"


def hex_to_rgb(hex_str: str, default: Tuple[int, int, int] = (255, 255, 255)) -> Tuple[int, int, int]:
    """HEX renk kodunu (#FFFFFF) RGB tuple'ına çevirir."""
    if not hex_str:
        return default
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 3:
        hex_str = "".join([c * 2 for c in hex_str])
    if len(hex_str) != 6:
        return default
    try:
        return (
            int(hex_str[0:2], 16),
            int(hex_str[2:4], 16),
            int(hex_str[4:6], 16),
        )
    except ValueError:
        return default


class Tool:
    """Resim Dönüştürücü Sınıfı."""

    def __init__(self):
        base_module_dir = os.path.dirname(os.path.abspath(__file__))
        possible_tools = [
            os.path.abspath(os.path.join(base_module_dir, "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "modules", "tools_tools")),
        ]
        self.tools_dir = next((p for p in possible_tools if os.path.isdir(p)), possible_tools[0])
        self.magick_exe = os.path.join(self.tools_dir, "magick.exe")

        if not os.path.isfile(self.magick_exe):
            which_magick = shutil.which("magick")
            if which_magick:
                self.magick_exe = which_magick

        self.temp_dir = os.path.abspath(os.path.join(base_module_dir, "..", "..", "..", "scratch", "img_converter_temp"))
        os.makedirs(self.temp_dir, exist_ok=True)

        # İş parçacığı ve durum yönetimi
        self._lock = threading.RLock()
        self._cancel_flag = False
        self._worker_thread: Optional[threading.Thread] = None

        self.status: Dict[str, Any] = {
            "status": "idle",  # "idle", "converting", "completed", "cancelled", "error"
            "is_running": False,
            "total_files": 0,
            "completed_count": 0,
            "failed_count": 0,
            "current_index": 0,
            "current_file_name": "",
            "current_percent": 0.0,
            "overall_percent": 0.0,
            "output_dir": self.get_default_output_folder(),
            "final_output_folder": "",
            "total_original_bytes": 0,
            "total_converted_bytes": 0,
            "saved_bytes": 0,
            "saved_percent": 0.0,
            "files_status": [],
            "logs": [],
            "error_message": "",
        }

    # -------------------------------------------------------------------------
    # Temel Yardımcı Metodlar
    # -------------------------------------------------------------------------

    def get_default_output_folder(self) -> str:
        """Kullanıcının varsayılan Resimler / İndirilenler klasör yolunu döner."""
        pictures = os.path.join(os.path.expanduser("~"), "Pictures")
        if os.path.isdir(pictures):
            return pictures
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(downloads):
            return downloads
        return os.path.expanduser("~")

    def get_initial_data(self) -> Dict[str, Any]:
        """Arayüz ilk açıldığında format seçenekleri, ayarlar ve şablonları döner."""
        return {
            "magick_available": os.path.isfile(self.magick_exe),
            "default_output_dir": self.get_default_output_folder(),
            "target_formats": [
                {"id": "webp", "label": "WEBP", "ext": "webp"},
                {"id": "png", "label": "PNG", "ext": "png"},
                {"id": "jpg", "label": "JPG / JPEG", "ext": "jpg"},
                {"id": "ico", "label": "ICO", "ext": "ico"},
                {"id": "pdf", "label": "PDF", "ext": "pdf"},
                {"id": "bmp", "label": "BMP", "ext": "bmp"},
                {"id": "tiff", "label": "TIFF", "ext": "tiff"},
                {"id": "gif", "label": "GIF", "ext": "gif"},
            ],
            "resize_presets": [
                {"id": "original", "label": "Orijinal Boyut (Değiştirme)", "width": 0, "height": 0},
                {"id": "insta_square", "label": "Instagram Kare (1080 × 1080)", "width": 1080, "height": 1080},
                {"id": "insta_story", "label": "Instagram Hikaye / Reels (1080 × 1920)", "width": 1080, "height": 1920},
                {"id": "full_hd", "label": "Full HD 1080p (1920 × 1080)", "width": 1920, "height": 1080},
                {"id": "hd_720", "label": "HD 720p (1280 × 720)", "width": 1280, "height": 720},
                {"id": "web_banner", "label": "Web Banner (1200 × 630)", "width": 1200, "height": 630},
                {"id": "favicon_32", "label": "Favicon Standart (32 × 32)", "width": 32, "height": 32},
                {"id": "favicon_64", "label": "Favicon HD (64 × 64)", "width": 64, "height": 64},
                {"id": "avatar_256", "label": "Profil / Avatar (256 × 256)", "width": 256, "height": 256},
            ]
        }

    def _file_to_info(self, file_path: str, rel_path: str = "") -> Optional[Dict[str, Any]]:
        """Dosya yolundan görsel meta bilgilerini ve küçük önizlemeyi çıkarır."""
        if not os.path.isfile(file_path):
            return None

        ext = os.path.splitext(file_path)[1].lower()
        if ext not in IMAGE_EXTENSIONS:
            return None

        size = os.path.getsize(file_path)
        name = os.path.basename(file_path)

        width, height = 0, 0
        thumb_base64 = ""
        img_format = ext.lstrip(".").upper()

        # Pillow ile hızlı boyut ve önizleme çıkar
        try:
            with Image.open(file_path) as img:
                width, height = img.size
                img_format = (img.format or img_format).upper()

                # Küçük önizleme (160x160)
                thumb = img.copy()
                thumb.thumbnail((160, 160), Image.Resampling.BILINEAR)
                if thumb.mode in ("RGBA", "LA") or (thumb.mode == "P" and "transparency" in thumb.info):
                    # Şeffaf destekli PNG önizleme
                    buf = io.BytesIO()
                    thumb.save(buf, format="PNG")
                    thumb_base64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
                else:
                    rgb_thumb = thumb.convert("RGB")
                    buf = io.BytesIO()
                    rgb_thumb.save(buf, format="JPEG", quality=75)
                    thumb_base64 = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception:
            # Pillow doğrudan açamazsa (SVG veya bozuk dosya)
            width, height = 0, 0

        return {
            "id": f"img_{abs(hash(file_path))}_{int(time.time()*1000)}",
            "path": file_path,
            "name": name,
            "rel_path": rel_path if rel_path else name,
            "ext": ext.lstrip("."),
            "format": img_format,
            "width": width,
            "height": height,
            "dimensions": f"{width} × {height}" if width and height else "Bilinmiyor",
            "size_bytes": size,
            "size_str": format_bytes(size),
            "thumb": thumb_base64,
            "status": "pending",  # "pending", "converting", "completed", "error"
            "output_path": "",
            "output_size_bytes": 0,
            "output_size_str": "",
            "saved_percent": 0.0,
            "error": "",
        }

    # -------------------------------------------------------------------------
    # Dosya ve Klasör Seçim Metodları
    # -------------------------------------------------------------------------

    def select_single_file(self) -> Dict[str, Any]:
        """Tek bir resim dosyası seçmek için sistem diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=False,
                    file_types=("Görsel Dosyaları (*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tiff;*.gif;*.ico;*.svg)", "Tüm Dosyalar (*.*)")
                )
                if chosen and len(chosen) > 0:
                    info = self._file_to_info(chosen[0])
                    if info:
                        return {"success": True, "files": [info]}
                    return {"success": False, "error": "Desteklenmeyen bir dosya türü seçildi."}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_multiple_files(self) -> Dict[str, Any]:
        """Birden fazla resim dosyası seçmek için sistem diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=True,
                    file_types=("Görsel Dosyaları (*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tiff;*.gif;*.ico;*.svg)", "Tüm Dosyalar (*.*)")
                )
                if chosen and len(chosen) > 0:
                    files = []
                    for p in chosen:
                        info = self._file_to_info(p)
                        if info:
                            files.append(info)
                    return {"success": True, "files": files}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_folder(self) -> Dict[str, Any]:
        """Klasör seçici penceresi açar ve içindeki tüm görselleri tarar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    return self.scan_folder_path(chosen[0])
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_folder_path(self, folder_path: str, recursive: bool = True) -> Dict[str, Any]:
        """Verilen klasördeki tüm desteklenen görsel dosyalarını tarar."""
        if not os.path.isdir(folder_path):
            return {"success": False, "error": f"Klasör bulunamadı: {folder_path}"}

        collected_files = []
        try:
            for root, dirs, files in os.walk(folder_path):
                for f in files:
                    ext = os.path.splitext(f)[1].lower()
                    if ext in IMAGE_EXTENSIONS:
                        full_p = os.path.join(root, f)
                        rel_p = os.path.relpath(full_p, folder_path)
                        info = self._file_to_info(full_p, rel_p)
                        if info:
                            collected_files.append(info)
                if not recursive:
                    break

            folder_name = os.path.basename(os.path.normpath(folder_path))
            return {
                "success": True,
                "folder_path": folder_path,
                "folder_name": folder_name,
                "files": collected_files,
                "count": len(collected_files),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_output_folder(self) -> Dict[str, Any]:
        """Çıktı klasörünü seçmek için klasör seçim penceresi açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    return {"success": True, "path": chosen[0]}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_output_folder(self, folder_path: str = "") -> Dict[str, Any]:
        """Hedef çıktı klasörünü Windows Dosya Gezgini'nde açar."""
        target = folder_path or self.status.get("final_output_folder") or self.status.get("output_dir")
        if not target or not os.path.isdir(target):
            return {"success": False, "error": "Geçerli bir çıktı klasörü bulunamadı."}

        try:
            os.startfile(target)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def import_pasted_image(self, data_url: str) -> Dict[str, Any]:
        """Panodan yapıştırılan Base64 görselini geçici dosyaya yazar ve listeye ekler."""
        try:
            if not data_url or "," not in data_url:
                return {"success": False, "error": "Geçersiz pano görseli verisi."}

            header, base64_data = data_url.split(",", 1)
            img_bytes = base64.b64decode(base64_data)

            timestamp = int(time.time() * 1000)
            temp_file_name = f"pano_gorseli_{timestamp}.png"
            temp_path = os.path.join(self.temp_dir, temp_file_name)

            with open(temp_path, "wb") as f:
                f.write(img_bytes)

            info = self._file_to_info(temp_path, temp_file_name)
            if info:
                return {"success": True, "file": info, "files": [info]}
            return {"success": False, "error": "Görsel verisi ayrıştırılamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def add_paths(self, paths: List[str]) -> Dict[str, Any]:
        """Verilen disk dosya ve klasör yollarını ayrıştırıp desteklenen resimleri listeler."""
        collected_files = []
        is_folder = False
        folder_name = ""

        for p in paths:
            if os.path.isdir(p):
                scan_res = self.scan_folder_path(p)
                if scan_res.get("success"):
                    is_folder = True
                    folder_name = scan_res.get("folder_name", "")
                    collected_files.extend(scan_res.get("files", []))
            elif os.path.isfile(p):
                info = self._file_to_info(p)
                if info:
                    collected_files.append(info)

        return {
            "success": True,
            "files": collected_files,
            "is_folder": is_folder,
            "folder_name": folder_name,
            "count": len(collected_files),
        }

    def paste_clipboard(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanan resim dosyalarını veya ekran alıntısını doğrudan içe aktarır."""
        try:
            import clipboard_helper
            clip = clipboard_helper.get_clipboard_data(temp_dir=self.temp_dir)
            files = clip.get("files", [])

            if files:
                return self.add_paths(files)

            if clip.get("has_image") and clip.get("image_path"):
                img_path = clip["image_path"]
                info = self._file_to_info(img_path, os.path.basename(img_path))
                if info:
                    return {"success": True, "files": [info], "count": 1}

            return {"success": False, "error": "Panoda geçerli bir görsel veya resim dosyası bulunamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # -------------------------------------------------------------------------
    # Dönüştürme Motoru ve İlerleme Yönetimi
    # -------------------------------------------------------------------------

    def start_conversion(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Görsel dönüştürme işlemini arka plan iş parçacığında başlatır."""
        with self._lock:
            if self.status.get("is_running"):
                return {"success": False, "error": "Zaten devam eden bir dönüştürme işlemi var."}

            files = config.get("files", [])
            if not files:
                return {"success": False, "error": "Dönüştürülecek görsel seçilmedi."}

            target_format = config.get("target_format", "webp").lower()
            output_dir = config.get("output_dir", "").strip() or self.get_default_output_folder()
            combine_pdf = bool(config.get("combine_pdf", False)) and (target_format == "pdf")

            os.makedirs(output_dir, exist_ok=True)

            self._cancel_flag = False

            # Durumu sıfırla
            self.status = {
                "status": "converting",
                "is_running": True,
                "total_files": len(files),
                "completed_count": 0,
                "failed_count": 0,
                "current_index": 0,
                "current_file_name": "",
                "current_percent": 0.0,
                "overall_percent": 0.0,
                "output_dir": output_dir,
                "final_output_folder": output_dir,
                "total_original_bytes": sum(f.get("size_bytes", 0) for f in files),
                "total_converted_bytes": 0,
                "saved_bytes": 0,
                "saved_percent": 0.0,
                "combine_pdf": combine_pdf,
                "files_status": [
                    {
                        "id": f["id"],
                        "name": f["name"],
                        "status": "pending",
                        "output_path": "",
                        "output_size_bytes": 0,
                        "output_size_str": "",
                        "saved_percent": 0.0,
                        "error": "",
                    }
                    for f in files
                ],
                "logs": [f"[{time.strftime('%H:%M:%S')}] Dönüştürme işlemi başlatıldı. Hedef: {target_format.upper()}"],
                "error_message": "",
            }

            self._worker_thread = threading.Thread(
                target=self._conversion_worker,
                args=(files, config, output_dir, target_format, combine_pdf),
                daemon=True
            )
            self._worker_thread.start()

            return {"success": True}

    def cancel_conversion(self) -> Dict[str, Any]:
        """Devam eden işlemi iptal eder."""
        with self._lock:
            if not self.status.get("is_running"):
                return {"success": False, "error": "Çalışan bir işlem yok."}
            self._cancel_flag = True
            self.status["logs"].append(f"[{time.strftime('%H:%M:%S')}] İptal isteği gönderildi...")
            return {"success": True}

    def get_status(self) -> Dict[str, Any]:
        """Canlı durumu arayüze döner."""
        with self._lock:
            return dict(self.status)

    def _add_log(self, message: str) -> None:
        with self._lock:
            log_entry = f"[{time.strftime('%H:%M:%S')}] {message}"
            self.status["logs"].append(log_entry)
            if len(self.status["logs"]) > 200:
                self.status["logs"] = self.status["logs"][-200:]

    # -------------------------------------------------------------------------
    # Arka Plan İşçi Fonksiyonu (Worker Thread)
    # -------------------------------------------------------------------------

    def _conversion_worker(
        self,
        files: List[Dict[str, Any]],
        config: Dict[str, Any],
        output_dir: str,
        target_format: str,
        combine_pdf: bool
    ) -> None:
        total_files = len(files)
        completed_count = 0
        failed_count = 0
        total_converted_bytes = 0

        # Parametreleri al
        quality = int(config.get("quality", 85))
        lossless = bool(config.get("lossless", False))
        resize_mode = config.get("resize_mode", "original")  # original, percent, custom, preset
        resize_percent = float(config.get("resize_percent", 100))
        custom_width = int(config.get("custom_width", 0))
        custom_height = int(config.get("custom_height", 0))
        keep_aspect = bool(config.get("keep_aspect", True))
        resample_filter_name = config.get("resample_filter", "lanczos").lower()
        resample_filter = RESAMPLE_FILTERS.get(resample_filter_name, Image.Resampling.LANCZOS)
        
        rotate_angle = int(config.get("rotate_angle", 0))
        flip_h = bool(config.get("flip_h", False))
        flip_v = bool(config.get("flip_v", False))
        auto_orient = bool(config.get("auto_orient", True))

        color_mode = config.get("color_mode", "original")  # original, grayscale, sepia
        bg_color_hex = config.get("bg_color", "#FFFFFF")
        bg_color_rgb = hex_to_rgb(bg_color_hex)
        strip_exif = bool(config.get("strip_exif", True))
        prefix = config.get("filename_prefix", "").strip()
        suffix = config.get("filename_suffix", "").strip()

        # Çok sayfalı PDF Birleştirme Modu
        if combine_pdf:
            pdf_pages: List[Image.Image] = []
            combined_pdf_name = config.get("combined_pdf_name", "birlestirilmis_belge.pdf").strip()
            if not combined_pdf_name.lower().endswith(".pdf"):
                combined_pdf_name += ".pdf"
            combined_pdf_path = os.path.join(output_dir, combined_pdf_name)

            for idx, file_info in enumerate(files):
                if self._cancel_flag:
                    break

                with self._lock:
                    self.status["current_index"] = idx + 1
                    self.status["current_file_name"] = file_info["name"]
                    self.status["overall_percent"] = round((idx / total_files) * 100, 1)

                try:
                    processed_img = self._process_single_image(
                        file_info["path"],
                        resize_mode, resize_percent, custom_width, custom_height, keep_aspect, resample_filter,
                        rotate_angle, flip_h, flip_v, auto_orient,
                        color_mode, "pdf", bg_color_rgb
                    )
                    if processed_img:
                        # PDF için RGB modu şarttır
                        if processed_img.mode != "RGB":
                            processed_img = processed_img.convert("RGB")
                        pdf_pages.append(processed_img)
                        completed_count += 1
                        with self._lock:
                            self.status["files_status"][idx]["status"] = "completed"
                            self.status["completed_count"] = completed_count
                    else:
                        raise ValueError("Görsel işlenemedi.")
                except Exception as e:
                    failed_count += 1
                    with self._lock:
                        self.status["files_status"][idx]["status"] = "error"
                        self.status["files_status"][idx]["error"] = str(e)
                        self.status["failed_count"] = failed_count
                    self._add_log(f"HATA: {file_info['name']} -> {e}")

            if not self._cancel_flag and pdf_pages:
                try:
                    self._add_log(f"PDF sayfaları birleştiriliyor: {combined_pdf_name} ({len(pdf_pages)} sayfa)")
                    first_page = pdf_pages[0]
                    other_pages = pdf_pages[1:] if len(pdf_pages) > 1 else []
                    first_page.save(
                        combined_pdf_path,
                        "PDF",
                        resolution=100.0,
                        save_all=True,
                        append_images=other_pages
                    )
                    out_size = os.path.getsize(combined_pdf_path)
                    total_converted_bytes = out_size
                    self._add_log(f"PDF başarıyla oluşturuldu: {format_bytes(out_size)}")
                    with self._lock:
                        for s in self.status["files_status"]:
                            if s["status"] == "completed":
                                s["output_path"] = combined_pdf_path
                                s["output_size_bytes"] = out_size
                                s["output_size_str"] = format_bytes(out_size)
                except Exception as e:
                    self._add_log(f"PDF kayıt hatası: {e}")

        else:
            # Standart / Bağımsız Dosya Dönüştürme Modu
            for idx, file_info in enumerate(files):
                if self._cancel_flag:
                    self._add_log("İşlem kullanıcı tarafından durduruldu.")
                    break

                src_path = file_info["path"]
                src_name = file_info["name"]
                base_name = os.path.splitext(src_name)[0]

                out_filename = f"{prefix}{base_name}{suffix}.{target_format}"
                dest_path = os.path.join(output_dir, out_filename)

                # İsim çakışması önleme
                counter = 1
                while os.path.exists(dest_path) and os.path.abspath(dest_path) == os.path.abspath(src_path):
                    out_filename = f"{prefix}{base_name}{suffix}_{counter}.{target_format}"
                    dest_path = os.path.join(output_dir, out_filename)
                    counter += 1

                with self._lock:
                    self.status["current_index"] = idx + 1
                    self.status["current_file_name"] = src_name
                    self.status["overall_percent"] = round((idx / total_files) * 100, 1)
                    self.status["files_status"][idx]["status"] = "converting"

                try:
                    processed_img = self._process_single_image(
                        src_path,
                        resize_mode, resize_percent, custom_width, custom_height, keep_aspect, resample_filter,
                        rotate_angle, flip_h, flip_v, auto_orient,
                        color_mode, target_format, bg_color_rgb
                    )

                    if not processed_img:
                        raise ValueError("Görsel işlenemedi.")

                    # Format bazlı kaydetme parametreleri
                    self._save_image_to_format(
                        processed_img, dest_path, target_format, quality, lossless, strip_exif
                    )

                    out_size = os.path.getsize(dest_path)
                    total_converted_bytes += out_size
                    orig_size = file_info.get("size_bytes", 0)

                    saved_p = 0.0
                    if orig_size > 0:
                        saved_p = round(((orig_size - out_size) / orig_size) * 100, 1)

                    completed_count += 1
                    with self._lock:
                        self.status["completed_count"] = completed_count
                        self.status["files_status"][idx]["status"] = "completed"
                        self.status["files_status"][idx]["output_path"] = dest_path
                        self.status["files_status"][idx]["output_size_bytes"] = out_size
                        self.status["files_status"][idx]["output_size_str"] = format_bytes(out_size)
                        self.status["files_status"][idx]["saved_percent"] = saved_p

                    self._add_log(f"Tamamlandı: {src_name} -> {out_filename} ({format_bytes(out_size)})")

                except Exception as e:
                    failed_count += 1
                    with self._lock:
                        self.status["failed_count"] = failed_count
                        self.status["files_status"][idx]["status"] = "error"
                        self.status["files_status"][idx]["error"] = str(e)
                    self._add_log(f"HATA: {src_name} -> {str(e)}")

        # Sonuç ve Özet Hesaplama
        with self._lock:
            orig_total = self.status.get("total_original_bytes", 0)
            saved_b = orig_total - total_converted_bytes if orig_total > total_converted_bytes else 0
            saved_p = round((saved_b / orig_total * 100), 1) if orig_total > 0 else 0.0

            self.status["total_converted_bytes"] = total_converted_bytes
            self.status["saved_bytes"] = saved_b
            self.status["saved_percent"] = saved_p
            self.status["overall_percent"] = 100.0
            self.status["is_running"] = False

            if self._cancel_flag:
                self.status["status"] = "cancelled"
                self._add_log("Dönüştürme işlemi iptal edildi.")
            elif failed_count > 0 and completed_count == 0:
                self.status["status"] = "error"
                self.status["error_message"] = "Tüm dosyaların dönüşümü başarısız oldu."
                self._add_log("İşlem hatalarla tamamlandı.")
            else:
                self.status["status"] = "completed"
                self._add_log(
                    f"Dönüştürme tamamlandı! {completed_count} başarılı, {failed_count} başarısız. "
                    f"Kazanılan alan: {format_bytes(saved_b)} (%{saved_p})"
                )

    # -------------------------------------------------------------------------
    # Tekil Görsel Dönüşüm Mantığı
    # -------------------------------------------------------------------------

    def _process_single_image(
        self,
        src_path: str,
        resize_mode: str,
        resize_percent: float,
        custom_width: int,
        custom_height: int,
        keep_aspect: bool,
        resample_filter: int,
        rotate_angle: int,
        flip_h: bool,
        flip_v: bool,
        auto_orient: bool,
        color_mode: str,
        target_format: str,
        bg_color_rgb: Tuple[int, int, int]
    ) -> Optional[Image.Image]:
        """Pillow ile görseli açar, oryantasyon, döndürme, boyut ve renk dönüşümlerini uygular."""
        img = None
        ext = os.path.splitext(src_path)[1].lower()

        # 1. Görseli aç (Pillow veya magick fallback)
        try:
            img = Image.open(src_path)
            img.load()
        except Exception:
            # SVG veya Pillow'un doğrudan açamadığı formatlarda magick dene
            if os.path.isfile(self.magick_exe):
                tmp_out = os.path.join(self.temp_dir, f"magick_render_{int(time.time()*1000)}.png")
                try:
                    subprocess.run(
                        [self.magick_exe, src_path, tmp_out],
                        capture_output=True,
                        check=True
                    )
                    if os.path.isfile(tmp_out):
                        img = Image.open(tmp_out)
                        img.load()
                except Exception:
                    img = None

        if img is None:
            return None

        # 2. EXIF Otomatik Oryantasyon
        if auto_orient:
            try:
                img = ImageOps.exif_transpose(img)
            except Exception:
                pass

        # 3. Döndürme ve Aynalama
        if rotate_angle in (90, 180, 270):
            # Pillow rotate saat yönünün tersidir, expand=True ile boyut korunur
            img = img.rotate(360 - rotate_angle, expand=True)

        if flip_h:
            img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if flip_v:
            img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

        # 4. Yeniden Boyutlandırma (Resize)
        orig_w, orig_h = img.size
        new_w, new_h = orig_w, orig_h

        if resize_mode == "percent" and resize_percent > 0 and resize_percent != 100:
            scale = resize_percent / 100.0
            new_w = max(1, int(round(orig_w * scale)))
            new_h = max(1, int(round(orig_h * scale)))
        elif resize_mode in ("custom", "preset") and (custom_width > 0 or custom_height > 0):
            if custom_width > 0 and custom_height > 0:
                if keep_aspect:
                    # En boy oranını koruyarak sığdır (fit / contain)
                    scale = min(custom_width / orig_w, custom_height / orig_h)
                    new_w = max(1, int(round(orig_w * scale)))
                    new_h = max(1, int(round(orig_h * scale)))
                else:
                    new_w = custom_width
                    new_h = custom_height
            elif custom_width > 0:
                scale = custom_width / orig_w
                new_w = custom_width
                new_h = max(1, int(round(orig_h * scale)))
            elif custom_height > 0:
                scale = custom_height / orig_h
                new_w = max(1, int(round(orig_w * scale)))
                new_h = custom_height

        if (new_w, new_h) != (orig_w, orig_h):
            img = img.resize((new_w, new_h), resample=resample_filter)

        # 5. Renk Modu Dönüşümü
        if color_mode == "grayscale":
            img = ImageOps.grayscale(img)
        elif color_mode == "sepia":
            gray = ImageOps.grayscale(img)
            # Sepya tonlama efekti
            sepia_img = Image.merge("RGB", [
                gray.point(lambda p: min(255, int(p * 1.15))),
                gray.point(lambda p: int(p * 0.95)),
                gray.point(lambda p: int(p * 0.75)),
            ])
            img = sepia_img

        # 6. Şeffaflık (Alpha) ve Arka Plan Doldurma
        # Hedef format alpha kanalı desteklemiyorsa (JPG, BMP, PDF) arka plan rengiyle harmanla
        alpha_supported = target_format in ("png", "webp", "ico", "gif", "tiff")
        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)

        if has_alpha and not alpha_supported:
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            bg_image = Image.new("RGBA", img.size, bg_color_rgb + (255,))
            # Alpha composite
            img = Image.alpha_composite(bg_image, img).convert("RGB")
        elif not has_alpha and target_format == "jpg" and img.mode != "RGB":
            img = img.convert("RGB")

        return img

    def _save_image_to_format(
        self,
        img: Image.Image,
        dest_path: str,
        target_format: str,
        quality: int,
        lossless: bool,
        strip_exif: bool
    ) -> None:
        """İşlenmiş görseli seçilen formata göre optimize ederek kaydeder."""
        save_kwargs: Dict[str, Any] = {}

        if target_format in ("jpg", "jpeg"):
            if img.mode != "RGB":
                img = img.convert("RGB")
            save_kwargs["format"] = "JPEG"
            save_kwargs["quality"] = max(1, min(100, quality))
            save_kwargs["optimize"] = True
            save_kwargs["progressive"] = True

        elif target_format == "webp":
            save_kwargs["format"] = "WEBP"
            if lossless:
                save_kwargs["lossless"] = True
            else:
                save_kwargs["quality"] = max(1, min(100, quality))
                save_kwargs["method"] = 6  # En yüksek sıkıştırma verimi

        elif target_format == "png":
            save_kwargs["format"] = "PNG"
            save_kwargs["optimize"] = True
            # PNG kayıpsızdır, sıkıştırma seviyesi 1-9 (9 maksimum)
            save_kwargs["compress_level"] = 9

        elif target_format == "ico":
            save_kwargs["format"] = "ICO"
            # Windows uyumlu ikon paket boyutları
            icon_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
            # Orijinal boyuttan büyük olanları filtrele, en azından orijinal boyutu koru
            w, h = img.size
            valid_sizes = [s for s in icon_sizes if s[0] <= max(w, h)]
            if not valid_sizes:
                valid_sizes = [(min(256, w), min(256, h))]
            save_kwargs["sizes"] = valid_sizes

        elif target_format == "pdf":
            if img.mode != "RGB":
                img = img.convert("RGB")
            save_kwargs["format"] = "PDF"
            save_kwargs["resolution"] = 100.0

        elif target_format == "bmp":
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            save_kwargs["format"] = "BMP"

        elif target_format == "tiff":
            save_kwargs["format"] = "TIFF"
            save_kwargs["compression"] = "tiff_lzw"

        elif target_format == "gif":
            save_kwargs["format"] = "GIF"
            if img.mode != "P":
                img = img.convert("P", palette=Image.Palette.ADAPTIVE)

        # Üstverileri temizle
        if strip_exif and "exif" in img.info:
            save_kwargs.pop("exif", None)

        img.save(dest_path, **save_kwargs)
