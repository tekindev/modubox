"""
QR Kod Oluşturucu - Python Arka Plan Araç Sınıfı
qrcode ve Pillow kullanarak QR matrisi ve görsel kaydetme işlemleri sağlar.
"""

import os
import base64
import binascii
from typing import Dict, Any, Optional
import qrcode
from qrcode.constants import (
    ERROR_CORRECT_L,
    ERROR_CORRECT_M,
    ERROR_CORRECT_Q,
    ERROR_CORRECT_H,
)
import webview

EC_MAP = {
    "L": ERROR_CORRECT_L,
    "M": ERROR_CORRECT_M,
    "Q": ERROR_CORRECT_Q,
    "H": ERROR_CORRECT_H,
}


class Tool:
    """QR Kod Oluşturucu Aracı."""

    def __init__(self):
        pass

    def get_qr_matrix(self, text: str, error_correction: str = "H") -> Dict[str, Any]:
        """
        Verilen metin için QR modül matrisini (2D boolean dizisi) ve
        bulucu desen (finder pattern) koordinatlarını hesaplar.
        """
        if not text:
            text = " "

        ec = EC_MAP.get(error_correction.upper(), ERROR_CORRECT_H)
        qr = qrcode.QRCode(
            version=None,
            error_correction=ec,
            box_size=10,
            border=0,
        )
        qr.add_data(text)
        qr.make(fit=True)

        modules = qr.modules
        count = qr.modules_count
        version = qr.version
        
        try:
            from qrcode.util import pattern_position
            alignment_positions = pattern_position(version) if version and version > 1 else []
        except Exception:
            alignment_positions = []

        return {
            "success": True,
            "modules": modules,
            "count": count,
            "version": version,
            "alignment_positions": alignment_positions,
            "text": text,
            "ec": error_correction.upper(),
        }

    def save_qr_file(self, data_url: str, default_name: str = "alet_cantasi_qr.png") -> Dict[str, Any]:
        """
        İşletim sistemi 'Farklı Kaydet' diyaloğunu açar ve görseli kullanıcı dosya yoluna yazar.
        data_url: 'data:image/png;base64,...' veya 'data:image/svg+xml;charset=utf-8,...'
        """
        try:
            if not webview.windows:
                return {"success": False, "error": "Pencere referansı bulunamadı."}

            window = webview.windows[0]
            is_svg = "svg" in data_url.lower() or default_name.lower().endswith(".svg")
            
            file_filter = "SVG Dosyası (*.svg)" if is_svg else "PNG Görseli (*.png);;Tüm Dosyalar (*.*)"
            save_path = window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=default_name,
                file_types=(file_filter, "Tüm Dosyalar (*.*)")
            )

            if not save_path:
                return {"success": False, "cancelled": True}

            chosen_path = save_path if isinstance(save_path, str) else save_path[0]

            if is_svg:
                # SVG metin içeriği
                if "," in data_url:
                    content = data_url.split(",", 1)[1]
                    # URL decode
                    import urllib.parse
                    svg_text = urllib.parse.unquote(content)
                else:
                    svg_text = data_url

                with open(chosen_path, "w", encoding="utf-8") as f:
                    f.write(svg_text)
            else:
                # Base64 PNG verisi
                if "," in data_url:
                    base64_data = data_url.split(",", 1)[1]
                else:
                    base64_data = data_url

                img_bytes = base64.b64decode(base64_data)
                with open(chosen_path, "wb") as f:
                    f.write(img_bytes)

            return {"success": True, "saved_path": chosen_path}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def copy_image_to_clipboard(self, data_url: str) -> Dict[str, Any]:
        """
        Base64 formatındaki QR görselini Windows panosuna (Clipboard) kopyalar.
        """
        try:
            if "," in data_url:
                base64_data = data_url.split(",", 1)[1]
            else:
                base64_data = data_url

            img_bytes = base64.b64decode(base64_data)

            # PyQt6 QClipboard kullanarak panoya kopyala
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtGui import QClipboard, QImage

            app = QApplication.instance() or QApplication([])
            qimg = QImage.fromData(img_bytes)
            if qimg.isNull():
                return {"success": False, "error": "Görsel formatı ayrıştırılamadı."}

            clipboard = app.clipboard()
            clipboard.setImage(qimg)
            return {"success": True}

        except Exception as e:
            return {"success": False, "error": str(e)}
