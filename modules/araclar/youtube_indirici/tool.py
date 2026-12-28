"""
YouTube İndirici - Arka Plan Python Araç Sınıfı
yt-dlp ve ffmpeg kullanarak YouTube tekil video ve oynatma listelerini (playlist)
indirme, format/kalite dönüştürme ve önizleme işlemlerini yönetir.
"""

import os
import re
import sys
import json
import time
import shutil
import threading
import subprocess
import importlib.util
from typing import Dict, Any, List, Optional
import webview

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def format_duration(seconds: Optional[float]) -> str:
    """Saniye cinsinden süreyi SS:DD:SS veya DD:SS formatına dönüştürür."""
    if seconds is None:
        return "--:--"
    try:
        sec = int(seconds)
        hours = sec // 3600
        minutes = (sec % 3600) // 60
        rem_sec = sec % 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{rem_sec:02d}"
        return f"{minutes:02d}:{rem_sec:02d}"
    except Exception:
        return "--:--"


def sanitize_folder_name(name: str) -> str:
    """Windows ve dosya sistemlerinde geçersiz olan karakterleri temizler."""
    if not name:
        return "YouTube Oynatma Listesi"
    # Windows yasaklı karakterler: < > : " / \ | ? *
    cleaned = re.sub(r'[<>:"/\\|?*]', '_', name)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned[:120] or "YouTube Oynatma Listesi"


class Tool:
    """YouTube Video ve Oynatma Listesi İndirici Aracı."""

    def __init__(self):
        # tools_tools klasöründeki yürütülebilir dosyaları bul
        base_module_dir = os.path.dirname(os.path.abspath(__file__))
        possible_tools = [
            os.path.abspath(os.path.join(base_module_dir, "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "tools_tools")),
            os.path.abspath(os.path.join(base_module_dir, "..", "..", "modules", "tools_tools")),
        ]
        self.tools_dir = next((p for p in possible_tools if os.path.isdir(p)), possible_tools[0])

        ytdlp_cmd = self._get_ytdlp_cmd()
        self.ytdlp_exe = ytdlp_cmd[0] if ytdlp_cmd else os.path.join(self.tools_dir, "yt-dlp.exe")
        self.ffmpeg_exe = self._get_ffmpeg_exe() or os.path.join(self.tools_dir, "ffmpeg.exe")
        self.ffplay_exe = self._get_ffplay_exe() or os.path.join(self.tools_dir, "ffplay.exe")

        # İndirme durumu yönetimi
        self._lock = threading.Lock()
        self._cancel_flag = False
        self._current_process: Optional[subprocess.Popen] = None
        self._download_thread: Optional[threading.Thread] = None

        self.status = {
            "status": "idle",  # "idle", "downloading", "completed", "cancelled", "error"
            "total_videos": 0,
            "completed_videos": 0,
            "failed_videos": 0,
            "current_index": 0,
            "current_title": "",
            "percent": 0.0,
            "speed": "",
            "eta": "",
            "overall_percent": 0.0,
            "output_dir": self.get_default_download_folder(),
            "logs": [],
            "error_message": "",
            "finished_files": []
        }

    def _get_ytdlp_cmd(self) -> Optional[List[str]]:
        """yt-dlp çalıştırma komutunu tools_dir, sistem PATH ve Python modülü sırasıyla çözer."""
        for name in ("yt-dlp.exe", "yt-dlp_x86.exe"):
            candidate = os.path.join(self.tools_dir, name)
            if os.path.isfile(candidate):
                return [candidate]
        for name in ("yt-dlp", "yt-dlp_x86"):
            found = shutil.which(name)
            if found:
                return [found]
        if not getattr(sys, "frozen", False):
            try:
                if importlib.util.find_spec("yt_dlp") is not None:
                    return [sys.executable, "-m", "yt_dlp"]
            except Exception:
                pass
        return None

    def _get_ffmpeg_exe(self) -> Optional[str]:
        """ffmpeg yürütülebilir dosyasını tools_dir veya sistem PATH içinde bulur."""
        candidate = os.path.join(self.tools_dir, "ffmpeg.exe")
        if os.path.isfile(candidate):
            return candidate
        return shutil.which("ffmpeg")

    def _get_ffplay_exe(self) -> Optional[str]:
        """ffplay yürütülebilir dosyasını tools_dir veya sistem PATH içinde bulur."""
        candidate = os.path.join(self.tools_dir, "ffplay.exe")
        if os.path.isfile(candidate):
            return candidate
        return shutil.which("ffplay")

    def get_default_download_folder(self) -> str:
        """Kullanıcının varsayılan İndirilenler (Downloads) klasör yolunu döner."""
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(downloads):
            return downloads
        return os.path.expanduser("~")

    def select_download_folder(self) -> Dict[str, Any]:
        """Kullanıcıya klasör seçici penceresi açar ve seçilen yolu döner."""
        try:
            if webview.windows:
                chosen = webview.windows[0].create_file_dialog(webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    folder = chosen[0]
                    return {"success": True, "folder": folder}
        except Exception as e:
            return {"success": False, "error": str(e)}
        return {"success": False, "cancelled": True}

    def open_folder(self, folder_path: str) -> Dict[str, Any]:
        """Belirtilen klasörü işletim sistemi dosya yöneticisinde açar."""
        try:
            target = folder_path if folder_path and os.path.isdir(folder_path) else self.get_default_download_folder()
            if sys.platform == "win32":
                os.startfile(target)
            else:
                subprocess.Popen(["xdg-open", target])
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def fetch_info(self, url: str) -> Dict[str, Any]:
        """
        Verilen YouTube video veya oynatma listesi URL'sinin üstverilerini çeker.
        --flat-playlist ve --force-ipv4 ile hızlı şekilde bilgi getirir.
        """
        url = (url or "").strip()
        if (url.startswith('"') and url.endswith('"')) or (url.startswith("'") and url.endswith("'")):
            url = url[1:-1].strip()

        if not url:
            return {"success": False, "error": "Lütfen geçerli bir YouTube bağlantısı girin."}

        # Eksik protokol varsa tamamla
        if url.startswith("youtube.com") or url.startswith("www.youtube.com") or url.startswith("youtu.be") or url.startswith("m.youtube.com"):
            url = "https://" + url

        ytdlp_cmd = self._get_ytdlp_cmd()
        if not ytdlp_cmd:
            return {
                "success": False,
                "error": "yt-dlp bulunamadı. Lütfen Modül Mağazasından bağımlılıkları kurun veya yt-dlp'yi sistem PATH'ine ekleyin."
            }

        # Farklı ağ yapılandırmalarına (IPv4/IPv6, alternatif istemci) karşı çok kademeli sorgu
        commands_to_try = [
            # 1. Standart IPv4 sorgusu
            ytdlp_cmd + [
                "--force-ipv4",
                "--no-update",
                "--no-warnings",
                "--no-check-certificates",
                "--socket-timeout", "25",
                "-J",
                "--flat-playlist",
                url
            ],
            # 2. Otomatik IP (IPv6 destekli) sorgusu
            ytdlp_cmd + [
                "--no-update",
                "--no-warnings",
                "--no-check-certificates",
                "--socket-timeout", "25",
                "-J",
                "--flat-playlist",
                url
            ],
            # 3. Alternatif istemci (web / tv_embedded) sorgusu
            ytdlp_cmd + [
                "--no-update",
                "--no-warnings",
                "--no-check-certificates",
                "--extractor-args", "youtube:player_client=web,tv_embedded",
                "--socket-timeout", "25",
                "-J",
                "--flat-playlist",
                url
            ]
        ]

        data = None
        last_stderr = ""

        for cmd in commands_to_try:
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=45,
                    creationflags=CREATE_NO_WINDOW
                )

                if proc.stdout and proc.stdout.strip():
                    try:
                        data = json.loads(proc.stdout)
                        break
                    except Exception:
                        pass

                if proc.stderr:
                    last_stderr = proc.stderr.strip()

            except Exception as e:
                last_stderr = str(e)

        if not data:
            err_lower = last_stderr.lower()
            if "timed out" in err_lower or "10060" in err_lower or "connection" in err_lower:
                err_msg = "YouTube sunucusuna bağlanırken zaman aşımı oluştu. Lütfen internet bağlantınızı kontrol edip tekrar deneyin."
            elif "is not a valid url" in err_lower or "incomplete youtube id" in err_lower:
                err_msg = "Geçersiz YouTube bağlantısı. Lütfen linki kontrol edin."
            elif "video unavailable" in err_lower or "private video" in err_lower:
                err_msg = "Bu video veya oynatma listesi gizli, silinmiş ya da mevcut değil."
            elif "bot" in err_lower or "sign in" in err_lower:
                err_msg = "YouTube bot doğrulaması talep etti. Lütfen birkaç saniye sonra tekrar deneyin."
            else:
                err_msg = last_stderr or "Bağlantıdan video bilgileri alınamadı. Lütfen linki kontrol edin."
            return {"success": False, "error": err_msg}

        try:
            is_playlist = False
            videos = []

            # Oynatma listesi kontrolü
            if "entries" in data and isinstance(data["entries"], list):
                is_playlist = True
                playlist_title = data.get("title") or "YouTube Oynatma Listesi"
                
                for idx, entry in enumerate(data["entries"], 1):
                    if not entry:
                        continue
                    v_id = entry.get("id") or f"video_{idx}"
                    v_title = entry.get("title") or f"Video #{idx}"
                    v_duration = entry.get("duration")
                    v_uploader = entry.get("uploader") or entry.get("channel") or ""
                    
                    # Thumbnail bul veya standart YouTube formatına fallback yap
                    v_thumb = ""
                    thumbs = entry.get("thumbnails")
                    if thumbs and isinstance(thumbs, list) and len(thumbs) > 0:
                        v_thumb = thumbs[-1].get("url", "")
                    if not v_thumb and v_id:
                        v_thumb = f"https://i.ytimg.com/vi/{v_id}/mqdefault.jpg"

                    v_url = entry.get("url") or entry.get("webpage_url") or f"https://www.youtube.com/watch?v={v_id}"
                    if not v_url.startswith("http"):
                        v_url = f"https://www.youtube.com/watch?v={v_id}"

                    videos.append({
                        "index": idx,
                        "id": v_id,
                        "title": v_title,
                        "duration": v_duration,
                        "duration_formatted": format_duration(v_duration),
                        "uploader": v_uploader,
                        "thumbnail": v_thumb,
                        "url": v_url
                    })

                return {
                    "success": True,
                    "is_playlist": True,
                    "title": playlist_title,
                    "count": len(videos),
                    "videos": videos
                }
            else:
                # Tekil video
                v_id = data.get("id") or ""
                v_title = data.get("title") or "YouTube Videosu"
                v_duration = data.get("duration")
                v_uploader = data.get("uploader") or data.get("channel") or ""
                
                v_thumb = data.get("thumbnail") or ""
                if not v_thumb and v_id:
                    v_thumb = f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg"

                v_url = data.get("webpage_url") or url

                videos.append({
                    "index": 1,
                    "id": v_id,
                    "title": v_title,
                    "duration": v_duration,
                    "duration_formatted": format_duration(v_duration),
                    "uploader": v_uploader,
                    "thumbnail": v_thumb,
                    "url": v_url
                })

                return {
                    "success": True,
                    "is_playlist": False,
                    "title": v_title,
                    "count": 1,
                    "videos": videos
                }

        except Exception as e:
            return {"success": False, "error": f"Bilgi ayrıştırılırken hata oluştu: {str(e)}"}

    def start_download(self, items: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """
        Seçili videoları arka plan iş parçacığında indirmeye başlatır.
        items: [{'url': '...', 'title': '...', 'id': '...'}, ...]
        options: {'format': 'mp4'|'mp3'|'mkv'|'webm'|'m4a'|'wav', 'quality': 'best'|'1080p'|..., 'output_dir': '...'}
        """
        with self._lock:
            if self.status["status"] == "downloading":
                return {"success": False, "error": "Zaten devam eden bir indirme işlemi var."}

            if not items:
                return {"success": False, "error": "İndirilecek video seçilmedi."}

            if not self._get_ytdlp_cmd():
                return {
                    "success": False,
                    "error": "yt-dlp bulunamadı. Lütfen Modül Mağazasından bağımlılıkları kurun veya yt-dlp'yi sistem PATH'ine ekleyin."
                }

            target_format = (options.get("format") or "mp4").lower()
            if target_format in ("mp3", "m4a", "wav") and not self._get_ffmpeg_exe():
                return {
                    "success": False,
                    "error": "Ses formatına dönüştürme için FFmpeg bulunamadı. Lütfen Modül Mağazasından veya sisteminizden FFmpeg kurun."
                }

            output_dir = options.get("output_dir") or self.get_default_download_folder()
            
            # Oynatma listesi indiriliyorsa, o oynatma listesinin adıyla alt klasör oluştur
            is_playlist = options.get("is_playlist", False)
            playlist_title = options.get("playlist_title", "")
            if is_playlist and playlist_title:
                sub_folder_name = sanitize_folder_name(playlist_title)
                output_dir = os.path.join(output_dir, sub_folder_name)

            try:
                os.makedirs(output_dir, exist_ok=True)
            except Exception as e:
                return {"success": False, "error": f"Hedef klasör oluşturulamadı: {e}"}

            self._cancel_flag = False
            start_log_msg = f"İndirme başlatıldı. Hedef Klasör: {output_dir} (Toplam {len(items)} video)"
            self.status = {
                "status": "downloading",
                "total_videos": len(items),
                "completed_videos": 0,
                "failed_videos": 0,
                "current_index": 0,
                "current_title": items[0].get("title", ""),
                "percent": 0.0,
                "speed": "",
                "eta": "",
                "overall_percent": 0.0,
                "output_dir": output_dir,
                "logs": [start_log_msg],
                "error_message": "",
                "finished_files": []
            }

            self._download_thread = threading.Thread(
                target=self._download_worker,
                args=(items, options, output_dir),
                daemon=True
            )
            self._download_thread.start()

            return {"success": True}

    def _download_worker(self, items: List[Dict[str, Any]], options: Dict[str, Any], output_dir: str):
        """Arka planda tek tek veya liste halinde yt-dlp ile indirmeleri yürütür."""
        target_format = options.get("format", "mp4").lower()
        quality = options.get("quality", "best").lower()

        is_audio = target_format in ("mp3", "m4a", "wav")
        total = len(items)

        ytdlp_cmd = self._get_ytdlp_cmd()
        ffmpeg_exe = self._get_ffmpeg_exe()

        if not ytdlp_cmd:
            with self._lock:
                self._current_process = None
                self.status["status"] = "error"
                self.status["error_message"] = "yt-dlp bulunamadı."
                self.status["logs"].append("[HATA] yt-dlp bulunamadı.")
            return

        if not is_audio and not ffmpeg_exe:
            with self._lock:
                self.status["logs"].append(
                    "[UYARI] FFmpeg bulunamadı; yüksek çözünürlüklü birleştirme yerine tek akış indirilecek."
                )

        def _build_cmd(video_url: str, use_ipv4: bool) -> List[str]:
            cmd = list(ytdlp_cmd)
            if use_ipv4:
                cmd.append("--force-ipv4")
            cmd.extend([
                "--no-update",
                "--no-warnings",
                "--no-check-certificates",
                "--newline",
                "--no-playlist",
                "--socket-timeout", "25",
                "--retries", "3",
                "--fragment-retries", "3",
            ])
            if ffmpeg_exe:
                cmd.extend(["--ffmpeg-location", ffmpeg_exe])
            cmd.extend(["-o", os.path.join(output_dir, "%(title)s.%(ext)s")])

            if is_audio:
                cmd.extend(["-x", "--audio-format", target_format])
                if target_format in ("mp3", "m4a"):
                    bitrate = "0" if quality in ("best", "320k") else ("192k" if quality == "192k" else "128k")
                    cmd.extend(["--audio-quality", bitrate])
            elif ffmpeg_exe:
                if target_format == "mp4":
                    if quality == "best":
                        fmt_selector = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
                    else:
                        height = quality.replace("p", "")
                        fmt_selector = (
                            f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/"
                            f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
                        )
                else:
                    if quality == "best":
                        fmt_selector = "bestvideo+bestaudio/best"
                    else:
                        height = quality.replace("p", "")
                        fmt_selector = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
                cmd.extend(["-f", fmt_selector, "--merge-output-format", target_format])
            else:
                if quality == "best":
                    fmt_selector = "best[ext=mp4]/best"
                else:
                    height = quality.replace("p", "")
                    fmt_selector = f"best[height<={height}][ext=mp4]/best[height<={height}]/best"
                cmd.extend(["-f", fmt_selector])

            cmd.append(video_url)
            return cmd

        last_error = ""

        for idx, item in enumerate(items, 1):
            if self._cancel_flag:
                break

            video_url = item.get("url")
            video_title = item.get("title", f"Video {idx}")

            with self._lock:
                self.status["current_index"] = idx
                self.status["current_title"] = video_title
                self.status["percent"] = 0.0
                self.status["speed"] = ""
                self.status["eta"] = ""
                self.status["overall_percent"] = round(((idx - 1) / total) * 100, 1)
                self.status["logs"].append(f"[{idx}/{total}] İndiriliyor: {video_title}")

            rc = -1
            item_error = ""

            for attempt_idx, use_ipv4 in enumerate((True, False)):
                if self._cancel_flag:
                    break
                if attempt_idx == 1:
                    with self._lock:
                        self.status["logs"].append(f"[{idx}/{total}] Otomatik IP ile yeniden deneniyor...")

                cmd = _build_cmd(video_url, use_ipv4=use_ipv4)
                try:
                    proc = subprocess.Popen(
                        cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="ignore",
                        creationflags=CREATE_NO_WINDOW
                    )
                    self._current_process = proc

                    for line in iter(proc.stdout.readline, ""):
                        if self._cancel_flag:
                            proc.terminate()
                            break

                        line_clean = line.strip()
                        if not line_clean:
                            continue

                        is_download_line = "[download]" in line_clean
                        pct_match = re.search(r"(\d+(?:\.\d+)?)%", line_clean) if is_download_line else None
                        speed_match = (
                            re.search(r"at\s+([~0-9\.]+[KkMmGg]iB/s|[~0-9\.]+[KkMmGg]B/s)", line_clean)
                            if is_download_line else None
                        )
                        eta_match = re.search(r"ETA\s+(\d+:\d+(?::\d+)?)", line_clean) if is_download_line else None

                        with self._lock:
                            if pct_match:
                                pct_val = float(pct_match.group(1))
                                self.status["percent"] = pct_val
                                overall = ((idx - 1) + (pct_val / 100.0)) / total * 100.0
                                self.status["overall_percent"] = round(overall, 1)

                            if speed_match:
                                self.status["speed"] = speed_match.group(1)

                            if eta_match:
                                self.status["eta"] = eta_match.group(1)

                            if any(tok in line_clean for tok in ("[Merger]", "[ExtractAudio]", "Destination:", "ERROR:", "WARNING:")):
                                self.status["logs"].append(line_clean)
                                if "ERROR:" in line_clean:
                                    item_error = line_clean

                    proc.stdout.close()
                    rc = proc.wait()

                    if rc == 0 or self._cancel_flag:
                        break
                except Exception as ex:
                    item_error = str(ex)
                    with self._lock:
                        self.status["logs"].append(f"[HATA] {video_title}: {item_error}")

            if self._cancel_flag:
                break

            with self._lock:
                if rc == 0:
                    self.status["completed_videos"] += 1
                    self.status["percent"] = 100.0
                    self.status["overall_percent"] = round((idx / total) * 100, 1)
                    self.status["finished_files"].append(video_title)
                    self.status["logs"].append(f"[{idx}/{total}] Tamamlandı: {video_title}")
                else:
                    self.status["failed_videos"] += 1
                    if item_error:
                        last_error = item_error
                    detail = f" - {item_error}" if item_error else ""
                    self.status["logs"].append(f"[HATA] {video_title} indirilemedi (Hata kodu: {rc}){detail}")

        with self._lock:
            self._current_process = None
            if self._cancel_flag:
                self.status["status"] = "cancelled"
                self.status["logs"].append("İndirme kullanıcı tarafından iptal edildi.")
            elif self.status["completed_videos"] == 0:
                self.status["status"] = "error"
                self.status["overall_percent"] = 0.0
                self.status["error_message"] = last_error or "Seçili videolar indirilemedi."
                self.status["logs"].append(f"[HATA] İndirme başarısız: {self.status['error_message']}")
            elif self.status["failed_videos"] > 0:
                self.status["status"] = "completed"
                self.status["overall_percent"] = 100.0
                self.status["error_message"] = f"{self.status['failed_videos']} video indirilemedi."
                self.status["logs"].append(
                    f"İndirme tamamlandı: {self.status['completed_videos']}/{total} başarılı, "
                    f"{self.status['failed_videos']} başarısız."
                )
            else:
                self.status["status"] = "completed"
                self.status["overall_percent"] = 100.0
                self.status["logs"].append("Tüm seçili indirmeler başarıyla tamamlandı!")

    def get_download_status(self) -> Dict[str, Any]:
        """Ön yüze anlık indirme ilerleme durumunu döner."""
        with self._lock:
            return dict(self.status)

    def cancel_download(self) -> Dict[str, Any]:
        """Devam eden indirme işlemini iptal eder."""
        with self._lock:
            self._cancel_flag = True
            if self._current_process:
                try:
                    self._current_process.terminate()
                except Exception:
                    pass
            self.status["status"] = "cancelled"
            return {"success": True}

    def play_with_ffplay(self, url: str) -> Dict[str, Any]:
        """İsteğe bağlı olarak videoyu veya sesi harici ffplay penceresinde başlatır."""
        ffplay_exe = self._get_ffplay_exe()
        if not ffplay_exe:
            return {"success": False, "error": "ffplay bulunamadı. Lütfen FFmpeg'i kurun veya sistem PATH'ine ekleyin."}

        ytdlp_cmd = self._get_ytdlp_cmd()
        if not ytdlp_cmd:
            return {"success": False, "error": "Akış bağlantısını almak için yt-dlp bulunamadı."}

        try:
            resolve_cmd = ytdlp_cmd + [
                "--force-ipv4",
                "--no-update",
                "--no-warnings",
                "--no-check-certificates",
                "-f", "best[ext=mp4]/best",
                "-g",
                url
            ]
            res = subprocess.run(
                resolve_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=20,
                creationflags=CREATE_NO_WINDOW
            )
            stream_url = next((line.strip() for line in (res.stdout or "").splitlines() if line.strip()), "")
            if not stream_url:
                err_msg = (res.stderr or "").strip() or "Oynatılabilir akış bağlantısı alınamadı."
                return {"success": False, "error": err_msg}

            cmd = [ffplay_exe, "-autoexit", "-window_title", "Önizleme", stream_url]
            subprocess.Popen(cmd, creationflags=CREATE_NO_WINDOW)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
