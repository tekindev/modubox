"""
Ses & Video Dönüştürücü (Media Converter) Aracı.
Tekil dosya, çoklu dosya ve klasör bazlı dönüşüm desteği;
FFmpeg ile yüksek hızlı ve geniş format desteği sunar.
"""

import os
import sys
import re
import time
import shutil
import threading
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

try:
    import webview
except ImportError:
    webview = None


# Desteklenen Giriş Uzantıları
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".m4v", ".ts", ".mts", ".3gp", ".vob", ".mpg", ".mpeg"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".opus", ".wma", ".aiff", ".alac", ".pcm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def format_bytes(size: int) -> str:
    """Bayt miktarını okunabilir metne dönüştürür (örn: 12.4 MB)."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.2f} GB"


def format_seconds(secs: float) -> str:
    """Saniyeyi SS:DD:SS formatına dönüştürür."""
    if secs <= 0:
        return "00:00"
    m, s = divmod(int(secs), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


class Tool:
    """Ses ve Video Dönüştürücü Sınıfı."""

    def __init__(self):
        base_module_dir = os.path.dirname(os.path.abspath(__file__))
        possible_tools = [
            os.path.abspath(os.path.join(base_module_dir, "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "modules", "tools_tools")),
        ]
        self.tools_dir = next((p for p in possible_tools if os.path.isdir(p)), possible_tools[0])
        self.ffmpeg_exe = os.path.join(self.tools_dir, "ffmpeg.exe")
        
        # Eğer tools_tools altında yoksa sistem PATH'ine bak
        if not os.path.isfile(self.ffmpeg_exe):
            which_ff = shutil.which("ffmpeg")
            if which_ff:
                self.ffmpeg_exe = which_ff

        # İş parçacığı ve süreç yönetimi
        self._lock = threading.RLock()
        self._cancel_flag = False
        self._current_process: Optional[subprocess.Popen] = None
        self._worker_thread: Optional[threading.Thread] = None

        self.status: Dict[str, Any] = {
            "status": "idle",  # "idle", "converting", "completed", "cancelled", "error"
            "is_running": False,
            "total_files": 0,
            "completed_count": 0,
            "failed_count": 0,
            "current_index": 0,
            "current_file_name": "",
            "current_file_percent": 0.0,
            "overall_percent": 0.0,
            "current_speed": "",
            "current_eta": "",
            "current_time": "00:00",
            "total_time": "00:00",
            "output_dir": self.get_default_output_folder(),
            "final_output_folder": "",
            "is_folder_mode": False,
            "source_folder_name": "",
            "files_status": [],
            "logs": [],
            "error_message": "",
        }

    # -------------------------------------------------------------------------
    # Temel Yardımcı Metodlar
    # -------------------------------------------------------------------------

    def get_default_output_folder(self) -> str:
        """Kullanıcının varsayılan İndirilenler / Belgeler klasör yolunu döner."""
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(downloads):
            return downloads
        videos = os.path.join(os.path.expanduser("~"), "Videos")
        if os.path.isdir(videos):
            return videos
        return os.path.expanduser("~")

    def get_initial_data(self) -> Dict[str, Any]:
        """Arayüz ilk açıldığında format seçenekleri ve ayarları döner."""
        return {
            "ffmpeg_available": os.path.isfile(self.ffmpeg_exe),
            "ffmpeg_path": self.ffmpeg_exe,
            "default_output_dir": self.get_default_output_folder(),
            "audio_formats": [
                {"id": "mp3", "label": "MP3"},
                {"id": "wav", "label": "WAV"},
                {"id": "flac", "label": "FLAC"},
                {"id": "m4a", "label": "M4A"},
                {"id": "aac", "label": "AAC"},
                {"id": "ogg", "label": "OGG"},
                {"id": "opus", "label": "OPUS"}
            ],
            "video_formats": [
                {"id": "mp4", "label": "MP4"},
                {"id": "mkv", "label": "MKV"},
                {"id": "webm", "label": "WEBM"},
                {"id": "mov", "label": "MOV"},
                {"id": "avi", "label": "AVI"},
                {"id": "gif", "label": "GIF"}
            ],
            "audio_bitrates": [
                {"id": "320k", "label": "320 kbps (En Yüksek / Stüdyo)"},
                {"id": "256k", "label": "256 kbps (Yüksek Kalite)"},
                {"id": "192k", "label": "192 kbps (Standart / Önerilen)"},
                {"id": "128k", "label": "128 kbps (Kompakt Boyut)"},
                {"id": "96k", "label": "96 kbps (Düşük Boyut)"}
            ],
            "video_resolutions": [
                {"id": "original", "label": "Orijinal Çözünürlük"},
                {"id": "1080p", "label": "Full HD 1080p (1920x1080)"},
                {"id": "720p", "label": "HD 720p (1280x720)"},
                {"id": "480p", "label": "SD 480p (854x480)"}
            ]
        }

    def _file_to_info(self, file_path: str, rel_path: str = "") -> Optional[Dict[str, Any]]:
        """Dosya yolundan meta bilgi sözlüğü üretir."""
        if not os.path.isfile(file_path):
            return None
        
        ext = os.path.splitext(file_path)[1].lower()
        is_video = ext in VIDEO_EXTENSIONS
        is_audio = ext in AUDIO_EXTENSIONS
        
        if not (is_video or is_audio):
            return None

        size = os.path.getsize(file_path)
        name = os.path.basename(file_path)
        
        return {
            "id": f"file_{abs(hash(file_path))}_{int(time.time()*1000)}",
            "path": file_path,
            "name": name,
            "rel_path": rel_path if rel_path else name,
            "ext": ext.lstrip("."),
            "type": "video" if is_video else "audio",
            "size_bytes": size,
            "size_str": format_bytes(size),
            "status": "pending",  # "pending", "converting", "completed", "error"
            "progress": 0.0,
            "error": "",
            "output_path": ""
        }

    # -------------------------------------------------------------------------
    # Yerel Dosya / Klasör Seçim Metodları
    # -------------------------------------------------------------------------

    def select_single_file(self) -> Dict[str, Any]:
        """Tek bir ses veya video dosyası seçmek için sistem diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=False,
                    file_types=("Medya Dosyaları (*.mp4;*.mkv;*.avi;*.mov;*.webm;*.mp3;*.wav;*.flac;*.m4a;*.ogg)", "Tüm Dosyalar (*.*)")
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
        """Birden fazla ses veya video dosyası seçmek için sistem diyalogu açar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=True,
                    file_types=("Medya Dosyaları (*.mp4;*.mkv;*.avi;*.mov;*.webm;*.mp3;*.wav;*.flac;*.m4a;*.ogg)", "Tüm Dosyalar (*.*)")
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
        """
        Klasör seçici penceresi açar.
        Seçilen klasörü ve alt klasörlerini tarayarak tüm ses/video dosyalarını listeler.
        """
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    folder_path = chosen[0]
                    return self.scan_folder_path(folder_path)
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_folder_path(self, folder_path: str) -> Dict[str, Any]:
        """Verilen bir klasör yolundaki tüm medya dosyalarını rekürsif tarar."""
        if not os.path.isdir(folder_path):
            return {"success": False, "error": f"Geçersiz klasör yolu: {folder_path}"}

        folder_name = os.path.basename(os.path.normpath(folder_path)) or "MedyaKlasoru"
        files = []

        for root, _, filenames in os.walk(folder_path):
            for fname in filenames:
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, folder_path)
                info = self._file_to_info(full_path, rel_path)
                if info:
                    files.append(info)

        return {
            "success": True,
            "folder_path": folder_path,
            "folder_name": folder_name,
            "files": files,
            "count": len(files)
        }

    def select_custom_image(self) -> Dict[str, Any]:
        """Ses -> Video dönüşümü için arka plan görseli seçme diyalogu."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=False,
                    file_types=("Görsel Dosyaları (*.jpg;*.jpeg;*.png;*.webp;*.bmp)", "Tüm Dosyalar (*.*)")
                )
                if chosen and len(chosen) > 0:
                    img_path = chosen[0]
                    ext = os.path.splitext(img_path)[1].lower()
                    if ext in IMAGE_EXTENSIONS:
                        return {"success": True, "image_path": img_path, "name": os.path.basename(img_path)}
                    return {"success": False, "error": "Geçerli bir görsel dosyası seçilmedi."}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_output_folder(self) -> Dict[str, Any]:
        """Dönüştürülen dosyaların kaydedileceği klasörü seçer."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    return {"success": True, "folder": chosen[0]}
            return {"success": False, "cancelled": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_folder(self, target_path: str) -> Dict[str, Any]:
        """Hedef dosya veya klasörü işletim sistemi gezgininde açar."""
        try:
            target = target_path or self.get_default_output_folder()
            if os.path.isfile(target):
                if sys.platform == "win32":
                    subprocess.Popen(f'explorer /select,"{os.path.normpath(target)}"')
                else:
                    subprocess.Popen(["xdg-open", os.path.dirname(target)])
            elif os.path.isdir(target):
                if sys.platform == "win32":
                    os.startfile(target)
                else:
                    subprocess.Popen(["xdg-open", target])
            else:
                return {"success": False, "error": "Hedef yol mevcut değil."}
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def add_dropped_paths(self, paths: List[str]) -> Dict[str, Any]:
        """Sürükle bırak ile gelen yol listesini ayrıştırır."""
        files = []
        is_folder = False
        folder_name = ""

        for p in paths:
            if os.path.isdir(p):
                scan_res = self.scan_folder_path(p)
                if scan_res.get("success"):
                    is_folder = True
                    folder_name = scan_res.get("folder_name", "")
                    files.extend(scan_res.get("files", []))
            elif os.path.isfile(p):
                info = self._file_to_info(p)
                if info:
                    files.append(info)

        return {
            "success": True,
            "files": files,
            "is_folder": is_folder,
            "folder_name": folder_name,
            "count": len(files)
        }

    def paste_clipboard(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanan medya dosyalarını veya klasörleri içe aktarır."""
        try:
            import clipboard_helper
            clip = clipboard_helper.get_clipboard_data()
            files = clip.get("files", [])

            if files:
                return self.add_dropped_paths(files)

            # Eğer panoda görsel varsa ve kullanıcı ses -> video dönüşümü için kapak resmi istiyorsa
            if clip.get("has_image") and clip.get("image_path"):
                img_path = clip["image_path"]
                ext = os.path.splitext(img_path)[1].lower()
                if ext in IMAGE_EXTENSIONS:
                    return {
                        "success": True,
                        "is_cover_image": True,
                        "image_path": img_path,
                        "name": os.path.basename(img_path),
                    }

            return {"success": False, "error": "Panoda geçerli bir medya dosyası veya klasör bulunamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # -------------------------------------------------------------------------
    # FFmpeg Süre Tespit ve Komut Üretim Metodları
    # -------------------------------------------------------------------------

    def _get_media_duration(self, file_path: str) -> float:
        """FFmpeg stderr çıktısından dosya süresini (saniye) okur."""
        try:
            cmd = [self.ffmpeg_exe, "-nostdin", "-hide_banner", "-i", file_path]
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="ignore"
            )
            _, err = proc.communicate(timeout=6)
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", err)
            if m:
                h, mn, s = float(m.group(1)), float(m.group(2)), float(m.group(3))
                return h * 3600 + mn * 60 + s
        except Exception:
            pass
        return 0.0

    def _build_ffmpeg_command(
        self,
        input_path: str,
        output_path: str,
        source_type: str,
        target_format: str,
        audio_bitrate: str = "192k",
        video_res: str = "original",
        custom_image: str = "",
    ) -> List[str]:
        """Girdi/çıktı türlerine göre optimize edilmiş FFmpeg komut dizisi oluşturur."""
        target_format = target_format.lower()
        cmd = [self.ffmpeg_exe, "-nostdin", "-y", "-hide_banner", "-nostats", "-progress", "pipe:1"]

        # Çözünürlük filtresi
        scale_filter = ""
        if video_res == "1080p":
            scale_filter = "scale=-2:1080"
        elif video_res == "720p":
            scale_filter = "scale=-2:720"
        elif video_res == "480p":
            scale_filter = "scale=-2:480"

        # ---------------------------------------------------------------------
        # SENARYO 1: Ses -> Video (Ses dosyasını video formatına dönüştürme)
        # ---------------------------------------------------------------------
        if source_type == "audio" and target_format in ("mp4", "mkv", "webm", "avi", "mov", "gif"):
            if custom_image and os.path.isfile(custom_image):
                cmd.extend(["-loop", "1", "-i", custom_image, "-i", input_path])
            else:
                # Varsayılan modern koyu arka plan (1280x720)
                cmd.extend(["-f", "lavfi", "-i", "color=c=0x1e1f22:s=1280x720:r=25", "-i", input_path])

            if target_format == "gif":
                # Ses -> GIF (arka plan resmini GIF olarak kaydet)
                cmd.extend(["-vf", "fps=10,scale=480:-1", "-shortest", output_path])
                return cmd

            # Video kodekleri
            if target_format in ("mp4", "mov"):
                cmd.extend(["-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p"])
                cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
            elif target_format == "webm":
                cmd.extend(["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p"])
                cmd.extend(["-c:a", "libopus", "-b:a", audio_bitrate])
            elif target_format == "mkv":
                cmd.extend(["-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p"])
                cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
            elif target_format == "avi":
                cmd.extend(["-c:v", "mpeg4", "-q:v", "4"])
                cmd.extend(["-c:a", "mp3", "-b:a", audio_bitrate])

            cmd.extend(["-shortest", output_path])
            return cmd

        # Standart giriş
        cmd.extend(["-i", input_path])

        # ---------------------------------------------------------------------
        # SENARYO 2: Video -> Ses VEYA Ses -> Ses (Hedef Ses Dosyası)
        # ---------------------------------------------------------------------
        if target_format in ("mp3", "wav", "flac", "aac", "ogg", "m4a", "opus"):
            cmd.append("-vn")  # Video akışını yoksay
            if target_format == "mp3":
                cmd.extend(["-c:a", "libmp3lame", "-b:a", audio_bitrate])
            elif target_format == "wav":
                cmd.extend(["-c:a", "pcm_s16le"])
            elif target_format == "flac":
                cmd.extend(["-c:a", "flac"])
            elif target_format in ("aac", "m4a"):
                cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
            elif target_format == "ogg":
                cmd.extend(["-c:a", "libvorbis", "-b:a", audio_bitrate])
            elif target_format == "opus":
                cmd.extend(["-c:a", "libopus", "-b:a", audio_bitrate])

            cmd.append(output_path)
            return cmd

        # ---------------------------------------------------------------------
        # SENARYO 3: Video -> Video VEYA Video -> GIF
        # ---------------------------------------------------------------------
        if target_format == "gif":
            filters = ["fps=15"]
            if scale_filter:
                filters.append(scale_filter)
            else:
                filters.append("scale=480:-1:flags=lanczos")
            filter_str = ",".join(filters) + ",split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
            cmd.extend(["-vf", filter_str, output_path])
            return cmd

        # Video kodek yapılandırmaları
        if scale_filter:
            cmd.extend(["-vf", scale_filter])

        if target_format in ("mp4", "mov"):
            cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p"])
            cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
        elif target_format == "mkv":
            cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "22"])
            cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
        elif target_format == "webm":
            cmd.extend(["-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0"])
            cmd.extend(["-c:a", "libopus", "-b:a", audio_bitrate])
        elif target_format == "avi":
            cmd.extend(["-c:v", "mpeg4", "-q:v", "4"])
            cmd.extend(["-c:a", "mp3", "-b:a", audio_bitrate])
        else:
            # Genel varsayılan
            cmd.extend(["-c:v", "copy", "-c:a", "copy"])

        cmd.append(output_path)
        return cmd

    # -------------------------------------------------------------------------
    # Dönüştürme Yürütme ve Arka Plan Görev Döngüsü
    # -------------------------------------------------------------------------

    def start_conversion(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Dönüştürme işlemini arka planda başlatır."""
        with self._lock:
            if self.status["is_running"]:
                return {"success": False, "error": "Zaten devam eden bir dönüştürme işlemi var."}

            if not os.path.isfile(self.ffmpeg_exe):
                return {"success": False, "error": f"FFmpeg bulunamadı: {self.ffmpeg_exe}"}

            files = params.get("files", [])
            if not files:
                return {"success": False, "error": "Dönüştürülecek dosya bulunamadı."}

            target_format = params.get("target_format", "mp3").lower()
            audio_bitrate = params.get("audio_bitrate", "192k")
            video_res = params.get("video_resolution", "original")
            custom_image = params.get("custom_image_path", "")
            output_dir = params.get("output_dir", self.get_default_output_folder())
            is_folder_mode = bool(params.get("is_folder_mode", False))
            source_folder_name = params.get("source_folder_name", "")
            preserve_subfolders = bool(params.get("preserve_subfolders", True))

            # Klasör yüklendiğinde indirme işlemi klasör halinde olsun:
            # Hedef dizin altında [KlasorAdi]_Donusturulenler klasörü açılır
            final_output_folder = output_dir
            if is_folder_mode:
                safe_folder_name = source_folder_name or "Medya_Koleksiyonu"
                final_output_folder = os.path.join(output_dir, f"{safe_folder_name}_Donusturulenler")
                os.makedirs(final_output_folder, exist_ok=True)
            else:
                os.makedirs(output_dir, exist_ok=True)

            self._cancel_flag = False
            self.status.update({
                "status": "converting",
                "is_running": True,
                "total_files": len(files),
                "completed_count": 0,
                "failed_count": 0,
                "current_index": 0,
                "current_file_name": "",
                "current_file_percent": 0.0,
                "overall_percent": 0.0,
                "current_speed": "",
                "current_eta": "",
                "current_time": "00:00",
                "total_time": "00:00",
                "output_dir": output_dir,
                "final_output_folder": final_output_folder,
                "is_folder_mode": is_folder_mode,
                "source_folder_name": source_folder_name,
                "files_status": [
                    {
                        "id": f["id"],
                        "name": f["name"],
                        "status": "pending",
                        "progress": 0.0,
                        "error": "",
                        "output_path": ""
                    }
                    for f in files
                ],
                "logs": [f"Dönüştürme başlatıldı. Hedef format: {target_format.upper()}, Toplam dosya: {len(files)}"],
                "error_message": "",
            })

            # İşçi iş parçacığını başlat
            self._worker_thread = threading.Thread(
                target=self._conversion_worker,
                args=(files, target_format, audio_bitrate, video_res, custom_image, final_output_folder, is_folder_mode, preserve_subfolders),
                daemon=True
            )
            self._worker_thread.start()

            return {"success": True, "final_output_folder": final_output_folder}

    def _log(self, text: str):
        """Günlük kaydına güvenli şekilde ekleme yapar."""
        with self._lock:
            self.status["logs"].append(text)
            if len(self.status["logs"]) > 300:
                self.status["logs"] = self.status["logs"][-300:]

    def _conversion_worker(
        self,
        files: List[Dict[str, Any]],
        target_format: str,
        audio_bitrate: str,
        video_res: str,
        custom_image: str,
        final_output_folder: str,
        is_folder_mode: bool,
        preserve_subfolders: bool
    ):
        """Arka planda tek tek dosyaları dönüştüren işçi motoru."""
        total_files = len(files)

        try:
            for idx, file_item in enumerate(files):
                if self._cancel_flag:
                    break

                file_path = file_item["path"]
                file_name = file_item["name"]
                rel_path = file_item.get("rel_path", file_name)
                source_type = file_item.get("type", "video")

                with self._lock:
                    self.status["current_index"] = idx + 1
                    self.status["current_file_name"] = file_name
                    self.status["current_file_percent"] = 0.0
                    self.status["files_status"][idx]["status"] = "converting"

                self._log(f"[{idx+1}/{total_files}] Donusturuluyor: {file_name}")

                # Hedef dosya yolunu belirle
                stem = Path(file_path).stem
                out_filename = f"{stem}.{target_format}"

                if is_folder_mode and preserve_subfolders:
                    rel_dir = os.path.dirname(rel_path)
                    target_subfolder = os.path.join(final_output_folder, rel_dir)
                    os.makedirs(target_subfolder, exist_ok=True)
                    dest_file_path = os.path.join(target_subfolder, out_filename)
                else:
                    dest_file_path = os.path.join(final_output_folder, out_filename)

                # İsim çakışması önleme (kaynak dosya ile hedef dosya aynı isim ve uzantıdaysa)
                if os.path.abspath(file_path).lower() == os.path.abspath(dest_file_path).lower():
                    dest_file_path = os.path.join(os.path.dirname(dest_file_path), f"{stem}_donusturuldu.{target_format}")

                # Süre tespiti
                duration = self._get_media_duration(file_path)
                total_duration_us = int(duration * 1_000_000) if duration > 0 else 0

                with self._lock:
                    self.status["total_time"] = format_seconds(duration)
                    self.status["current_time"] = "00:00"

                cmd = self._build_ffmpeg_command(
                    input_path=file_path,
                    output_path=dest_file_path,
                    source_type=source_type,
                    target_format=target_format,
                    audio_bitrate=audio_bitrate,
                    video_res=video_res,
                    custom_image=custom_image
                )

                success = False
                error_text = ""

                import tempfile
                err_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="ignore")

                try:
                    # Windows'ta pencere açılmasını önle
                    startupinfo = None
                    if sys.platform == "win32":
                        startupinfo = subprocess.STARTUPINFO()
                        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

                    self._current_process = subprocess.Popen(
                        cmd,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=err_file,
                        text=True,
                        encoding="utf-8",
                        errors="ignore",
                        startupinfo=startupinfo
                    )

                    # stdout üzerinden progress pipe:1 satırlarını oku
                    if self._current_process.stdout:
                        while True:
                            if self._cancel_flag:
                                break
                            line = self._current_process.stdout.readline()
                            if not line:
                                break

                            line = line.strip()
                            if not line:
                                continue

                            if line.startswith("progress=end"):
                                break

                            if line.startswith("out_time_us="):
                                try:
                                    out_us = int(line.split("=")[1].strip())
                                    if total_duration_us > 0:
                                        pct = min(100.0, max(0.0, (out_us / total_duration_us) * 100.0))
                                        with self._lock:
                                            self.status["current_file_percent"] = round(pct, 1)
                                            self.status["files_status"][idx]["progress"] = round(pct, 1)
                                            # Genel yüzde hesabı
                                            overall = ((idx + (pct / 100.0)) / total_files) * 100.0
                                            self.status["overall_percent"] = round(overall, 1)
                                except Exception:
                                    pass

                            elif line.startswith("out_time="):
                                time_val = line.split("=")[1].strip().split(".")[0]
                                with self._lock:
                                    self.status["current_time"] = time_val

                            elif line.startswith("speed="):
                                spd = line.split("=")[1].strip()
                                with self._lock:
                                    self.status["current_speed"] = spd

                    try:
                        if self._current_process.stdout:
                            self._current_process.stdout.close()
                    except Exception:
                        pass

                    self._current_process.wait(timeout=10)
                    returncode = self._current_process.returncode

                    if self._cancel_flag:
                        # İptal edildi, temizle
                        if os.path.exists(dest_file_path):
                            try:
                                os.remove(dest_file_path)
                            except Exception:
                                pass
                        break

                    if returncode == 0 and os.path.isfile(dest_file_path):
                        success = True
                    else:
                        err_file.seek(0)
                        err = err_file.read()
                        error_text = err[-400:] if err else "Bilinmeyen FFmpeg hatasi."

                except Exception as e:
                    error_text = str(e)

                finally:
                    self._current_process = None
                    try:
                        err_file.close()
                    except Exception:
                        pass

                with self._lock:
                    if success:
                        self.status["completed_count"] += 1
                        self.status["files_status"][idx]["status"] = "completed"
                        self.status["files_status"][idx]["progress"] = 100.0
                        self.status["files_status"][idx]["output_path"] = dest_file_path
                        self._log(f"[TAMAMLANDI] {out_filename}")
                    else:
                        self.status["failed_count"] += 1
                        self.status["files_status"][idx]["status"] = "error"
                        self.status["files_status"][idx]["error"] = error_text
                        self._log(f"[HATA] ({file_name}): {error_text[:100]}")

                    overall = ((idx + 1) / total_files) * 100.0
                    self.status["overall_percent"] = round(overall, 1)

            with self._lock:
                if self._cancel_flag:
                    self.status["status"] = "cancelled"
                    self._log("Islem kullanici tarafindan durduruldu.")
                elif self.status["failed_count"] == 0:
                    self.status["status"] = "completed"
                    self.status["overall_percent"] = 100.0
                    self._log("[BASARILI] Tum donusturmeler basariyla tamamlandi!")
                elif self.status["completed_count"] > 0:
                    self.status["status"] = "completed"
                    self._log("[UYARI] Donusturme tamamlandi ancak bazi dosyalarda hata olustu.")
                else:
                    self.status["status"] = "error"
                    self.status["error_message"] = "Hicbir dosya donusturulemedi."
        finally:
            with self._lock:
                self.status["is_running"] = False

    def get_conversion_status(self) -> Dict[str, Any]:
        """Arayüz tarafından belirli aralıklarla (polling) çağrılan durum metodu."""
        with self._lock:
            return dict(self.status)

    def cancel_conversion(self) -> Dict[str, Any]:
        """Çalışan dönüştürme işlemini ve FFmpeg sürecini derhal durdurur."""
        with self._lock:
            self._cancel_flag = True
            if self._current_process:
                try:
                    self._current_process.terminate()
                except Exception:
                    pass
            self.status["status"] = "cancelled"
            self.status["is_running"] = False

        return {"success": True}
