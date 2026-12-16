"""
Alet Çantası - Windows Pano (Clipboard) Entegrasyon Modülü
Windows Dosya Gezgini'nden kopyalanan dosyaları (CF_HDROP),
Pano ekran alıntılarını (ImageGrab / QClipboard) ve dosya yollarını okur.
"""

import os
import sys
import time
import tempfile
from typing import List, Optional, Dict, Any

CF_HDROP = 15


def get_default_temp_dir() -> str:
    """Uygulama için geçici pano dizinini döner ve oluşturur."""
    td = os.path.join(tempfile.gettempdir(), "alet_cantasi", "clipboard")
    os.makedirs(td, exist_ok=True)
    return td


def get_clipboard_file_paths(max_retries: int = 3) -> List[str]:
    """
    Windows panosundaki kopyalanmış dosya yollarını döner.
    1. Win32 CF_HDROP (Windows Gezgini'nden kopyalanan dosyalar)
    2. PyQt6 QClipboard (URL/yerel dosya listesi)
    3. Pano metninde yer alan geçerli dosya yolları
    """
    for attempt in range(max_retries):
        paths: List[str] = []

        # 1. Win32 CF_HDROP API
        try:
            import ctypes
            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32
            if user32.OpenClipboard(None):
                try:
                    h_drop = user32.GetClipboardData(CF_HDROP)
                    if h_drop:
                        count = shell32.DragQueryFileW(h_drop, 0xFFFFFFFF, None, 0)
                        buffer = ctypes.create_unicode_buffer(1024)
                        for i in range(count):
                            length = shell32.DragQueryFileW(h_drop, i, buffer, 1024)
                            if length > 0:
                                p = buffer[:length]
                                if os.path.exists(p):
                                    norm = os.path.normpath(p)
                                    if norm not in paths:
                                        paths.append(norm)
                finally:
                    user32.CloseClipboard()
        except Exception:
            pass

        # 2. PyQt6 QMimeData URLs (Eğer Win32 boş dönerse veya yedek olarak)
        if not paths:
            try:
                from PyQt6.QtWidgets import QApplication
                app = QApplication.instance() or QApplication([])
                cb = app.clipboard()
                mime = cb.mimeData()
                if mime and mime.hasUrls():
                    for url in mime.urls():
                        p = url.toLocalFile()
                        if p and os.path.exists(p):
                            norm = os.path.normpath(p)
                            if norm not in paths:
                                paths.append(norm)
            except Exception:
                pass

        # 3. Pano metninde satır satır dosya yolu var mı?
        if not paths:
            try:
                from PyQt6.QtWidgets import QApplication
                app = QApplication.instance() or QApplication([])
                text = app.clipboard().text()
                if text:
                    for line in text.splitlines():
                        clean = line.strip().strip('"').strip("'")
                        if clean and os.path.exists(clean):
                            norm = os.path.normpath(clean)
                            if norm not in paths:
                                paths.append(norm)
            except Exception:
                pass

        if paths:
            return paths

        if attempt < max_retries - 1:
            time.sleep(0.05)

    return []


def get_clipboard_image(max_retries: int = 3):
    """
    Panodaki ekran alıntısı veya kopyalanmış görseli PIL Image nesnesi olarak döner.
    Yoksa None döner.
    """
    for attempt in range(max_retries):
        # 1. PyQt6 QClipboard (Windows CF_DIB ve DIBV5 formatları)
        try:
            from PyQt6.QtWidgets import QApplication
            from PIL import Image
            import io
            app = QApplication.instance() or QApplication([])
            cb = app.clipboard()
            qimg = cb.image()
            if not qimg.isNull():
                from PyQt6.QtCore import QBuffer, QIODevice
                buf = QBuffer()
                buf.open(QIODevice.OpenModeFlag.ReadWrite)
                qimg.save(buf, "PNG")
                img_bytes = bytes(buf.data())
                if img_bytes:
                    return Image.open(io.BytesIO(img_bytes))
        except Exception:
            pass

        # 2. Pillow ImageGrab (Doğrudan ekran alıntısı yakalama)
        try:
            from PIL import Image, ImageGrab
            grabbed = ImageGrab.grabclipboard()
            if isinstance(grabbed, Image.Image):
                return grabbed
        except Exception:
            pass

        if attempt < max_retries - 1:
            time.sleep(0.06)

    return None


def save_clipboard_image_to_temp(temp_dir: Optional[str] = None, prefix: str = "pano_gorseli") -> Optional[str]:
    """
    Panodaki görseli geçici bir PNG dosyası olarak kaydeder ve yolunu döner.
    Panoda görsel yoksa None döner.
    """
    img = get_clipboard_image()
    if img is None:
        return None

    try:
        from PIL import Image
        target_dir = temp_dir or get_default_temp_dir()
        timestamp = int(time.time() * 1000)
        file_name = f"{prefix}_{timestamp}.png"
        target_path = os.path.join(target_dir, file_name)

        # Şeffaflık veya RGB dönüşümü
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            img.save(target_path, format="PNG")
        else:
            rgb = img.convert("RGB")
            rgb.save(target_path, format="PNG")

        return target_path
    except Exception as e:
        print(f"[clipboard_helper] Görsel diske kaydedilemedi: {e}")
        return None


def get_clipboard_data(temp_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Panonun tüm içeriğini tek seferde ayrıştırıp sözlük olarak döner.
    """
    files = get_clipboard_file_paths()
    img_path = None
    has_image = False

    # Eğer kopyalanan dosya yoksa, ekran alıntısı veya görsel ara
    if not files:
        img_path = save_clipboard_image_to_temp(temp_dir=temp_dir)
        has_image = bool(img_path)

    return {
        "files": files,
        "has_image": has_image,
        "image_path": img_path,
        "count": len(files) + (1 if has_image else 0),
    }
