"""
Ses Kaydedici & Seslendirme Stüdyosu Modülü.
Seslendirmenler ve genel ses kaydı ihtiyaçları için yüksek erişilebilirlikli,
normal ve klasör (metin + ses) kayıt altyapısı sunar.
"""

import os
import sys
import time
import base64
import shutil
import tempfile
import threading
import subprocess
from typing import Dict, Any, List, Optional

try:
    import webview
except ImportError:
    webview = None

try:
    import sounddevice as sd
    import soundfile as sf
    import numpy as np
    AUDIO_AVAILABLE = True
except ImportError:
    sd = None
    sf = None
    np = None
    AUDIO_AVAILABLE = False


class Tool:
    """Ses Kaydedici ve Seslendirme Modülü Arka Uç Sınıfı."""

    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.ffmpeg_exe = self._find_ffmpeg()
        self.temp_dir = os.path.join(tempfile.gettempdir(), "alet_cantasi_ses_kayit")
        os.makedirs(self.temp_dir, exist_ok=True)

        # Kayıt durumu değişkenleri
        self._lock = threading.Lock()
        self._stream: Optional[sd.InputStream] = None
        self._is_recording = False
        self._is_paused = False
        self._start_time = 0.0
        self._accumulated_time = 0.0
        self._pause_start_time = 0.0
        self._audio_frames: List[np.ndarray] = []
        self._samplerate = 44100
        self._channels = 1
        self._current_peak = 0.0  # 0.0 - 1.0 (VU metre)
        self._active_target_id: Optional[str] = None  # "normal" veya "take_1", vb.

        # Oturum önbelleği: {take_id: {"mp3_path": ..., "duration": ..., "base64": ...}}
        self._recordings_cache: Dict[str, Dict[str, Any]] = {}

    def _find_ffmpeg(self) -> str:
        """FFmpeg çalıştırılabilir dosyasını tespit eder."""
        candidates = [
            os.path.abspath(os.path.join(self.base_dir, "..", "..", "tools_tools", "ffmpeg.exe")),
            os.path.abspath(os.path.join(self.base_dir, "..", "tools_tools", "ffmpeg.exe")),
            os.path.abspath(os.path.join(self.base_dir, "ffmpeg.exe")),
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c

        sys_ffmpeg = shutil.which("ffmpeg")
        if sys_ffmpeg:
            return sys_ffmpeg

        return candidates[0]

    # -------------------------------------------------------------------------
    # Cihaz Bilgisi ve Başlangıç Verileri
    # -------------------------------------------------------------------------

    def get_initial_data(self) -> Dict[str, Any]:
        """Arayüz ilk açıldığında gerekli tüm ayarları ve cihazları döner."""
        devices = self.get_audio_devices()
        return {
            "success": True,
            "audio_available": AUDIO_AVAILABLE,
            "ffmpeg_available": os.path.isfile(self.ffmpeg_exe),
            "devices": devices.get("devices", []),
            "default_device_id": devices.get("default_id", None),
            "temp_dir": self.temp_dir,
        }

    def get_audio_devices(self) -> Dict[str, Any]:
        """Kullanılabilir mikrofon ve ses giriş cihazlarını listeler."""
        if not AUDIO_AVAILABLE or sd is None:
            return {
                "success": False,
                "error": "sounddevice veya numpy kütüphanesi yüklü değil.",
                "devices": [],
            }

        try:
            device_list = sd.query_devices()
            default_in = sd.default.device[0]

            seen_names = set()
            clean_devices = []

            for idx, dev in enumerate(device_list):
                if dev.get("max_input_channels", 0) > 0:
                    raw_name = dev.get("name", f"Giriş Cihazı {idx}")
                    # Temizleme ve tekilleştirme
                    display_name = raw_name.strip()
                    if display_name in seen_names:
                        display_name = f"{display_name} (#{idx})"
                    seen_names.add(display_name)

                    is_default = (idx == default_in)
                    clean_devices.append({
                        "id": idx,
                        "name": display_name,
                        "channels": dev.get("max_input_channels", 1),
                        "default_samplerate": int(dev.get("default_samplerate", 44100)),
                        "is_default": is_default,
                    })

            return {
                "success": True,
                "devices": clean_devices,
                "default_id": default_in,
            }
        except Exception as e:
            return {"success": False, "error": str(e), "devices": []}

    # -------------------------------------------------------------------------
    # Ses Kaydı Kontrolleri (Start, Pause, Resume, Stop, Status)
    # -------------------------------------------------------------------------

    def _audio_callback(self, indata, frames, time_info, status):
        """sounddevice akışının arka plan ses yakalama geri çağrımı."""
        if not self._is_recording or self._is_paused:
            self._current_peak = 0.0
            return

        # Frame kopyasını listeye ekle
        self._audio_frames.append(indata.copy())

        # VU metre için tepe (peak) seviyesini hesapla (0.0 - 1.0)
        try:
            peak = float(np.max(np.abs(indata)))
            self._current_peak = min(1.0, max(0.0, peak))
        except Exception:
            self._current_peak = 0.0

    def start_recording(self, target_id: str = "normal", device_id: Optional[int] = None) -> Dict[str, Any]:
        """Ses kaydını başlatır."""
        if not AUDIO_AVAILABLE:
            return {"success": False, "error": "Ses motoru hazır değil (sounddevice eksik)."}

        with self._lock:
            if self._is_recording:
                return {"success": False, "error": "Zaten aktif bir kayıt devam ediyor."}

            try:
                self._audio_frames = []
                self._current_peak = 0.0
                self._samplerate = 44100
                self._channels = 1
                self._active_target_id = target_id
                self._accumulated_time = 0.0

                # Seçili cihaz geçerli mi kontrol et
                selected_device = device_id
                if selected_device is not None:
                    try:
                        dev_info = sd.query_devices(selected_device)
                        if dev_info.get("max_input_channels", 0) <= 0:
                            selected_device = None
                    except Exception:
                        selected_device = None

                self._stream = sd.InputStream(
                    samplerate=self._samplerate,
                    channels=self._channels,
                    dtype="float32",
                    device=selected_device,
                    callback=self._audio_callback,
                    blocksize=1024,
                )
                self._stream.start()

                self._is_recording = True
                self._is_paused = False
                self._start_time = time.time()

                return {
                    "success": True,
                    "target_id": target_id,
                    "device_id": selected_device,
                }
            except Exception as e:
                self._is_recording = False
                self._is_paused = False
                if self._stream:
                    try:
                        self._stream.close()
                    except Exception:
                        pass
                    self._stream = None
                return {"success": False, "error": f"Kayıt başlatılamadı: {str(e)}"}

    def pause_recording(self) -> Dict[str, Any]:
        """Aktif kaydı duraklatır."""
        with self._lock:
            if not self._is_recording or self._is_paused:
                return {"success": False, "error": "Duraklatılacak aktif kayıt yok."}

            self._is_paused = True
            self._accumulated_time += (time.time() - self._start_time)
            self._current_peak = 0.0
            return {"success": True, "elapsed": self._accumulated_time}

    def resume_recording(self) -> Dict[str, Any]:
        """Duraklatılmış kaydı devam ettirir."""
        with self._lock:
            if not self._is_recording or not self._is_paused:
                return {"success": False, "error": "Devam ettirilecek duraklatılmış kayıt yok."}

            self._is_paused = False
            self._start_time = time.time()
            return {"success": True}

    def get_recording_status(self) -> Dict[str, Any]:
        """Kayıt durumu, geçen süre ve canlı VU seviyesini döner."""
        with self._lock:
            elapsed = self._accumulated_time
            if self._is_recording and not self._is_paused:
                elapsed += (time.time() - self._start_time)

            return {
                "is_recording": self._is_recording,
                "is_paused": self._is_paused,
                "target_id": self._active_target_id,
                "elapsed_seconds": round(elapsed, 1),
                "peak_level": round(self._current_peak * 100, 1),  # 0-100%
            }

    def stop_recording(self, target_id: Optional[str] = None) -> Dict[str, Any]:
        """Kaydı durdurur, MP3 olarak kodlar ve base64 önizleme verisi üretir."""
        with self._lock:
            if not self._is_recording:
                return {"success": False, "error": "Durdurulacak aktif bir kayıt bulunamadı."}

            target = target_id or self._active_target_id or "normal"

            # Stream'i kapat
            try:
                if self._stream:
                    self._stream.stop()
                    self._stream.close()
                    self._stream = None
            except Exception as e:
                print(f"[UYARI] Stream kapatılırken hata: {e}")

            total_elapsed = self._accumulated_time
            if not self._is_paused:
                total_elapsed += (time.time() - self._start_time)

            self._is_recording = False
            self._is_paused = False
            self._current_peak = 0.0
            frames = list(self._audio_frames)
            self._audio_frames = []

        if not frames:
            return {"success": False, "error": "Kayıtta ses verisi bulunamadı."}

        try:
            # Ses parçalarını birleştir
            audio_data = np.concatenate(frames, axis=0)
            duration_sec = len(audio_data) / float(self._samplerate)

            # Geçici WAV dosyasına yaz
            safe_id = "".join(c for c in target if c.isalnum() or c in ("_", "-")) or "rec"
            temp_wav = os.path.join(self.temp_dir, f"{safe_id}_{int(time.time())}.wav")
            temp_mp3 = os.path.join(self.temp_dir, f"{safe_id}_{int(time.time())}.mp3")

            sf.write(temp_wav, audio_data, self._samplerate, format="WAV", subtype="PCM_16")

            # FFmpeg ile MP3'e dönüştür (192 kbps, net ses kalitesi)
            mp3_created = False
            if os.path.isfile(self.ffmpeg_exe):
                cmd = [
                    self.ffmpeg_exe,
                    "-y",
                    "-i", temp_wav,
                    "-vn",
                    "-ar", str(self._samplerate),
                    "-b:a", "192k",
                    temp_mp3,
                ]
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if res.returncode == 0 and os.path.isfile(temp_mp3) and os.path.getsize(temp_mp3) > 0:
                    mp3_created = True

            final_audio_path = temp_mp3 if mp3_created else temp_wav
            mime_type = "audio/mp3" if mp3_created else "audio/wav"

            # Base64 veri hazırla (arayüzdeki HTML5 audio player için)
            with open(final_audio_path, "rb") as f:
                raw_bytes = f.read()
                b64_str = base64.b64encode(raw_bytes).decode("ascii")
                data_uri = f"data:{mime_type};base64,{b64_str}"

            # Önbelleğe kaydet
            result_info = {
                "target_id": target,
                "file_path": final_audio_path,
                "data_uri": data_uri,
                "duration_seconds": round(duration_sec, 2),
                "duration_formatted": self._format_seconds(duration_sec),
                "file_size": len(raw_bytes),
            }
            self._recordings_cache[target] = result_info

            # Geçici WAV dosyasını temizle (MP3 oluştuysa)
            if mp3_created and os.path.isfile(temp_wav):
                try:
                    os.remove(temp_wav)
                except Exception:
                    pass

            return {
                "success": True,
                "data": result_info,
            }

        except Exception as e:
            return {"success": False, "error": f"Kayıt işlenirken hata oluştu: {str(e)}"}

    def _format_seconds(self, secs: float) -> str:
        """Saniyeyi DD:SS formatına dönüştürür."""
        if secs <= 0:
            return "00:00"
        m, s = divmod(int(secs), 60)
        return f"{m:02d}:{s:02d}"

    # -------------------------------------------------------------------------
    # Tekil (Normal) Kayıt Kaydetme
    # -------------------------------------------------------------------------

    def save_single_recording(self, target_id: str = "normal", custom_filename: str = "kayit.mp3") -> Dict[str, Any]:
        """Tekil kaydı işletim sistemi dosya kaydetme penceresiyle kaydeder."""
        rec = self._recordings_cache.get(target_id)
        if not rec or not os.path.isfile(rec["file_path"]):
            return {"success": False, "error": "Kaydedilecek geçerli bir ses kaydı bulunamadı."}

        source_path = rec["file_path"]
        ext = os.path.splitext(source_path)[1]
        default_name = custom_filename if custom_filename.endswith(ext) else f"{custom_filename}{ext}"

        dest_file = None
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.SAVE_DIALOG,
                    save_filename=default_name,
                    file_types=("Ses Dosyaları (*.mp3;*.wav)", "Tüm Dosyalar (*.*)"),
                )
                if chosen:
                    dest_file = chosen if isinstance(chosen, str) else chosen[0]
        except Exception as e:
            print(f"[UYARI] webview kaydet penceresi açılamadı: {e}")

        # Fallback: tkinter
        if not dest_file:
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                dest_file = filedialog.asksaveasfilename(
                    initialfile=default_name,
                    defaultextension=ext,
                    filetypes=[("Ses Dosyası", f"*{ext}"), ("Tüm Dosyalar", "*.*")],
                )
                root.destroy()
            except Exception:
                pass

        if not dest_file:
            return {"success": False, "cancelled": True}

        try:
            shutil.copy2(source_path, dest_file)
            return {
                "success": True,
                "saved_path": dest_file,
                "file_name": os.path.basename(dest_file),
            }
        except Exception as e:
            return {"success": False, "error": f"Dosya kaydedilemedi: {str(e)}"}

    # -------------------------------------------------------------------------
    # Klasör Kaydı (Seslendirmen Projesi) Dışa Aktarma
    # -------------------------------------------------------------------------

    def select_folder(self) -> Dict[str, Any]:
        """Kullanıcıya klasör seçici penceresi açar."""
        selected_folder = None
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(dialog_type=webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    selected_folder = chosen[0]
        except Exception as e:
            print(f"[UYARI] webview klasör penceresi hatası: {e}")

        if not selected_folder:
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                selected_folder = filedialog.askdirectory()
                root.destroy()
            except Exception:
                pass

        if selected_folder:
            return {"success": True, "folder_path": selected_folder}
        return {"success": False, "cancelled": True}

    def export_folder_session(self, target_folder: str, session_name: str, takes_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Klasör Kaydını (Seslendirmen Yapılarını) belirtilen hedef klasöre kaydeder.
        Her yapı için:
        - {i}. kayıt.txt (okunan metin)
        - {i}. kayıt.mp3 (ses kaydı)
        dosyalarını oluşturur.
        """
        if not target_folder or not target_folder.strip():
            return {"success": False, "error": "Geçerli bir hedef klasör seçilmedi."}

        target_folder = os.path.abspath(target_folder.strip())
        os.makedirs(target_folder, exist_ok=True)

        if not takes_data or not isinstance(takes_data, list):
            return {"success": False, "error": "Dışa aktarılacak kayıt yapısı bulunamadı."}

        # İsteğe bağlı alt klasör oluşturma (session_name doluysa)
        export_dir = target_folder
        if session_name and session_name.strip():
            safe_session_folder = "".join(c for c in session_name.strip() if c not in '<>:"/\\|?*').strip()
            if safe_session_folder:
                export_dir = os.path.join(target_folder, safe_session_folder)
                os.makedirs(export_dir, exist_ok=True)

        created_files = []
        errors = []

        for item in takes_data:
            idx = item.get("index", 1)
            take_id = item.get("take_id", f"take_{idx}")
            text_content = item.get("text", "").strip()

            base_name = f"{idx}. kayıt"

            # 1. Metin Dosyası: {i}. kayıt.txt (Windows Not Defteri ile tam uyumlu UTF-8)
            txt_path = os.path.join(export_dir, f"{base_name}.txt")
            try:
                with open(txt_path, "w", encoding="utf-8-sig") as f:
                    f.write(text_content)
                created_files.append(f"{base_name}.txt")
            except Exception as e:
                errors.append(f"{base_name}.txt kaydedilemedi: {e}")

            # 2. Ses Dosyası: {i}. kayıt.mp3
            rec = self._recordings_cache.get(take_id)
            if rec and os.path.isfile(rec.get("file_path", "")):
                source_audio = rec["file_path"]
                ext = os.path.splitext(source_audio)[1].lower()
                target_mp3_path = os.path.join(export_dir, f"{base_name}.mp3")

                try:
                    if ext == ".mp3":
                        shutil.copy2(source_audio, target_mp3_path)
                    else:
                        # Eğer WAV ise FFmpeg ile MP3'e çevirip kaydet
                        if os.path.isfile(self.ffmpeg_exe):
                            subprocess.run([
                                self.ffmpeg_exe, "-y", "-i", source_audio,
                                "-vn", "-ar", "44100", "-b:a", "192k",
                                target_mp3_path
                            ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        else:
                            shutil.copy2(source_audio, os.path.join(export_dir, f"{base_name}{ext}"))
                    created_files.append(f"{base_name}.mp3")
                except Exception as e:
                    errors.append(f"{base_name}.mp3 kaydedilemedi: {e}")

        if not created_files and errors:
            return {"success": False, "error": "; ".join(errors)}

        return {
            "success": True,
            "export_dir": export_dir,
            "created_count": len(created_files),
            "created_files": created_files,
            "errors": errors,
        }

    def open_folder(self, folder_path: str) -> Dict[str, Any]:
        """Klasörü Windows Dosya Gezgini'nde açar."""
        try:
            if os.path.isdir(folder_path):
                os.startfile(folder_path)
                return {"success": True}
            return {"success": False, "error": "Klasör mevcut değil."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def remove_take_recording(self, take_id: str) -> Dict[str, Any]:
        """Silinen veya sıfırlanan bir yapının önbellekteki ses dosyasını temizler."""
        if take_id in self._recordings_cache:
            rec = self._recordings_cache.pop(take_id)
            try:
                if os.path.isfile(rec.get("file_path", "")):
                    os.remove(rec["file_path"])
            except Exception:
                pass
        return {"success": True}
