"""
QR Kod Tarayıcı - Python Arka Plan Araç Sınıfı
OpenCV (cv2) ve Pillow (PIL) kullanarak dosyadan, panodan veya kameradan QR kodları okur.
"""

import os
import io
import time
import base64
from typing import Dict, Any, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageGrab
import webview


class Tool:
    """QR Kod Tarama Aracı."""

    def __init__(self):
        # OpenCV 5+ / modern Aruco tabanlı dedektör (çok daha dayanıklı)
        self.detector_aruco = cv2.QRCodeDetectorAruco() if hasattr(cv2, "QRCodeDetectorAruco") else None
        # Klasik OpenCV dedektörü
        self.detector_classic = cv2.QRCodeDetector()

    def _try_detect_candidates(self, img: np.ndarray) -> Tuple[Optional[str], Optional[list]]:
        """Aruco ve Classic dedektörleri ile tekli veya çoklu QR tespiti dener."""
        if img is None or img.size == 0:
            return None, None

        # 1. Aruco dedektör
        if self.detector_aruco is not None:
            try:
                val, pts, _ = self.detector_aruco.detectAndDecode(img)
                if val and val.strip():
                    return val.strip(), pts.tolist() if pts is not None else None
            except Exception:
                pass
            try:
                ret, infos, pts, _ = self.detector_aruco.detectAndDecodeMulti(img)
                if ret and infos:
                    for s in infos:
                        if s and s.strip():
                            return s.strip(), pts.tolist() if pts is not None else None
            except Exception:
                pass

        # 2. Klasik dedektör
        try:
            val, pts, _ = self.detector_classic.detectAndDecode(img)
            if val and val.strip():
                return val.strip(), pts.tolist() if pts is not None else None
        except Exception:
            pass
        try:
            ret, infos, pts, _ = self.detector_classic.detectAndDecodeMulti(img)
            if ret and infos:
                for s in infos:
                    if s and s.strip():
                        return s.strip(), pts.tolist() if pts is not None else None
        except Exception:
            pass

        return None, None

    def _bytes_to_mat(self, bytes_data: bytes) -> Optional[np.ndarray]:
        """
        Byte verisinden BGR OpenCV matrisi oluşturur.
        Şeffaf (RGBA / Saydam) görselleri beyaz zeminle birleştirerek kararma sorununu engeller.
        """
        try:
            pil_img = Image.open(io.BytesIO(bytes_data))
            if pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info):
                rgba = pil_img.convert("RGBA")
                white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                merged = Image.alpha_composite(white_bg, rgba).convert("RGB")
                return cv2.cvtColor(np.array(merged), cv2.COLOR_RGB2BGR)
            elif pil_img.mode != "RGB":
                rgb = pil_img.convert("RGB")
                return cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
            else:
                return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        except Exception:
            try:
                arr = np.frombuffer(bytes_data, dtype=np.uint8)
                return cv2.imdecode(arr, cv2.IMREAD_COLOR)
            except Exception:
                return None

    def _decode_mat(self, mat: np.ndarray) -> Tuple[Optional[str], Optional[list]]:
        """
        Ultra kararlı, çok aşamalı QR kod çözümleme boru hattı:
        1. Orijinal BGR matrisi (Aruco & Classic dedektörler)
        2. Gri tonlama ve sessiz alan (Quiet zone) kenarlık ekleme
        3. Çoklu ölçeklendirme (Multi-scale pyramid: 600px, 800px, 1000px, 1200px)
        4. Kontrast iyileştirme (CLAHE)
        5. Otsu eşikleme
        6. Morfolojik modül genişletme (Erozyon ile siyah modülleri büyütme)
           -> Kalp, yıldız, daire ve noktalı stilize QR kodları birleştirir!
        7. Gauss bulanıklaştırma + Otsu eşikleme (Ayrık modül parçalarını tek bir gövdeye dönüştürür)
        8. Ters çevrilmiş negatif (Karanlık zeminli QR kodlar) + morfoloji
        9. Adaptif Gauss eşikleme
        10. Tekil renk kanalları analizi (B, G, R kanalları)
        11. 90/180/270 derece döndürme toleransı
        """
        if mat is None or mat.size == 0:
            return None, None

        # 1. Orijinal matrisi doğrudan dene
        val, pts = self._try_detect_candidates(mat)
        if val:
            return val, pts

        # Gri formata çevir
        if len(mat.shape) == 3:
            gray = cv2.cvtColor(mat, cv2.COLOR_BGR2GRAY)
        else:
            gray = mat.copy()

        val, pts = self._try_detect_candidates(gray)
        if val:
            return val, pts

        h, w = gray.shape[:2]

        # 2. Beyaz kenarlık (Quiet zone) ekleme - Kırpılmış QR ekran alıntıları için kritik
        pad = max(25, int(min(h, w) * 0.12))
        padded_gray = cv2.copyMakeBorder(gray, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
        val, pts = self._try_detect_candidates(padded_gray)
        if val:
            return val, pts

        # 3. Boyut ölçeklendirme (Çok büyük veya çok küçük görseller)
        max_dim = max(h, w)
        if max_dim > 1200:
            for target_size in (800, 1000):
                sc = target_size / float(max_dim)
                nw, nh = int(padded_gray.shape[1] * sc), int(padded_gray.shape[0] * sc)
                scaled = cv2.resize(padded_gray, (nw, nh), interpolation=cv2.INTER_AREA)
                val, pts = self._try_detect_candidates(scaled)
                if val:
                    return val, pts
        elif max_dim < 300:
            sc = 600.0 / float(max_dim)
            nw, nh = int(padded_gray.shape[1] * sc), int(padded_gray.shape[0] * sc)
            scaled = cv2.resize(padded_gray, (nw, nh), interpolation=cv2.INTER_CUBIC)
            val, pts = self._try_detect_candidates(scaled)
            if val:
                return val, pts

        # 4. Kontrast iyileştirme (CLAHE)
        try:
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(padded_gray)
            val, pts = self._try_detect_candidates(enhanced)
            if val:
                return val, pts
        except Exception:
            enhanced = padded_gray

        # 5. Otsu Eşikleme
        try:
            _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            val, pts = self._try_detect_candidates(thresh)
            if val:
                return val, pts
        except Exception:
            thresh = enhanced

        # 6. Morfolojik Modül Genişletme (Erozyon ile siyah/karanlık modülleri büyütme)
        # Kalp, yıldız, daire, noktalı stilize QR kodlardaki boşlukları kapatıp katı modüllere bağlar
        try:
            for ksize in (3, 5, 7, 9, 11, 13):
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
                eroded = cv2.erode(thresh, kernel)
                val, pts = self._try_detect_candidates(eroded)
                if val:
                    return val, pts
                # Grayscale üzerinde de erozyon dene
                eroded_gray = cv2.erode(enhanced, kernel)
                val, pts = self._try_detect_candidates(eroded_gray)
                if val:
                    return val, pts
        except Exception:
            pass

        # 7. Gauss Bulanıklaştırma + Eşikleme (Ayrık mikro şekilleri eritip solid bloklara birleştirir)
        try:
            for bsize in (5, 7, 9, 11):
                blurred = cv2.GaussianBlur(enhanced, (bsize, bsize), 0)
                _, bth = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                val, pts = self._try_detect_candidates(bth)
                if val:
                    return val, pts
        except Exception:
            pass

        # 8. Ters Çevrilmiş Negatif (Karanlık zeminli QR kodlar)
        try:
            inv_gray = cv2.bitwise_not(enhanced)
            val, pts = self._try_detect_candidates(inv_gray)
            if val:
                return val, pts
            _, thresh_inv = cv2.threshold(inv_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            val, pts = self._try_detect_candidates(thresh_inv)
            if val:
                return val, pts
            for ksize in (3, 5, 7, 9):
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
                eroded_inv = cv2.erode(thresh_inv, kernel)
                val, pts = self._try_detect_candidates(eroded_inv)
                if val:
                    return val, pts
        except Exception:
            pass

        # 9. Uyarlanabilir Eşikleme (Adaptive Thresholding)
        try:
            adaptive = cv2.adaptiveThreshold(
                enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 5
            )
            val, pts = self._try_detect_candidates(adaptive)
            if val:
                return val, pts
        except Exception:
            pass

        # 10. Renk Kanalı Analizi (Mavi, kırmızı veya özel renkli QR kodlar için)
        if len(mat.shape) == 3:
            try:
                channels = cv2.split(mat)
                for ch in channels:
                    pad_ch = cv2.copyMakeBorder(ch, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
                    _, ch_th = cv2.threshold(pad_ch, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    val, pts = self._try_detect_candidates(ch_th)
                    if val:
                        return val, pts
                    for ksize in (5, 7, 9):
                        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
                        ch_eroded = cv2.erode(ch_th, kernel)
                        val, pts = self._try_detect_candidates(ch_eroded)
                        if val:
                            return val, pts
            except Exception:
                pass

        # 11. Döndürme Toleransı (90, 180, 270 derece)
        try:
            for rot in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE):
                rotated = cv2.rotate(padded_gray, rot)
                val, pts = self._try_detect_candidates(rotated)
                if val:
                    return val, pts
                for ksize in (5, 7):
                    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
                    rot_eroded = cv2.erode(rotated, kernel)
                    val, pts = self._try_detect_candidates(rot_eroded)
                    if val:
                        return val, pts
        except Exception:
            pass

        return None, None

    def _mat_to_thumbnail(self, mat: np.ndarray, max_dim: int = 360) -> str:
        """Görseli arayüzde önizlemek için küçük boyutlu Data URL'e dönüştürür."""
        try:
            h, w = mat.shape[:2]
            if max(h, w) > max_dim:
                scale = max_dim / float(max(h, w))
                new_w = max(1, int(w * scale))
                new_h = max(1, int(h * scale))
                resized = cv2.resize(mat, (new_w, new_h), interpolation=cv2.INTER_AREA)
            else:
                resized = mat

            is_success, buffer = cv2.imencode(".png", resized)
            if is_success:
                b64 = base64.b64encode(buffer).decode("ascii")
                return f"data:image/png;base64,{b64}"
        except Exception:
            pass
        return ""

    def scan_file_dialog(self) -> Dict[str, Any]:
        """
        Sistem dosya seçici penceresi açarak kullanıcının bir resim dosyası seçmesini sağlar.
        """
        try:
            if not webview.windows:
                return {"success": False, "error": "Pencere bulunamadı."}

            window = webview.windows[0]
            file_types = (
                "Resim Dosyaları (*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.jfif;*.svg)",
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
                return {"success": False, "error": "Dosya bulunamadı."}

            with open(file_path, "rb") as f:
                bytes_data = f.read()

            # SVG desteği (Frontend tarafında rasterize edilmek üzere veri aktarımı)
            if file_path.lower().endswith(".svg"):
                b64 = base64.b64encode(bytes_data).decode("ascii")
                data_url = f"data:image/svg+xml;base64,{b64}"
                return {
                    "success": True,
                    "is_svg": True,
                    "data_url": data_url,
                    "file_name": os.path.basename(file_path),
                }

            mat = self._bytes_to_mat(bytes_data)

            if mat is None:
                return {"success": False, "error": "Resim dosyası okunamadı veya biçim desteklenmiyor."}

            decoded_text, pts = self._decode_mat(mat)
            thumb = self._mat_to_thumbnail(mat)

            if decoded_text:
                return {
                    "success": True,
                    "text": decoded_text,
                    "file_name": os.path.basename(file_path),
                    "file_path": file_path,
                    "thumbnail": thumb,
                }
            else:
                return {
                    "success": False,
                    "error": "Görsel içinde geçerli bir QR kod tespit edilemedi.",
                    "thumbnail": thumb,
                    "file_name": os.path.basename(file_path),
                }

        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_image_data(self, data_url: str) -> Dict[str, Any]:
        """
        Base64 kodlanmış görsel verisini (dosya yükleme, sürükle-bırak veya kamera karesi) çözer.
        """
        try:
            if "," in data_url:
                base64_data = data_url.split(",", 1)[1]
            else:
                base64_data = data_url

            img_bytes = base64.b64decode(base64_data)
            mat = self._bytes_to_mat(img_bytes)

            if mat is None:
                return {"success": False, "error": "Görsel verisi ayrıştırılamadı."}

            decoded_text, pts = self._decode_mat(mat)
            thumb = self._mat_to_thumbnail(mat)

            if decoded_text:
                return {
                    "success": True,
                    "text": decoded_text,
                    "thumbnail": thumb,
                }
            else:
                return {
                    "success": False,
                    "error": "QR kod tespit edilemedi.",
                    "thumbnail": thumb,
                }

        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_clipboard(self) -> Dict[str, Any]:
        """
        Windows Panosundaki (Clipboard) görseli veya kopyalanmış resim dosyasını doğrudan tarar.
        PyQt6 QClipboard ve Pillow ImageGrab entegrasyonu ile tüm pano formatlarını destekler.
        """
        try:
            mat = None
            source_label = "Panodaki Görsel"

            # 1. Yöntem: PyQt6 QClipboard (Windows panosundan CF_DIB ve QImage formatını doğrudan okur)
            try:
                from PyQt6.QtWidgets import QApplication
                app = QApplication.instance() or QApplication([])
                cb = app.clipboard()
                qimg = cb.image()
                if not qimg.isNull():
                    qimg = qimg.convertToFormat(qimg.Format.Format_RGB32)
                    ptr = qimg.bits()
                    ptr.setsize(qimg.sizeInBytes())
                    arr = np.frombuffer(ptr, np.uint8).reshape((qimg.height(), qimg.width(), 4))
                    mat = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)
                    source_label = "Windows Panosu (Ekran Görüntüsü)"

                # Panoda kopyalanmış dosya yolu varsa
                if mat is None:
                    mime = cb.mimeData()
                    if mime and mime.hasUrls():
                        urls = mime.urls()
                        for url in urls:
                            local_file = url.toLocalFile()
                            if os.path.isfile(local_file):
                                with open(local_file, "rb") as f:
                                    b = f.read()
                                mat = self._bytes_to_mat(b)
                                if mat is not None:
                                    source_label = f"Kopyalanan Dosya ({os.path.basename(local_file)})"
                                    break
            except Exception:
                pass

            # 2. Yöntem: Pillow ImageGrab
            if mat is None:
                try:
                    grabbed = ImageGrab.grabclipboard()
                    if isinstance(grabbed, Image.Image):
                        if grabbed.mode in ("RGBA", "LA") or (grabbed.mode == "P" and "transparency" in grabbed.info):
                            rgba = grabbed.convert("RGBA")
                            white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                            merged = Image.alpha_composite(white_bg, rgba).convert("RGB")
                            mat = cv2.cvtColor(np.array(merged), cv2.COLOR_RGB2BGR)
                        else:
                            rgb_im = grabbed.convert("RGB")
                            mat = cv2.cvtColor(np.array(rgb_im), cv2.COLOR_RGB2BGR)
                        source_label = "Windows Panosu (Görsel)"
                    elif isinstance(grabbed, list) and len(grabbed) > 0:
                        for path in grabbed:
                            if os.path.isfile(path):
                                with open(path, "rb") as f:
                                    bytes_data = f.read()
                                mat = self._bytes_to_mat(bytes_data)
                                if mat is not None:
                                    source_label = f"Kopyalanan Dosya ({os.path.basename(path)})"
                                    break
                except Exception:
                    pass

            # 3. Yöntem: clipboard_helper CF_HDROP dosyalarını kontrol et
            if mat is None:
                try:
                    import clipboard_helper
                    clip_files = clipboard_helper.get_clipboard_file_paths()
                    for path in clip_files:
                        if os.path.isfile(path):
                            with open(path, "rb") as f:
                                bytes_data = f.read()
                            mat = self._bytes_to_mat(bytes_data)
                            if mat is not None:
                                source_label = f"Kopyalanan Dosya ({os.path.basename(path)})"
                                break
                except Exception:
                    pass

            if mat is None:
                return {
                    "success": False,
                    "error": "Panoda herhangi bir görsel veya resim dosyası bulunamadı. Lütfen bir resmi kopyalayıp (PrtScn / Win+Shift+S / Kopyala) tekrar deneyin.",
                }

            decoded_text, pts = self._decode_mat(mat)
            thumb = self._mat_to_thumbnail(mat)

            if decoded_text:
                return {
                    "success": True,
                    "text": decoded_text,
                    "source": source_label,
                    "thumbnail": thumb,
                }
            else:
                return {
                    "success": False,
                    "error": "Görsel içinde geçerli bir QR kod tespit edilemedi.",
                    "source": source_label,
                    "thumbnail": thumb,
                }
        except Exception as e:
            return {"success": False, "error": f"Pano okunurken hata: {str(e)}"}

    def paste_clipboard(self) -> Dict[str, Any]:
        """Alet Çantası ortak paste_clipboard protokolü."""
        return self.scan_clipboard()

    def scan_camera_native(self) -> Dict[str, Any]:
        """
        Yerel OpenCV kamera penceresini açar.
        Kamera indekslerini dener, DirectShow arayüzünü destekler.
        ESC, 'q' veya pencere (X) butonu ile kapatılabilir.
        """
        cap = None
        window_name = "QR Kod Tarayici - Canli Kamera (Kapatmak icin ESC veya Q)"
        try:
            # 0 ve 1 kamera indekslerini dene
            for cam_idx in (0, 1):
                cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW)
                if cap.isOpened():
                    break
                cap.release()
                cap = cv2.VideoCapture(cam_idx)
                if cap.isOpened():
                    break
                cap.release()
                cap = None

            if cap is None or not cap.isOpened():
                return {"success": False, "error": "Kamera cihazı açılamadı veya başka bir uygulama tarafından kullanılıyor."}

            cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)

            detected_text = None
            frame_count = 0

            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                frame_count += 1
                display = frame.copy()
                h, w = display.shape[:2]

                # Hedef vizör kılavuzu (Merkez kare)
                box_size = min(h, w) // 2
                x1 = (w - box_size) // 2
                y1 = (h - box_size) // 2
                x2 = x1 + box_size
                y2 = y1 + box_size

                # Her 2 karede bir tara
                if frame_count % 2 == 0:
                    # Önce merkez kareyi tara (Daha hızlı ve odaklı)
                    roi = frame[y1:y2, x1:x2]
                    val, pts = self._decode_mat(roi)
                    if not val:
                        # Bulunamazsa tüm kareyi tara
                        val, pts = self._decode_mat(frame)

                    if val:
                        detected_text = val
                        cv2.rectangle(display, (x1, y1), (x2, y2), (60, 220, 60), 3)
                        cv2.putText(
                            display,
                            "QR KOD BULUNDU!",
                            (x1, max(30, y1 - 15)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8,
                            (60, 220, 60),
                            2,
                        )
                        cv2.imshow(window_name, display)
                        cv2.waitKey(400)
                        break

                # Vizör çerçevesi
                cv2.rectangle(display, (x1, y1), (x2, y2), (242, 101, 88), 1)
                corner_len = 25
                color = (242, 101, 88)
                thick = 3
                cv2.line(display, (x1, y1), (x1 + corner_len, y1), color, thick)
                cv2.line(display, (x1, y1), (x1, y1 + corner_len), color, thick)
                cv2.line(display, (x2, y1), (x2 - corner_len, y1), color, thick)
                cv2.line(display, (x2, y1), (x2, y1 + corner_len), color, thick)
                cv2.line(display, (x1, y2), (x1 + corner_len, y2), color, thick)
                cv2.line(display, (x1, y2), (x1, y2 - corner_len), color, thick)
                cv2.line(display, (x2, y2), (x2 - corner_len, y2), color, thick)
                cv2.line(display, (x2, y2), (x2, y2 - corner_len), color, thick)

                cv2.putText(
                    display,
                    "QR Kodu Vizore Dogrultun [ESC: Kapat]",
                    (x1 - 20, y2 + 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2,
                )

                cv2.imshow(window_name, display)
                key = cv2.waitKey(15) & 0xFF
                if key == 27 or key == ord("q") or key == ord("Q"):
                    break

                # Pencere çarpı (X) butonuna tıklandı mı kontrol et
                try:
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        break
                except Exception:
                    pass

            cv2.destroyAllWindows()
            if cap:
                cap.release()

            if detected_text:
                return {"success": True, "text": detected_text}
            else:
                return {"success": False, "cancelled": True}

        except Exception as e:
            if cap:
                cap.release()
            cv2.destroyAllWindows()
            return {"success": False, "error": str(e)}
