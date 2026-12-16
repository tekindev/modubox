"""
Belge Dönüştürücü (Document Converter) Aracı.
Belgeler (DOCX, PDF, EPUB, TXT, HTML, MD, ODT, RTF) ve resimler (PNG, JPG, WEBP vb.)
arasında çift yönlü dönüşüm; klasördeki veya listedeki tüm dosya ve görselleri
tek bir nihai belgede birleştirme (Merge to Single Document) desteği sağlar.
"""

import os
import sys
import io
import time
import shutil
import base64
import threading
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from PIL import Image

try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QTextDocument, QPdfWriter, QPageSize, QPageLayout
    from PyQt6.QtCore import QSizeF, QMarginsF
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False

try:
    import webview
except ImportError:
    webview = None


# Desteklenen Giriş Uzantıları
DOCUMENT_EXTENSIONS = {
    ".docx", ".pdf", ".txt", ".md", ".markdown", ".html", ".htm",
    ".epub", ".odt", ".rtf", ".csv", ".tsv", ".xml", ".ipynb", ".latex", ".tex"
}

IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif", ".gif"
}

ALL_SUPPORTED_EXTENSIONS = DOCUMENT_EXTENSIONS | IMAGE_EXTENSIONS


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


class Tool:
    """Belge ve Resim Dönüştürücü / Birleştirici Sınıfı."""

    def __init__(self):
        base_module_dir = os.path.dirname(os.path.abspath(__file__))
        possible_tools = [
            os.path.abspath(os.path.join(base_module_dir, "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "modules", "tools_tools")),
        ]
        self.tools_dir = next((p for p in possible_tools if os.path.isdir(p)), possible_tools[0])
        self.pandoc_exe = os.path.join(self.tools_dir, "pandoc.exe")

        if not os.path.isfile(self.pandoc_exe):
            which_pandoc = shutil.which("pandoc")
            if which_pandoc:
                self.pandoc_exe = which_pandoc

        self.temp_dir = os.path.abspath(os.path.join(base_module_dir, "..", "..", "..", "scratch", "doc_converter_temp"))
        os.makedirs(self.temp_dir, exist_ok=True)

        # Thread & İşlem Kontrolü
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
            "overall_percent": 0.0,
            "output_dir": self.get_default_output_folder(),
            "final_output_folder": "",
            "is_merged": False,
            "merged_output_path": "",
            "files_status": [],
            "logs": [],
            "error_message": "",
        }

    # -------------------------------------------------------------------------
    # Temel Yardımcı Metodlar
    # -------------------------------------------------------------------------

    def get_default_output_folder(self) -> str:
        """Kullanıcının varsayılan Belgeler / İndirilenler klasör yolunu döner."""
        documents = os.path.join(os.path.expanduser("~"), "Documents")
        if os.path.isdir(documents):
            return documents
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(downloads):
            return downloads
        return os.path.expanduser("~")

    def get_initial_data(self) -> Dict[str, Any]:
        """Arayüz ilk açıldığında format seçenekleri ve ayarları döner."""
        return {
            "pandoc_available": os.path.isfile(self.pandoc_exe),
            "pyqt_available": PYQT_AVAILABLE,
            "default_output_dir": self.get_default_output_folder(),
            "target_formats": [
                {"id": "pdf", "label": "PDF", "ext": "pdf"},
                {"id": "docx", "label": "DOCX", "ext": "docx"},
                {"id": "html", "label": "HTML5", "ext": "html"},
                {"id": "txt", "label": "TXT", "ext": "txt"},
                {"id": "epub", "label": "EPUB", "ext": "epub"},
                {"id": "md", "label": "MD", "ext": "md"},
                {"id": "odt", "label": "ODT", "ext": "odt"},
                {"id": "rtf", "label": "RTF", "ext": "rtf"},
            ]
        }

    def _file_to_info(self, file_path: str, rel_path: str = "") -> Optional[Dict[str, Any]]:
        """Dosya yolundan meta bilgileri (tür, boyut, uzantı) çıkarır."""
        if not os.path.isfile(file_path):
            return None

        ext = os.path.splitext(file_path)[1].lower()
        if ext not in ALL_SUPPORTED_EXTENSIONS:
            return None

        size = os.path.getsize(file_path)
        name = os.path.basename(file_path)

        is_image = ext in IMAGE_EXTENSIONS
        type_category = "image" if is_image else "document"

        # Görseller için küçük önizleme üret
        thumb_base64 = ""
        dimensions = ""
        if is_image:
            try:
                with Image.open(file_path) as img:
                    w, h = img.size
                    dimensions = f"{w} × {h}"
                    thumb = img.copy()
                    thumb.thumbnail((80, 80), Image.Resampling.BILINEAR)
                    buf = io.BytesIO()
                    thumb.convert("RGB").save(buf, format="JPEG", quality=70)
                    thumb_base64 = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
            except Exception:
                pass

        return {
            "id": f"doc_{abs(hash(file_path))}_{int(time.time()*1000)}",
            "path": file_path,
            "name": name,
            "rel_path": rel_path if rel_path else name,
            "ext": ext.lstrip(".").upper(),
            "type": type_category,
            "dimensions": dimensions,
            "size_bytes": size,
            "size_str": format_bytes(size),
            "thumb": thumb_base64,
            "status": "pending",  # "pending", "converting", "completed", "error"
            "output_path": "",
            "output_size_str": "",
            "error": "",
        }

    # -------------------------------------------------------------------------
    # Dosya ve Klasör Seçim Metodları
    # -------------------------------------------------------------------------

    def select_single_file(self) -> Dict[str, Any]:
        """Tekil dosya seçimi diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=False,
                    file_types=("Tüm Belgeler ve Resimler (*.docx;*.pdf;*.txt;*.md;*.html;*.epub;*.odt;*.rtf;*.png;*.jpg;*.jpeg;*.webp)", "Tüm Dosyalar (*.*)")
                )
                if chosen and len(chosen) > 0:
                    info = self._file_to_info(chosen[0])
                    if info:
                        return {"success": True, "files": [info]}
                    return {"success": False, "error": "Desteklenmeyen dosya türü."}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_multiple_files(self) -> Dict[str, Any]:
        """Birden fazla belge veya resim seçimi diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=True,
                    file_types=("Tüm Belgeler ve Resimler (*.docx;*.pdf;*.txt;*.md;*.html;*.epub;*.odt;*.rtf;*.png;*.jpg;*.jpeg;*.webp)", "Tüm Dosyalar (*.*)")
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
        """Klasör seçici diyalog açar ve içindeki tüm belge ve resimleri listeler."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    return self.scan_folder_path(chosen[0])
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_folder_path(self, folder_path: str, recursive: bool = True) -> Dict[str, Any]:
        """Verilen klasördeki tüm belge ve görselleri tarar."""
        if not os.path.isdir(folder_path):
            return {"success": False, "error": f"Klasör bulunamadı: {folder_path}"}

        collected_files = []
        try:
            for root, dirs, files in os.walk(folder_path):
                # Doğal alfabetik sıralama
                for f in sorted(files):
                    ext = os.path.splitext(f)[1].lower()
                    if ext in ALL_SUPPORTED_EXTENSIONS:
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
        """Çıktı klasörü seçmek için diyalog açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    return {"success": True, "path": chosen[0]}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_output_folder(self, folder_path: str = "") -> Dict[str, Any]:
        """Hedef çıktı klasörünü Windows Explorer'da açar."""
        target = folder_path or self.status.get("final_output_folder") or self.status.get("output_dir")
        if not target or not os.path.isdir(target):
            return {"success": False, "error": "Geçerli bir çıktı klasörü bulunamadı."}

        try:
            os.startfile(target)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def add_paths(self, paths: List[str]) -> Dict[str, Any]:
        """Verilen disk dosya ve klasör yollarını ayrıştırıp desteklenenleri listeler."""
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

    def import_pasted_image(self, data_url: str) -> Dict[str, Any]:
        """Panodan yapıştırılan Base64 görselini geçici dosyaya kaydedip belge listesine ekler."""
        try:
            if not data_url or "," not in data_url:
                return {"success": False, "error": "Geçersiz pano görseli verisi."}

            header, base64_data = data_url.split(",", 1)
            img_bytes = base64.b64decode(base64_data)

            timestamp = int(time.time() * 1000)
            temp_file_name = f"pano_belge_{timestamp}.png"
            temp_path = os.path.join(self.temp_dir, temp_file_name)

            with open(temp_path, "wb") as f:
                f.write(img_bytes)

            info = self._file_to_info(temp_path, temp_file_name)
            if info:
                return {"success": True, "files": [info]}
            return {"success": False, "error": "Görsel verisi çözümlenemedi."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def paste_clipboard(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanan dosyaları veya ekran alıntısını doğrudan içe aktarır."""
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

            return {"success": False, "error": "Panoda geçerli bir belge, resim veya dosya bulunamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # -------------------------------------------------------------------------
    # Dönüştürme Başlatma ve İlerleme Takibi
    # -------------------------------------------------------------------------

    def start_conversion(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Dönüştürme veya tek belgeye birleştirme işlemini başlatır."""
        with self._lock:
            if self.status.get("is_running"):
                return {"success": False, "error": "Devam eden bir işlem var."}

            files = config.get("files", [])
            if not files:
                return {"success": False, "error": "Dönüştürülecek dosya seçilmedi."}

            target_format = config.get("target_format", "pdf").lower()
            output_dir = config.get("output_dir", "").strip()
            if not output_dir:
                if files and files[0].get("path"):
                    output_dir = os.path.dirname(files[0]["path"])
                else:
                    output_dir = self.get_default_output_folder()
            try:
                os.makedirs(output_dir, exist_ok=True)
            except Exception:
                output_dir = self.get_default_output_folder()
                os.makedirs(output_dir, exist_ok=True)

            merge_single = bool(config.get("merge_single", False))
            self._cancel_flag = False

            mode_name = "Tek Belge Olarak Birleştirme" if merge_single else "Ayrı Ayrı Dönüştürme"

            self.status = {
                "status": "converting",
                "is_running": True,
                "total_files": len(files),
                "completed_count": 0,
                "failed_count": 0,
                "current_index": 0,
                "current_file_name": "",
                "overall_percent": 0.0,
                "output_dir": output_dir,
                "final_output_folder": output_dir,
                "is_merged": merge_single,
                "merged_output_path": "",
                "files_status": [
                    {
                        "id": f["id"],
                        "name": f["name"],
                        "status": "pending",
                        "output_path": "",
                        "output_size_str": "",
                        "error": "",
                    }
                    for f in files
                ],
                "logs": [f"[{time.strftime('%H:%M:%S')}] İşlem başlatıldı: {mode_name} -> Hedef: {target_format.upper()}"],
                "error_message": "",
            }

            self._worker_thread = threading.Thread(
                target=self._conversion_worker,
                args=(files, config, output_dir, target_format, merge_single),
                daemon=True
            )
            self._worker_thread.start()

            return {"success": True}

    def cancel_conversion(self) -> Dict[str, Any]:
        """İşlemi durdurur."""
        with self._lock:
            if not self.status.get("is_running"):
                return {"success": False, "error": "Çalışan bir işlem yok."}
            self._cancel_flag = True
            self.status["logs"].append(f"[{time.strftime('%H:%M:%S')}] İptal isteği alındı...")
            return {"success": True}

    def get_status(self) -> Dict[str, Any]:
        """Canlı durumu döner."""
        with self._lock:
            return dict(self.status)

    def _add_log(self, msg: str) -> None:
        with self._lock:
            self.status["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
            if len(self.status["logs"]) > 200:
                self.status["logs"] = self.status["logs"][-200:]

    # -------------------------------------------------------------------------
    # Arka Plan İşçi Metodu (Worker Thread)
    # -------------------------------------------------------------------------

    def _conversion_worker(
        self,
        files: List[Dict[str, Any]],
        config: Dict[str, Any],
        output_dir: str,
        target_format: str,
        merge_single: bool
    ) -> None:
        if merge_single:
            self._execute_merge_to_single_document(files, config, output_dir, target_format)
        else:
            self._execute_individual_conversion(files, config, output_dir, target_format)

    # -------------------------------------------------------------------------
    # 1. Klasördeki / Listedeki Tüm Dosya ve Resimleri Tek Belge Yapma
    # -------------------------------------------------------------------------

    def _execute_merge_to_single_document(
        self,
        files: List[Dict[str, Any]],
        config: Dict[str, Any],
        output_dir: str,
        target_format: str
    ) -> None:
        merged_doc_name = config.get("merged_doc_name", "").strip() or "birlestirilmis_belge"
        if not merged_doc_name.lower().endswith(f".{target_format}"):
            merged_doc_name += f".{target_format}"

        dest_path = os.path.join(output_dir, merged_doc_name)
        add_page_break = bool(config.get("add_page_break", True))
        add_titles = bool(config.get("add_section_titles", True))

        total_files = len(files)
        html_sections: List[str] = []

        # Eğer sadece resimler varsa ve hedef PDF ise Pillow ile ultra-hızlı kayıpsız birleştirme
        all_are_images = all(f.get("type") == "image" for f in files)
        if all_are_images and target_format == "pdf":
            self._add_log(f"Tüm dosyalar resim olarak algılandı. Doğrudan çok sayfalı PDF oluşturuluyor: {merged_doc_name}")
            pil_images = []
            for idx, f in enumerate(files):
                if self._cancel_flag:
                    break
                with self._lock:
                    self.status["current_index"] = idx + 1
                    self.status["current_file_name"] = f["name"]
                    self.status["overall_percent"] = round((idx / total_files) * 80, 1)
                try:
                    with Image.open(f["path"]) as img:
                        rgb = img.convert("RGB")
                        pil_images.append(rgb)
                    with self._lock:
                        self.status["files_status"][idx]["status"] = "completed"
                except Exception as e:
                    self._add_log(f"Resim okunamadı: {f['name']} -> {e}")

            if pil_images and not self._cancel_flag:
                try:
                    first_img = pil_images[0]
                    other_imgs = pil_images[1:] if len(pil_images) > 1 else []
                    first_img.save(dest_path, "PDF", resolution=100.0, save_all=True, append_images=other_imgs)
                    out_size = os.path.getsize(dest_path)
                    with self._lock:
                        self.status["completed_count"] = len(pil_images)
                        self.status["overall_percent"] = 100.0
                        self.status["is_running"] = False
                        self.status["status"] = "completed"
                        self.status["merged_output_path"] = dest_path
                    self._add_log(f"Tek belge başarıyla oluşturuldu: {dest_path} ({format_bytes(out_size)})")
                    return
                except Exception as e:
                    self._add_log(f"Pillow PDF hatası: {e}")

        # Karma (Belgeler + Resimler) Birleştirme Motoru
        # Her bir dosyayı HTML bölümüne çevir ve birleştir
        for idx, f in enumerate(files):
            if self._cancel_flag:
                self._add_log("İşlem kullanıcı tarafından durduruldu.")
                break

            src_path = f["path"]
            src_name = f["name"]
            is_image = f.get("type") == "image"

            with self._lock:
                self.status["current_index"] = idx + 1
                self.status["current_file_name"] = src_name
                self.status["overall_percent"] = round((idx / total_files) * 70, 1)
                self.status["files_status"][idx]["status"] = "converting"

            try:
                section_html = ""
                title_html = f"<h2 class='doc-section-title' style='color:#2b2d42; border-bottom:1px solid #ddd; padding-bottom:4px; margin-top:24px;'>{src_name}</h2>" if add_titles else ""

                if is_image:
                    # Görseli base64 olarak HTML içine göm
                    img_data = self._image_to_base64_html(src_path)
                    section_html = f"""
                    <div class="merged-item merged-image" style="text-align:center; margin:16px 0;">
                        {title_html}
                        <img src="{img_data}" style="max-width:100%; max-height:850px; height:auto; border-radius:4px; box-shadow:0 2px 6px rgba(0,0,0,0.15);" />
                    </div>
                    """
                else:
                    # Belgeyi HTML içeriğine çevir
                    content_html = self._document_to_html(src_path)
                    section_html = f"""
                    <div class="merged-item merged-document" style="margin:16px 0;">
                        {title_html}
                        <div class="doc-body">{content_html}</div>
                    </div>
                    """

                if add_page_break and idx < total_files - 1:
                    section_html += "<div style='page-break-after:always; break-after:page; height:0;'></div>\n"

                html_sections.append(section_html)

                with self._lock:
                    self.status["files_status"][idx]["status"] = "completed"
                    self.status["completed_count"] += 1

                self._add_log(f"Birleştirme listesine eklendi: {src_name}")

            except Exception as e:
                with self._lock:
                    self.status["files_status"][idx]["status"] = "error"
                    self.status["files_status"][idx]["error"] = str(e)
                    self.status["failed_count"] += 1
                self._add_log(f"HATA ({src_name}): {e}")

        if self._cancel_flag or not html_sections:
            with self._lock:
                self.status["is_running"] = False
                self.status["status"] = "cancelled" if self._cancel_flag else "error"
            return

        # Tüm bölümleri tek bir HTML belgesi çatısında birleştir
        full_html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <title>{merged_doc_name}</title>
    <style>
        @page {{ size: A4 portrait; margin: 18mm 16mm; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.6; color: #111; }}
        h1, h2, h3 {{ font-family: inherit; font-weight: 700; }}
        img {{ max-width: 100%; height: auto; }}
        p {{ margin: 0 0 12px 0; }}
        pre, code {{ font-family: Consolas, monospace; background: #f4f4f4; border-radius: 3px; padding: 2px 4px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 12px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f8f9fa; }}
    </style>
</head>
<body>
    {''.join(html_sections)}
</body>
</html>"""

        # HTML'den istenen hedef formata (PDF, DOCX, EPUB, TXT vb.) dönüştür
        try:
            with self._lock:
                self.status["overall_percent"] = 85.0
            self._add_log(f"Tüm bölümler derleniyor -> {merged_doc_name}")

            temp_html_path = os.path.join(self.temp_dir, f"temp_merged_{int(time.time()*1000)}.html")
            with open(temp_html_path, "w", encoding="utf-8") as f:
                f.write(full_html)

            self._compile_html_to_target(temp_html_path, full_html, dest_path, target_format)

            out_size = os.path.getsize(dest_path)
            with self._lock:
                self.status["overall_percent"] = 100.0
                self.status["is_running"] = False
                self.status["status"] = "completed"
                self.status["merged_output_path"] = dest_path
                for s in self.status["files_status"]:
                    if s["status"] == "completed":
                        s["output_path"] = dest_path
                        s["output_size_str"] = format_bytes(out_size)

            self._add_log(f"TEK BELGE BAŞARIYLA OLUŞTURULDU: {merged_doc_name} ({format_bytes(out_size)})")

        except Exception as e:
            with self._lock:
                self.status["is_running"] = False
                self.status["status"] = "error"
                self.status["error_message"] = str(e)
            self._add_log(f"Derleme Hatası: {e}")

    # -------------------------------------------------------------------------
    # 2. Ayrı Ayrı Dosya Dönüştürme
    # -------------------------------------------------------------------------

    def _execute_individual_conversion(
        self,
        files: List[Dict[str, Any]],
        config: Dict[str, Any],
        output_dir: str,
        target_format: str
    ) -> None:
        total_files = len(files)
        completed_count = 0
        failed_count = 0

        prefix = config.get("filename_prefix", "").strip()
        suffix = config.get("filename_suffix", "").strip()

        for idx, f in enumerate(files):
            if self._cancel_flag:
                self._add_log("İşlem kullanıcı tarafından durduruldu.")
                break

            src_path = f["path"]
            src_name = f["name"]
            base_name = os.path.splitext(src_name)[0]
            is_image = f.get("type") == "image"

            out_filename = f"{prefix}{base_name}{suffix}.{target_format}"
            dest_path = os.path.join(output_dir, out_filename)

            # İsim çakışması ve kaynak dosya üzerine yazmayı önleme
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
                if is_image:
                    self._convert_single_image_to_document(src_path, dest_path, target_format)
                else:
                    self._convert_single_document_to_target(src_path, dest_path, target_format)

                out_size = os.path.getsize(dest_path)
                completed_count += 1

                with self._lock:
                    self.status["completed_count"] = completed_count
                    self.status["files_status"][idx]["status"] = "completed"
                    self.status["files_status"][idx]["output_path"] = dest_path
                    self.status["files_status"][idx]["output_size_str"] = format_bytes(out_size)

                self._add_log(f"Tamamlandı: {src_name} -> {out_filename} ({format_bytes(out_size)})")

            except Exception as e:
                failed_count += 1
                with self._lock:
                    self.status["failed_count"] = failed_count
                    self.status["files_status"][idx]["status"] = "error"
                    self.status["files_status"][idx]["error"] = str(e)
                self._add_log(f"HATA ({src_name}): {e}")

        with self._lock:
            self.status["overall_percent"] = 100.0
            self.status["is_running"] = False
            if self._cancel_flag:
                self.status["status"] = "cancelled"
            elif failed_count > 0 and completed_count == 0:
                self.status["status"] = "error"
                self.status["error_message"] = "Tüm dosyaların dönüşümü başarısız oldu."
            else:
                self.status["status"] = "completed"

    # -------------------------------------------------------------------------
    # Format Dönüştürme ve Derleme Yardımcıları
    # -------------------------------------------------------------------------

    def _convert_single_image_to_document(self, img_path: str, dest_path: str, target_format: str) -> None:
        """Tek bir resmi hedef belgeye (PDF, DOCX, HTML vb.) çevirir."""
        if target_format == "pdf":
            # Pillow ile doğrudan PDF yap
            with Image.open(img_path) as img:
                rgb = img.convert("RGB")
                rgb.save(dest_path, "PDF", resolution=100.0)
        else:
            # HTML ara katmanı ile DOCX / EPUB vb. yap
            img_b64 = self._image_to_base64_html(img_path)
            html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="text-align:center;"><img src="{img_b64}" style="max-width:100%;" /></body></html>"""
            tmp_html = os.path.join(self.temp_dir, f"tmp_img_{int(time.time()*1000)}.html")
            with open(tmp_html, "w", encoding="utf-8") as f:
                f.write(html)
            self._compile_html_to_target(tmp_html, html, dest_path, target_format)

    def _convert_single_document_to_target(self, src_path: str, dest_path: str, target_format: str) -> None:
        """Tek bir belgeyi hedef belge formatına çevirir."""
        src_ext = os.path.splitext(src_path)[1].lower()

        # Kaynak dosya zaten istenen hedef formatta ise doğrudan güvenle kopyala
        if src_ext == f".{target_format}":
            if os.path.abspath(src_path) != os.path.abspath(dest_path):
                shutil.copy2(src_path, dest_path)
                return

        # 1. Hedef PDF ise ve Pandoc doğrudan PDF motoruna sahip değilse:
        # Belge -> HTML -> PyQt6 QPdfWriter ile kusursuz A4 PDF üretimi
        if target_format == "pdf":
            if src_ext in (".html", ".htm"):
                with open(src_path, "r", encoding="utf-8", errors="ignore") as f:
                    html_content = f.read()
            else:
                # Pandoc ile HTML'e çevir
                tmp_html = os.path.join(self.temp_dir, f"doc_{int(time.time()*1000)}.html")
                self._run_pandoc(src_path, tmp_html)
                with open(tmp_html, "r", encoding="utf-8", errors="ignore") as f:
                    html_content = f.read()

            self._html_to_pdf_pyqt(html_content, dest_path)
            return

        # 2. Diğer tüm formatlar için (DOCX, EPUB, TXT, HTML, MD, ODT, RTF) Pandoc motoru
        self._run_pandoc(src_path, dest_path)

    def _compile_html_to_target(self, html_path: str, html_content: str, dest_path: str, target_format: str) -> None:
        """HTML ara belgesini nihai hedef formata dönüştürür."""
        if target_format == "pdf":
            self._html_to_pdf_pyqt(html_content, dest_path)
        elif target_format == "html":
            with open(dest_path, "w", encoding="utf-8") as f:
                f.write(html_content)
        elif target_format == "txt":
            # Düz metne çevir
            self._run_pandoc(html_path, dest_path, extra_args=["-t", "plain"])
        elif target_format == "md":
            self._run_pandoc(html_path, dest_path, extra_args=["-t", "gfm"])
        elif target_format == "docx":
            self._run_pandoc(html_path, dest_path)
        elif target_format in ("epub", "odt", "rtf"):
            self._run_pandoc(html_path, dest_path)
        else:
            self._run_pandoc(html_path, dest_path)

    def _run_pandoc(self, input_file: str, output_file: str, extra_args: Optional[List[str]] = None) -> None:
        """Pandoc komutunu güvenli olarak çalıştırır."""
        if not os.path.isfile(self.pandoc_exe):
            raise FileNotFoundError(f"Pandoc çalıştırılabilir dosyası bulunamadı: {self.pandoc_exe}")

        cmd = [self.pandoc_exe, input_file, "-o", output_file]
        if extra_args:
            cmd.extend(extra_args)

        # Windows subprocess konsol penceresini gizle
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        proc = subprocess.run(cmd, capture_output=True, text=True, startupinfo=startupinfo)
        if proc.returncode != 0:
            err = proc.stderr.strip() or f"Pandoc hata kodu: {proc.returncode}"
            raise RuntimeError(f"Pandoc dönüşüm hatası: {err}")

    def _document_to_html(self, doc_path: str) -> str:
        """Belge dosyasını HTML metin parçasına dönüştürür."""
        ext = os.path.splitext(doc_path)[1].lower()

        if ext in (".html", ".htm"):
            with open(doc_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                # body içeriğini al
                if "<body" in content.lower():
                    start = content.lower().find("<body")
                    start = content.find(">", start) + 1
                    end = content.lower().find("</body>")
                    return content[start:end] if end != -1 else content[start:]
                return content

        elif ext == ".txt":
            with open(doc_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            # Paragraflara ayır ve HTML yap
            paras = [f"<p>{p.strip()}</p>" for p in text.split("\n\n") if p.strip()]
            return "\n".join(paras) if paras else f"<pre>{text}</pre>"

        elif ext in (".md", ".markdown"):
            tmp_out = os.path.join(self.temp_dir, f"md_{int(time.time()*1000)}.html")
            self._run_pandoc(doc_path, tmp_out)
            with open(tmp_out, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()

        else:
            # DOCX, ODT, RTF, EPUB vb.
            tmp_out = os.path.join(self.temp_dir, f"part_{int(time.time()*1000)}.html")
            self._run_pandoc(doc_path, tmp_out)
            with open(tmp_out, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()

    def _image_to_base64_html(self, img_path: str) -> str:
        """Görseli HTML'e gömülebilir data URL haline getirir."""
        ext = os.path.splitext(img_path)[1].lower().lstrip(".")
        mime = "jpeg" if ext in ("jpg", "jpeg") else ext

        with open(img_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:image/{mime};base64,{b64}"

    def _html_to_pdf_pyqt(self, html_content: str, dest_pdf_path: str) -> None:
        """PyQt6 kullanarak HTML'den profesyonel A4 PDF üretir."""
        if not PYQT_AVAILABLE:
            raise RuntimeError("PyQt6 kütüphanesi bulunamadı, PDF üretilemiyor.")

        app = QApplication.instance() or QApplication([])

        doc = QTextDocument()
        doc.setHtml(html_content)

        writer = QPdfWriter(dest_pdf_path)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        layout = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(15, 15, 15, 15),
            QPageLayout.Unit.Millimeter
        )
        writer.setPageLayout(layout)
        doc.print(writer)
