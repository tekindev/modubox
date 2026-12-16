"""
Ses Düzenleme Aracı (Audio Editor) Modülü.
Çoklu ses akışı, dakika:saniye:salise hassasiyetinde klip kesme, silme, ayırma,
dinleme ve birleştirip dışa aktarma (export/indirme) stüdyosu.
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
    import soundfile as sf
    import sounddevice as sd
    import numpy as np
    AUDIO_LIBS_AVAILABLE = True
except ImportError:
    sf = None
    sd = None
    np = None
    AUDIO_LIBS_AVAILABLE = False


SUPPORTED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".wma", ".aiff", ".opus"}


class Tool:
    """Ses Düzenleme Aracı Arka Uç Sınıfı."""

    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.ffmpeg_exe = self._find_ffmpeg()
        self.temp_dir = os.path.join(tempfile.gettempdir(), "alet_cantasi_ses_duzenleyici")
        os.makedirs(self.temp_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._clip_counter = 0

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

    def _format_size(self, size_bytes: int) -> str:
        """Bayt cinsinden boyutu insan okunabilir formata dönüştürür."""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

    def get_default_output_folder(self) -> str:
        """Kullanıcının varsayılan İndirilenler veya Müzik klasörünü döner."""
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(downloads):
            return downloads
        music = os.path.join(os.path.expanduser("~"), "Music")
        if os.path.isdir(music):
            return music
        return os.path.expanduser("~")

    # -------------------------------------------------------------------------
    # Başlangıç ve Durum Bilgileri
    # -------------------------------------------------------------------------

    def get_initial_data(self) -> Dict[str, Any]:
        """Arayüz ilk açıldığında gerekli ayar ve durumları döner."""
        return {
            "success": True,
            "ffmpeg_available": os.path.isfile(self.ffmpeg_exe),
            "ffmpeg_path": self.ffmpeg_exe,
            "audio_libs_available": AUDIO_LIBS_AVAILABLE,
            "default_output_dir": self.get_default_output_folder(),
            "temp_dir": self.temp_dir,
            "export_formats": [
                {"id": "mp3", "label": "MP3 (Standart - 320 kbps)"},
                {"id": "wav", "label": "WAV (Kayıpsız / Stüdyo)"},
                {"id": "flac", "label": "FLAC (Kayıpsız Sıkıştırılmış)"},
                {"id": "m4a", "label": "M4A / AAC"}
            ]
        }

    # -------------------------------------------------------------------------
    # Dosya Seçimi ve Bilgi Alma
    # -------------------------------------------------------------------------

    def select_audio_files(self) -> Dict[str, Any]:
        """Sistem diyalogu açarak kullanıcının birden fazla ses dosyası seçmesini sağlar."""
        try:
            if webview and webview.windows:
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.OPEN_DIALOG,
                    allow_multiple=True,
                    file_types=(
                        "Ses Dosyaları (*.mp3;*.wav;*.m4a;*.flac;*.ogg;*.aac;*.wma;*.aiff;*.opus)",
                        "Tüm Dosyalar (*.*)"
                    )
                )
                if chosen and len(chosen) > 0:
                    loaded_clips = []
                    for path in chosen:
                        clip_info = self.process_and_load_clip(path)
                        if clip_info and clip_info.get("success"):
                            loaded_clips.append(clip_info["clip"])
                    return {"success": True, "clips": loaded_clips}
                return {"success": False, "cancelled": True}
            return {"success": False, "error": "Pencere yöneticisi bulunamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def process_and_load_clip(self, file_path: str, custom_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Bir ses dosyasını okur, süresini tespit eder,
        tarayıcı Web Audio API'sinin %100 sorunsuz çözebilmesi için
        gerekirse hafif bir WAV kopyası hazırlar ve Base64 verisiyle döner.
        """
        if not os.path.isfile(file_path):
            return {"success": False, "error": f"Dosya bulunamadı: {file_path}"}

        try:
            file_name = custom_name or os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            size_str = self._format_size(file_size)
            ext = os.path.splitext(file_path)[1].lower()

            self._clip_counter += 1
            clip_id = f"clip_{int(time.time())}_{self._clip_counter}"

            # Ses süresini ve örnekleme hızını belirle
            duration = 0.0
            sample_rate = 44100
            channels = 2

            # 1. Deneme: soundfile ile doğrudan oku
            if AUDIO_LIBS_AVAILABLE and ext in {".wav", ".flac", ".ogg"}:
                try:
                    with sf.SoundFile(file_path) as sfile:
                        sample_rate = sfile.samplerate
                        channels = sfile.channels
                        duration = len(sfile) / float(sample_rate)
                except Exception:
                    pass

            # 2. Deneme: FFmpeg ile süre öğrenme veya tarayıcı için hazır WAV'a dönüştürme
            wav_preview_path = os.path.join(self.temp_dir, f"{clip_id}_preview.wav")
            
            # Eğer dosya zaten küçük bir wav ise doğrudan kullanabiliriz, aksi halde
            # FFmpeg ile hafif 44.1kHz 16bit WAV oluşturuyoruz (bu sayede Web Audio API sıfır gecikmeyle çözer)
            if os.path.isfile(self.ffmpeg_exe):
                cmd = [
                    self.ffmpeg_exe, "-y",
                    "-i", file_path,
                    "-vn",
                    "-acodec", "pcm_s16le",
                    "-ar", "44100",
                    "-ac", "2",
                    wav_preview_path
                ]
                subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if os.path.isfile(wav_preview_path):
                    with sf.SoundFile(wav_preview_path) as sfw:
                        duration = len(sfw) / float(sfw.samplerate)
                        sample_rate = sfw.samplerate
                        channels = sfw.channels
            elif AUDIO_LIBS_AVAILABLE and duration == 0.0:
                # FFmpeg yoksa soundfile fallback
                data, sr = sf.read(file_path)
                sample_rate = sr
                channels = data.shape[1] if data.ndim > 1 else 1
                duration = len(data) / float(sr)
                sf.write(wav_preview_path, data, sr)

            if not os.path.isfile(wav_preview_path):
                # Doğrudan orijinal dosyayı kullanmayı dene
                wav_preview_path = file_path

            # Base64 veri hazırla (Frontend AudioContext için)
            with open(wav_preview_path, "rb") as f:
                b64_content = base64.b64encode(f.read()).decode("utf-8")

            clip_data = {
                "id": clip_id,
                "name": file_name,
                "path": file_path,
                "preview_path": wav_preview_path,
                "duration": round(duration, 3),
                "size_str": size_str,
                "sample_rate": sample_rate,
                "channels": channels,
                "data_url": f"data:audio/wav;base64,{b64_content}"
            }

            return {"success": True, "clip": clip_data}

        except Exception as e:
            return {"success": False, "error": f"Ses yüklenirken hata oluştu: {str(e)}"}

    # -------------------------------------------------------------------------
    # Düzenleme Eylemleri: Bölme / Ayırma (Split)
    # -------------------------------------------------------------------------

    def split_audio_clip(self, file_path: str, start_sec: float, end_sec: float, new_name: str) -> Dict[str, Any]:
        """
        Belirtilen zaman aralığını (start_sec - end_sec) orijinal parçadan kesip
        bağımsız yeni bir ses parçası (klip) olarak döner.
        """
        if not os.path.isfile(file_path):
            return {"success": False, "error": "Kaynak dosya bulunamadı."}

        try:
            start_sec = max(0.0, float(start_sec))
            end_sec = max(start_sec + 0.01, float(end_sec))
            duration = end_sec - start_sec

            self._clip_counter += 1
            out_filename = f"{new_name or 'Ayrilan_Parca'}_{self._clip_counter}.wav"
            out_path = os.path.join(self.temp_dir, out_filename)

            if os.path.isfile(self.ffmpeg_exe):
                cmd = [
                    self.ffmpeg_exe, "-y",
                    "-ss", f"{start_sec:.3f}",
                    "-to", f"{end_sec:.3f}",
                    "-i", file_path,
                    "-vn",
                    "-acodec", "pcm_s16le",
                    "-ar", "44100",
                    "-ac", "2",
                    out_path
                ]
                res = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if res.returncode != 0:
                    return {"success": False, "error": f"FFmpeg kesme hatası: {res.stderr.decode('utf-8', errors='ignore')}"}
            elif AUDIO_LIBS_AVAILABLE:
                data, sr = sf.read(file_path)
                s_idx = int(start_sec * sr)
                e_idx = min(len(data), int(end_sec * sr))
                sliced = data[s_idx:e_idx]
                sf.write(out_path, sliced, sr)
            else:
                return {"success": False, "error": "FFmpeg veya SoundFile kütüphanesi bulunamadı."}

            return self.process_and_load_clip(out_path, custom_name=new_name)

        except Exception as e:
            return {"success": False, "error": f"Parça ayrılırken hata: {str(e)}"}

    # -------------------------------------------------------------------------
    # Düzenleme Eylemleri: Seçili Kısmı Silme (Delete Range)
    # -------------------------------------------------------------------------

    def cut_and_remove_range(self, file_path: str, cut_start_sec: float, cut_end_sec: float, new_name: str) -> Dict[str, Any]:
        """
        Belirtilen zaman aralığını ses klibinden siler.
        Aralıktan önceki ve sonraki kısımları birleştirerek yeni güncellenmiş klibi üretir.
        """
        if not os.path.isfile(file_path):
            return {"success": False, "error": "Kaynak dosya bulunamadı."}

        try:
            cut_start_sec = max(0.0, float(cut_start_sec))
            cut_end_sec = max(cut_start_sec + 0.01, float(cut_end_sec))

            self._clip_counter += 1
            out_filename = f"{new_name or 'Duzenlenmis_Parca'}_{self._clip_counter}.wav"
            out_path = os.path.join(self.temp_dir, out_filename)

            if AUDIO_LIBS_AVAILABLE:
                # Soundfile ve Numpy ile çerçeve hassasiyetinde çıkarma
                data, sr = sf.read(file_path)
                s_idx = int(cut_start_sec * sr)
                e_idx = min(len(data), int(cut_end_sec * sr))

                part1 = data[:s_idx]
                part2 = data[e_idx:]
                
                if len(part1) > 0 and len(part2) > 0:
                    combined = np.concatenate([part1, part2], axis=0)
                elif len(part1) > 0:
                    combined = part1
                elif len(part2) > 0:
                    combined = part2
                else:
                    return {"success": False, "error": "Klibin tamamı silindi, geriye ses kalmadı."}

                sf.write(out_path, combined, sr)
                return self.process_and_load_clip(out_path, custom_name=new_name)

            elif os.path.isfile(self.ffmpeg_exe):
                # FFmpeg atrim ve concat filtresi
                filter_str = (
                    f"[0:a]atrim=start=0:end={cut_start_sec:.3f},asetpts=PTS-STARTPTS[p1];"
                    f"[0:a]atrim=start={cut_end_sec:.3f},asetpts=PTS-STARTPTS[p2];"
                    f"[p1][p2]concat=n=2:v=0:a=1[out]"
                )
                cmd = [
                    self.ffmpeg_exe, "-y",
                    "-i", file_path,
                    "-filter_complex", filter_str,
                    "-map", "[out]",
                    "-acodec", "pcm_s16le",
                    "-ar", "44100",
                    "-ac", "2",
                    out_path
                ]
                res = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if res.returncode != 0:
                    return {"success": False, "error": f"FFmpeg silme işlemi hatası: {res.stderr.decode('utf-8', errors='ignore')}"}

                return self.process_and_load_clip(out_path, custom_name=new_name)
            else:
                return {"success": False, "error": "İşlem yapabilecek ses kütüphanesi bulunamadı."}

        except Exception as e:
            return {"success": False, "error": f"Bölge silinirken hata: {str(e)}"}

    # -------------------------------------------------------------------------
    # Dışa Aktarma / İndirme (Export)
    # -------------------------------------------------------------------------

    def save_file_dialog(self, default_filename: str = "duzenlenmis_ses.mp3", ext: str = "mp3") -> Dict[str, Any]:
        """Kullanıcının çıktıyı kaydetmek istediği konumu seçmesi için diyalog açar."""
        try:
            if webview and webview.windows:
                filter_name = f"{ext.upper()} Dosyası (*.{ext})"
                chosen = webview.windows[0].create_file_dialog(
                    dialog_type=webview.SAVE_DIALOG,
                    save_filename=default_filename,
                    file_types=(filter_name, "Tüm Dosyalar (*.*)")
                )
                if chosen:
                    target_path = chosen if isinstance(chosen, str) else chosen[0]
                    return {"success": True, "target_path": target_path}
                return {"success": False, "cancelled": True}
            return {"success": False, "error": "Pencere yöneticisi bulunamadı."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def export_timeline(self, clips_data: List[Dict[str, Any]], export_format: str = "mp3", target_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Akıştaki tüm parçaları belirtilen sırayla birleştirip (concat)
        tek bir MP3, WAV, FLAC vb. dosya olarak belirtilen konuma kaydeder.
        """
        if not clips_data or len(clips_data) == 0:
            return {"success": False, "error": "Akışta dışa aktarılacak ses parçası yok."}

        export_format = export_format.lower().strip()
        if export_format not in {"mp3", "wav", "flac", "m4a", "ogg"}:
            export_format = "mp3"

        # Eğer hedef yol verilmediyse varsayılan İndirilenler klasörüne kaydet
        if not target_path:
            out_name = f"AletCantasi_Ses_{int(time.time())}.{export_format}"
            target_path = os.path.join(self.get_default_output_folder(), out_name)

        os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)

        try:
            # 1. FFmpeg Concat Protokolü için geçici dosya listesi hazırla
            concat_list_file = os.path.join(self.temp_dir, f"concat_{int(time.time())}.txt")
            valid_paths = []
            
            for c in clips_data:
                c_path = c.get("preview_path") or c.get("path")
                if c_path and os.path.isfile(c_path):
                    valid_paths.append(os.path.abspath(c_path))

            if not valid_paths:
                return {"success": False, "error": "Geçerli ses dosyaları bulunamadı."}

            # Tek bir parça varsa doğrudan dönüştürüp kopyalayabiliriz
            if len(valid_paths) == 1:
                return self.convert_or_copy(valid_paths[0], target_path, export_format)

            # Çoklu parça birleştirme
            if os.path.isfile(self.ffmpeg_exe):
                with open(concat_list_file, "w", encoding="utf-8") as f:
                    for vp in valid_paths:
                        safe_p = vp.replace("\\", "/")
                        f.write(f"file '{safe_p}'\n")

                cmd = [
                    self.ffmpeg_exe, "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", concat_list_file
                ]

                # Format ve codec ayarları
                if export_format == "mp3":
                    cmd.extend(["-c:a", "libmp3lame", "-b:a", "320k"])
                elif export_format == "wav":
                    cmd.extend(["-c:a", "pcm_s16le", "-ar", "44100"])
                elif export_format == "flac":
                    cmd.extend(["-c:a", "flac"])
                elif export_format == "m4a":
                    cmd.extend(["-c:a", "aac", "-b:a", "256k"])

                cmd.append(target_path)

                res = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )

                try:
                    os.remove(concat_list_file)
                except Exception:
                    pass

                if res.returncode == 0 and os.path.isfile(target_path):
                    return {
                        "success": True,
                        "output_path": target_path,
                        "file_name": os.path.basename(target_path),
                        "file_size": self._format_size(os.path.getsize(target_path))
                    }
                else:
                    return {"success": False, "error": f"Birleştirme hatası: {res.stderr.decode('utf-8', errors='ignore')}"}

            elif AUDIO_LIBS_AVAILABLE:
                # Python SoundFile + Numpy ile birleştirme
                all_arrays = []
                target_sr = 44100
                for vp in valid_paths:
                    d, sr = sf.read(vp)
                    if d.ndim == 1:
                        d = np.column_stack([d, d])
                    all_arrays.append(d)

                merged = np.concatenate(all_arrays, axis=0)
                # Wav olarak yaz
                if export_format == "wav":
                    sf.write(target_path, merged, target_sr)
                    return {
                        "success": True,
                        "output_path": target_path,
                        "file_name": os.path.basename(target_path),
                        "file_size": self._format_size(os.path.getsize(target_path))
                    }
                else:
                    return {"success": False, "error": f"'{export_format}' için FFmpeg gereklidir."}

            return {"success": False, "error": "Ses birleştirme aracı bulunamadı."}

        except Exception as e:
            return {"success": False, "error": f"Dışa aktarma hatası: {str(e)}"}

    def convert_or_copy(self, source_path: str, target_path: str, export_format: str) -> Dict[str, Any]:
        """Tek bir dosyayı hedef formata dönüştürür."""
        try:
            if os.path.isfile(self.ffmpeg_exe):
                cmd = [self.ffmpeg_exe, "-y", "-i", source_path]
                if export_format == "mp3":
                    cmd.extend(["-c:a", "libmp3lame", "-b:a", "320k"])
                elif export_format == "wav":
                    cmd.extend(["-c:a", "pcm_s16le", "-ar", "44100"])
                elif export_format == "flac":
                    cmd.extend(["-c:a", "flac"])
                elif export_format == "m4a":
                    cmd.extend(["-c:a", "aac", "-b:a", "256k"])
                cmd.append(target_path)

                res = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                if res.returncode == 0 and os.path.isfile(target_path):
                    return {
                        "success": True,
                        "output_path": target_path,
                        "file_name": os.path.basename(target_path),
                        "file_size": self._format_size(os.path.getsize(target_path))
                    }
            shutil.copy2(source_path, target_path)
            return {
                "success": True,
                "output_path": target_path,
                "file_name": os.path.basename(target_path),
                "file_size": self._format_size(os.path.getsize(target_path))
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_in_explorer(self, file_path: str) -> Dict[str, Any]:
        """İlgili dosyayı veya bulunduğu klasörü Windows Gezgininde gösterir."""
        try:
            if not os.path.exists(file_path):
                return {"success": False, "error": "Dosya veya klasör mevcut değil."}

            if sys.platform == "win32":
                if os.path.isfile(file_path):
                    subprocess.Popen(f'explorer /select,"{os.path.abspath(file_path)}"')
                else:
                    subprocess.Popen(f'explorer "{os.path.abspath(file_path)}"')
                return {"success": True}
            else:
                return {"success": False, "error": "İşletim sistemi desteklenmiyor."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def paste_clipboard(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanmış ses dosyalarını alır."""
        try:
            import clipboard_helper
            clip_res = clipboard_helper.get_clipboard_data()
            if clip_res and clip_res.get("type") == "files":
                files = clip_res.get("data", [])
                audio_files = [f for f in files if os.path.splitext(f)[1].lower() in SUPPORTED_AUDIO_EXTS]
                if audio_files:
                    loaded_clips = []
                    for f in audio_files:
                        c_info = self.process_and_load_clip(f)
                        if c_info and c_info.get("success"):
                            loaded_clips.append(c_info["clip"])
                    return {"success": True, "clips": loaded_clips}
                return {"success": False, "error": "Panoda geçerli bir ses dosyası bulunamadı."}
            return {"success": False, "error": "Panoda ses dosyası kopyalanmamış."}
        except Exception as e:
            return {"success": False, "error": f"Pano okunamadı: {str(e)}"}
