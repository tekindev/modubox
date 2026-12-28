"""
ModuBox (Desktop Toolbox) - Ana Uygulama, Modül Yöneticisi ve Ayarlar
Modern, genişletilebilir ve pywebview tabanlı masaüstü uygulaması.
"""

import sys
import os
import json
import time
import shutil
import zipfile
import inspect
import tempfile
import threading
import subprocess
import urllib.request
import urllib.error
import importlib.util
from typing import Dict, Any, List, Optional, Tuple
import webview

APP_VERSION = "1.0.5"
GITHUB_REPO = "tekindev/modubox"

# Türkçe karakter duyarlı sıralama tablosu
TR_ALPHABET = "abcçdefgğhıijklmnoöprsştuüvyz"
TR_SORT_MAP = {char: idx for idx, char in enumerate(TR_ALPHABET)}


def tr_sort_key(text: str) -> list:
    """Türkçe alfabetik sıralama için sıralama anahtarı üretir."""
    # Türkçe i/ı harf dönüşümü
    cleaned = text.lower().replace("İ", "i").replace("I", "ı")
    return [TR_SORT_MAP.get(ch, ord(ch) + 1000) for ch in cleaned]


class SettingsManager:
    """ayarlar.json dosyasını yöneten, kalıcı ayar ve istatistik servisi."""

    DEFAULT_SETTINGS = {
        "theme": "dark",
        "language": "tr",
        "sort_by": "usage",
        "modules_dir": "modules",
        "usage_stats": {},
        "pinned_modules": [],
    }

    def __init__(self, config_path: str):
        self.config_path = os.path.abspath(config_path)
        # Klasörün varlığından emin ol
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        self.settings: Dict[str, Any] = {}
        self._last_mtime: float = 0
        self.load()

    def _check_reload(self) -> None:
        """Diskteki ayarlar.json dosyası harici olarak değiştirilmişse veya yeni dosya konmuşsa otomatik yeniden yükler."""
        if os.path.isfile(self.config_path):
            try:
                current_mtime = os.path.getmtime(self.config_path)
                if current_mtime != self._last_mtime:
                    self.load()
            except Exception:
                pass

    def load(self) -> Dict[str, Any]:
        """ayarlar.json dosyasını yükler, yoksa varsayılanları oluşturur."""
        if os.path.isfile(self.config_path):
            try:
                self._last_mtime = os.path.getmtime(self.config_path)
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        # Varsayılan anahtarları eksikse tamamla
                        self.settings = dict(self.DEFAULT_SETTINGS)
                        self.settings.update(data)
                        if not isinstance(self.settings.get("usage_stats"), dict):
                            self.settings["usage_stats"] = {}
                        if not isinstance(self.settings.get("pinned_modules"), list):
                            self.settings["pinned_modules"] = []
                        else:
                            self.settings["pinned_modules"] = [
                                str(x) for x in self.settings["pinned_modules"] if isinstance(x, str) and x.strip()
                            ]
                        return self.settings
            except Exception as e:
                print(f"[UYARI] ayarlar.json okunamadı, varsayılanlar yükleniyor: {e}")

        # Dosya yoksa veya bozuksa varsayılanı kaydet
        self.settings = dict(self.DEFAULT_SETTINGS)
        self.save()
        return self.settings

    def save(self) -> bool:
        """Ayarları ayarlar.json dosyasına atomik/güvenli olarak kaydeder."""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            temp_path = self.config_path + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
            if os.path.exists(self.config_path):
                os.remove(self.config_path)
            os.rename(temp_path, self.config_path)
            self._last_mtime = os.path.getmtime(self.config_path)
            return True
        except Exception as e:
            print(f"[HATA] Ayarlar kaydedilirken hata: {e}")
            return False

    def get_all(self) -> Dict[str, Any]:
        """Tüm ayarları döner."""
        self._check_reload()
        return dict(self.settings)

    def get(self, key: str, default: Any = None) -> Any:
        """Belirtilen ayar anahtarını döner."""
        self._check_reload()
        return self.settings.get(key, default)

    def update_settings(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Ayarları günceller ve kaydeder."""
        self._check_reload()
        for k, v in new_settings.items():
            if k in ("theme", "language", "sort_by", "modules_dir", "usage_stats", "pinned_modules"):
                self.settings[k] = v
        self.save()
        return self.get_all()

    def toggle_pin_module(self, module_id: str) -> Tuple[bool, List[str]]:
        """Bir modülü sabitler veya sabitlemesini kaldırır."""
        self._check_reload()
        pinned = list(self.settings.get("pinned_modules") or [])
        if module_id in pinned:
            pinned = [m for m in pinned if m != module_id]
            is_pinned = False
        else:
            pinned.append(module_id)
            is_pinned = True
        self.settings["pinned_modules"] = pinned
        self.save()
        return is_pinned, pinned

    def remove_pinned_module(self, module_id: str) -> None:
        """Silinen bir modülü sabitleme listesinden temizler."""
        self._check_reload()
        pinned = list(self.settings.get("pinned_modules") or [])
        if module_id in pinned:
            self.settings["pinned_modules"] = [m for m in pinned if m != module_id]
            self.save()

    def record_usage(self, module_id: str) -> int:
        """Bir modülün kullanım/açılma sayısını artırır."""
        self._check_reload()
        stats = self.settings.setdefault("usage_stats", {})
        stats[module_id] = stats.get(module_id, 0) + 1
        self.save()
        return stats[module_id]

    def reset_usage_stats(self) -> None:
        """Kullanım istatistiklerini sıfırlar."""
        self.settings["usage_stats"] = {}
        self.save()

    def import_settings(self, json_content: str) -> Dict[str, Any]:
        """Dışarıdan JSON metni olarak gelen ayarları doğrular, içe aktarır ve kaydeder."""
        try:
            data = json.loads(json_content)
            if not isinstance(data, dict):
                raise ValueError("JSON geçerli bir ayar nesnesi içermelidir.")

            self._check_reload()
            if "theme" in data and data["theme"] in ("dark", "light"):
                self.settings["theme"] = data["theme"]
            if "language" in data and data["language"] in ("tr", "en", "de", "fr", "es"):
                self.settings["language"] = data["language"]
            if "sort_by" in data and data["sort_by"] in ("usage", "alphabetical", "alphabetical_desc", "default"):
                self.settings["sort_by"] = data["sort_by"]
            if "modules_dir" in data and isinstance(data["modules_dir"], str) and data["modules_dir"].strip():
                self.settings["modules_dir"] = data["modules_dir"].strip()
            if "usage_stats" in data and isinstance(data["usage_stats"], dict):
                self.settings["usage_stats"] = data["usage_stats"]
            if "pinned_modules" in data and isinstance(data["pinned_modules"], list):
                self.settings["pinned_modules"] = [
                    str(x) for x in data["pinned_modules"] if isinstance(x, str) and x.strip()
                ]

            self.save()
            return {"success": True, "settings": self.get_all()}
        except Exception as e:
            return {"success": False, "error": f"Geçersiz JSON formatı: {str(e)}"}

    def export_settings(self) -> str:
        """Mevcut ayarları biçimli JSON metni olarak döner."""
        self._check_reload()
        return json.dumps(self.settings, ensure_ascii=False, indent=2)


class ModuleManager:
    """modules/ altındaki sekme klasörlerini (araclar vb.) otomatik keşfeden ve yükleyen yönetici."""

    TAB_DIRECTORIES = {
        "tools": "araclar",
    }

    def __init__(self, base_dir: str, settings_mgr: SettingsManager):
        self.base_dir = os.path.abspath(base_dir)
        self.settings_mgr = settings_mgr
        self.loaded_modules: Dict[str, Dict[str, Any]] = {}
        self.modules_dir = self._resolve_modules_path(settings_mgr.get("modules_dir", "modules"))

    def _resolve_modules_path(self, path_str: str) -> str:
        if os.path.isabs(path_str):
            return path_str
        return os.path.abspath(os.path.join(self.base_dir, path_str))

    def set_modules_dir(self, new_dir_str: str) -> bool:
        """Modül dizinini günceller ve modülleri yeniden tarar."""
        resolved = self._resolve_modules_path(new_dir_str)
        self.modules_dir = resolved
        self.settings_mgr.update_settings({"modules_dir": new_dir_str})
        self.discover_and_load_modules()
        return True

    def _scan_folder(self, target_dir: str, category: str):
        """Belirtilen klasör altındaki modülleri tarayıp loaded_modules içine ekler."""
        if not os.path.isdir(target_dir):
            return

        for item in os.listdir(target_dir):
            if item in ("veriler", "tools_tools", "__pycache__") or item.startswith("."):
                continue

            item_path = os.path.join(target_dir, item)
            if not os.path.isdir(item_path):
                continue

            meta_file = os.path.join(item_path, "meta.json")
            view_file = os.path.join(item_path, "view.html")

            if not os.path.isfile(meta_file) or not os.path.isfile(view_file):
                continue

            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    meta = json.load(f)

                module_id = meta.get("id", item)
                entry_file_name = meta.get("entry", "tool.py")
                entry_file_path = os.path.join(item_path, entry_file_name)

                if not os.path.isfile(entry_file_path):
                    print(f"[HATA] {module_id}: Giriş dosyası ({entry_file_name}) bulunamadı.")
                    continue

                # Kategori bilgisini ekle
                meta["category"] = category

                # Dinamik olarak tool.py dosyasını yükle
                spec = importlib.util.spec_from_file_location(
                    f"dynamic_module_{category}_{module_id}", entry_file_path
                )
                if spec is None or spec.loader is None:
                    continue

                module_obj = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module_obj)

                # Tool sınıfını bul
                tool_class = getattr(module_obj, "Tool", None)
                if tool_class is None:
                    for attr_name in dir(module_obj):
                        attr = getattr(module_obj, attr_name)
                        if inspect.isclass(attr) and attr.__module__ == module_obj.__name__:
                            tool_class = attr
                            break

                if tool_class is None:
                    print(f"[HATA] {module_id}: Bir Tool sınıfı bulunamadı.")
                    continue

                instance = tool_class()
                self.loaded_modules[module_id] = {
                    "meta": meta,
                    "instance": instance,
                    "view_path": view_file,
                    "folder_path": item_path,
                    "category": category,
                }
                print(f"[BAŞARILI] Modül yüklendi [{category}]: {meta.get('name', module_id)} ({module_id})")

            except Exception as e:
                print(f"[HATA] {item} modülü yüklenirken hata: {e}")

    def discover_and_load_modules(self) -> List[Dict[str, Any]]:
        """Sekmelere ait klasörleri (araclar, oyunlar vb.) ve modülleri tarar."""
        self.loaded_modules.clear()

        if not os.path.isdir(self.modules_dir):
            print(f"[UYARI] Modül dizini bulunamadı: {self.modules_dir}")
            return []

        # 1. Tanımlı sekme alt klasörlerini tara (araclar, oyunlar vb.)
        for tab_id, sub_folder in self.TAB_DIRECTORIES.items():
            folder_path = os.path.join(self.modules_dir, sub_folder)
            self._scan_folder(folder_path, category=tab_id)

        # 2. Geriye dönük uyumluluk: doğrudan modules/ altındaki modülleri tara
        special_folders = set(self.TAB_DIRECTORIES.values()) | {"veriler", "tools_tools", "__pycache__"}
        for item in os.listdir(self.modules_dir):
            if item in special_folders or item.startswith("."):
                continue
            item_path = os.path.join(self.modules_dir, item)
            if os.path.isdir(item_path):
                meta_file = os.path.join(item_path, "meta.json")
                if os.path.isfile(meta_file):
                    self._scan_folder(self.modules_dir, category="tools")
                    break

        return self.get_sorted_modules()

    def get_sorted_modules(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """Modülleri kategoriye göre filtreleyip sıralama tercihine (sort_by) göre döner."""
        items = list(self.loaded_modules.values())
        if category:
            items = [mod for mod in items if mod.get("category") == category]

        modules = [dict(mod["meta"]) for mod in items]
        sort_by = self.settings_mgr.get("sort_by", "usage")
        usage_stats = self.settings_mgr.get("usage_stats", {})
        pinned_set = set(self.settings_mgr.get("pinned_modules", []) or [])

        # Modül meta verisine kullanım sayısı, sabitleme durumu ve sürüm ekle
        for m in modules:
            m["usage_count"] = usage_stats.get(m["id"], 0)
            m["pinned"] = m["id"] in pinned_set
            m["version"] = str(m.get("version") or "1.0.0")

        pinned_mods = [m for m in modules if m["pinned"]]
        unpinned_mods = [m for m in modules if not m["pinned"]]

        def sort_group(group: List[Dict[str, Any]]) -> None:
            if sort_by == "usage":
                group.sort(
                    key=lambda m: (-m.get("usage_count", 0), tr_sort_key(m.get("name", "")))
                )
            elif sort_by == "alphabetical":
                group.sort(key=lambda m: tr_sort_key(m.get("name", "")))
            elif sort_by == "alphabetical_desc":
                group.sort(key=lambda m: tr_sort_key(m.get("name", "")), reverse=True)

        sort_group(pinned_mods)
        sort_group(unpinned_mods)

        return pinned_mods + unpinned_mods

    def get_module_view(self, module_id: str) -> str:
        """Modülün view.html içeriğini okur."""
        if module_id not in self.loaded_modules:
            raise ValueError(f"'{module_id}' kimlikli modül bulunamadı.")

        view_path = self.loaded_modules[module_id]["view_path"]
        with open(view_path, "r", encoding="utf-8") as f:
            return f.read()

    def call_action(self, module_id: str, action: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Modül sınıfı üzerindeki bir fonksiyonu çağırır."""
        if module_id not in self.loaded_modules:
            raise ValueError(f"'{module_id}' kimlikli modül bulunamadı.")

        instance = self.loaded_modules[module_id]["instance"]
        if not hasattr(instance, action):
            raise AttributeError(f"'{module_id}' modülünde '{action}' fonksiyonu tanımlı değil.")

        func = getattr(instance, action)
        if not callable(func):
            raise TypeError(f"'{action}' çağrılabilir bir fonksiyon değil.")

        params = params or {}
        if isinstance(params, dict):
            return func(**params)
        elif isinstance(params, (list, tuple)):
            return func(*params)
        else:
            return func(params)


class AppAPI:
    """pywebview JavaScript köprüsü (window.pywebview.api)."""

    def __init__(self, module_manager: ModuleManager, settings_manager: SettingsManager):
        self.mgr = module_manager
        self.settings_mgr = settings_manager
        self.store_mgr = ModuleStoreManager(module_manager)

    def get_modules(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """Arayüze sıralı yüklü modüllerin listesini (kategoriye göre filtrelenmiş) gönderir."""
        return self.mgr.get_sorted_modules(category=category)

    def load_module_view(self, module_id: str) -> str:
        """İstenen modülün HTML arayüzünü döner."""
        try:
            return self.mgr.get_module_view(module_id)
        except Exception as e:
            return f"<div class='error-box'>Görünüm yüklenemedi: {str(e)}</div>"

    def call_module_action(self, module_id: str, action: str, params: Any = None) -> Dict[str, Any]:
        """Modül Python fonksiyonunu çağırır ve sonucu JSON formatında döndürür."""
        try:
            result = self.mgr.call_action(module_id, action, params)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- Ayarlar ve Yapılandırma Metodları ---

    def get_settings(self) -> Dict[str, Any]:
        """Tüm kayıtlı ayarları arayüze döner."""
        settings = self.settings_mgr.get_all()
        settings["modules_dir_absolute"] = self.mgr.modules_dir
        return settings

    def save_settings(self, settings_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Ayarları günceller ve kaydeder."""
        try:
            modules_dir_changed = False
            if "modules_dir" in settings_dict:
                new_dir = settings_dict["modules_dir"]
                if new_dir != self.settings_mgr.get("modules_dir"):
                    modules_dir_changed = True

            updated = self.settings_mgr.update_settings(settings_dict)

            if modules_dir_changed:
                self.mgr.set_modules_dir(settings_dict["modules_dir"])

            return {"success": True, "settings": updated}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def record_usage(self, module_id: str) -> Dict[str, Any]:
        """Bir aracın açılma sayısını artırır."""
        count = self.settings_mgr.record_usage(module_id)
        return {"success": True, "module_id": module_id, "usage_count": count}

    def reset_usage_stats(self) -> Dict[str, Any]:
        """Kullanım sayılarını sıfırlar."""
        self.settings_mgr.reset_usage_stats()
        return {"success": True, "modules": self.mgr.get_sorted_modules()}

    def import_settings_json(self, json_content: str) -> Dict[str, Any]:
        """JSON metnini ayrıştırır ve ayarları günceller."""
        res = self.settings_mgr.import_settings(json_content)
        if res.get("success"):
            # Eğer modül dizini değiştiyse yeniden tara
            new_dir = self.settings_mgr.get("modules_dir")
            self.mgr.set_modules_dir(new_dir)
            res["modules"] = self.mgr.get_sorted_modules()
        return res

    def export_settings_json(self) -> str:
        """Ayarları JSON dizesi olarak döner."""
        return self.settings_mgr.export_settings()

    def select_modules_directory(self) -> Optional[str]:
        """İşletim sistemi yerel klasör seçici penceresini açar."""
        try:
            if webview.windows:
                chosen = webview.windows[0].create_file_dialog(webview.FOLDER_DIALOG)
                if chosen and len(chosen) > 0:
                    selected_folder = chosen[0]
                    return selected_folder
        except Exception as e:
            print(f"[UYARI] Dosya seçim penceresi açılamadı: {e}")
        return None

    def reload_modules(self) -> List[Dict[str, Any]]:
        """Modülleri diskten tekrar tarar ve sıralı döner."""
        return self.mgr.discover_and_load_modules()

    def get_clipboard_data(self) -> Dict[str, Any]:
        """Windows panosundaki kopyalanmış dosya yollarını veya görseli döner."""
        try:
            import clipboard_helper
            return {"success": True, "data": clipboard_helper.get_clipboard_data()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def paste_to_active_module(self, module_id: str) -> Dict[str, Any]:
        """Aktif modülün paste_clipboard fonksiyonunu çağırır."""
        try:
            return self.call_module_action(module_id, "paste_clipboard")
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_app_info(self) -> Dict[str, Any]:
        """Uygulama sürüm ve çalışma modu bilgisini döner."""
        return {
            "version": APP_VERSION,
            "repo": GITHUB_REPO,
            "is_frozen": getattr(sys, "frozen", False),
        }

    def check_for_updates(self) -> Dict[str, Any]:
        """GitHub Releases üzerinden yeni sürüm kontrolü yapar."""
        return UpdateManager.check_for_updates()

    def download_and_apply_update(self, download_url: str) -> Dict[str, Any]:
        """Yeni .exe sürümünü indirir ve uygulamayı yeniden başlatarak uygular."""
        return UpdateManager.download_and_apply_update(download_url)

    def get_store_catalog(self, force_refresh: bool = False) -> Dict[str, Any]:
        """GitHub'dan kurulabilir modül kataloğunu ve bağımlılık durumunu getirir."""
        return self.store_mgr.get_catalog(force_refresh=force_refresh)

    def install_store_module(self, module_id: str) -> Dict[str, Any]:
        """Belirtilen modülü ve gerekli harici araçları (ffmpeg, yt-dlp, pandoc) kurar."""
        return self.store_mgr.install_module(module_id)

    def install_all_store_modules(self) -> Dict[str, Any]:
        """Katalogdaki tüm modülleri ve eksik harici araçları tek seferde kurar."""
        return self.store_mgr.install_all()

    def uninstall_store_module(self, module_id: str) -> Dict[str, Any]:
        """Belirtilen modülü diskten kaldırır."""
        return self.store_mgr.uninstall_module(module_id)

    def update_all_store_modules(self) -> Dict[str, Any]:
        """Yalnızca güncelleme bekleyen kurulu modülleri günceller."""
        return self.store_mgr.update_all_outdated()

    def toggle_pin_module(self, module_id: str) -> Dict[str, Any]:
        """Bir modülü sabitler veya sabitlemesini kaldırır."""
        try:
            is_pinned, pinned_list = self.settings_mgr.toggle_pin_module(module_id)
            return {
                "success": True,
                "module_id": module_id,
                "pinned": is_pinned,
                "pinned_modules": pinned_list,
                "modules": self.mgr.get_sorted_modules("tools"),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_module_folder(self, module_id: str) -> Dict[str, Any]:
        """Belirtilen modülün diskteki klasörünü dosya gezgininde açar."""
        try:
            mod_info = self.mgr.loaded_modules.get(module_id)
            folder_path = mod_info.get("folder_path") if mod_info else os.path.join(self.mgr.modules_dir, "araclar", module_id)
            if not folder_path or not os.path.isdir(folder_path):
                return {"success": False, "error": "Modül klasörü bulunamadı."}
            if os.name == "nt":
                os.startfile(folder_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder_path])
            else:
                subprocess.Popen(["xdg-open", folder_path])
            return {"success": True, "path": folder_path}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_store_progress(self) -> Dict[str, Any]:
        """Devam eden modül/araç indirme ilerlemesini döner."""
        return self.store_mgr.get_progress()

    def get_pending_installs(self) -> List[str]:
        """Kurulum sihirbazından seçilmiş bekleyen modül listesini döner."""
        return self.store_mgr.get_pending_installs()

    def install_pending_modules(self) -> Dict[str, Any]:
        """Kurulum sihirbazından seçilmiş modülleri ve araçlarını indirip kurar."""
        return self.store_mgr.install_pending_modules()

    def get_startup_enabled(self) -> Dict[str, Any]:
        """Windows başlangıcında otomatik başlatma durumunu kontrol eder."""
        if os.name != "nt":
            return {"enabled": False, "supported": False}
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "ModuBox")
                return {"enabled": bool(val), "supported": True}
        except FileNotFoundError:
            return {"enabled": False, "supported": True}
        except Exception as e:
            return {"enabled": False, "supported": True, "error": str(e)}

    def set_startup_enabled(self, enabled: bool) -> Dict[str, Any]:
        """Windows başlangıcında otomatik başlatmayı açar veya kapatır."""
        if os.name != "nt":
            return {"success": False, "error": "Yalnızca Windows'ta desteklenir."}
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                key_path,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                if enabled:
                    if getattr(sys, "frozen", False):
                        cmd = f'"{os.path.abspath(sys.executable)}"'
                    else:
                        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                        exe = pyw if os.path.isfile(pyw) else sys.executable
                        cmd = f'"{exe}" "{os.path.abspath(__file__)}"'
                    winreg.SetValueEx(key, "ModuBox", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "ModuBox")
                    except FileNotFoundError:
                        pass
            return {"success": True, "enabled": bool(enabled)}
        except Exception as e:
            return {"success": False, "error": str(e)}


class UpdateManager:
    """GitHub Releases tabanlı otomatik güncelleme yöneticisi."""

    @staticmethod
    def parse_version(version_str: str) -> Tuple[int, ...]:
        """'v1.2.3' veya '1.2.3' biçimindeki sürüm dizgesini karşılaştırılabilir demete çevirir."""
        cleaned = (version_str or "").strip().lstrip("vV")
        parts = []
        for part in cleaned.split("."):
            digits = ""
            for ch in part:
                if ch.isdigit():
                    digits += ch
                else:
                    break
            parts.append(int(digits) if digits else 0)
        return tuple(parts) if parts else (0,)

    @classmethod
    def check_for_updates(cls, timeout: int = 8) -> Dict[str, Any]:
        """GitHub Releases API üzerinden en son sürümü sorgular."""
        api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
        req = urllib.request.Request(
            api_url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"ModuBox/{APP_VERSION}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {
                    "success": True,
                    "update_available": False,
                    "no_release": True,
                    "current_version": APP_VERSION,
                    "is_frozen": getattr(sys, "frozen", False),
                    "message": "GitHub'da henüz yayınlanmış bir sürüm (Release) bulunmuyor.",
                }
            return {"success": False, "error": f"GitHub API hatası (HTTP {e.code})"}
        except Exception as e:
            return {"success": False, "error": f"Bağlantı hatası: {str(e)}"}

        tag_name = data.get("tag_name") or ""
        latest_version = tag_name.lstrip("vV")
        release_notes = (data.get("body") or "").strip()
        html_url = data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases"

        exe_asset = None
        assets = data.get("assets") or []
        for asset in assets:
            name = (asset.get("name") or "").lower()
            if name.endswith("setup.exe") and "modubox" in name:
                exe_asset = asset
                break
        if exe_asset is None:
            for asset in assets:
                name = (asset.get("name") or "").lower()
                if name.endswith(".exe"):
                    exe_asset = asset
                    if "modubox" in name:
                        break

        update_available = cls.parse_version(latest_version) > cls.parse_version(APP_VERSION)
        return {
            "success": True,
            "update_available": update_available,
            "no_release": False,
            "current_version": APP_VERSION,
            "latest_version": latest_version,
            "tag_name": tag_name,
            "release_notes": release_notes,
            "html_url": html_url,
            "download_url": exe_asset.get("browser_download_url") if exe_asset else None,
            "asset_name": exe_asset.get("name") if exe_asset else None,
            "asset_size": exe_asset.get("size") if exe_asset else 0,
            "is_frozen": getattr(sys, "frozen", False),
        }

    @classmethod
    def download_and_apply_update(cls, download_url: str) -> Dict[str, Any]:
        """Yeni .exe dosyasını indirir, değişim betiğini başlatır ve uygulamayı kapatır."""
        if not getattr(sys, "frozen", False):
            return {
                "success": False,
                "error": "Otomatik güncelleme yalnızca derlenmiş (.exe) sürümde çalışır. Geliştirme modunda 'git pull' kullanabilirsiniz.",
            }

        if not download_url or not (
            download_url.startswith("https://github.com/")
            or download_url.startswith("https://objects.githubusercontent.com/")
        ):
            return {"success": False, "error": "Geçersiz güncelleme indirme bağlantısı."}

        temp_dir = tempfile.gettempdir()
        is_setup_installer = download_url.lower().endswith("setup.exe")
        temp_exe = os.path.join(
            temp_dir,
            "ModuBox_Setup_Update.exe" if is_setup_installer else "ModuBox_Update.exe",
        )
        target_exe = os.path.abspath(sys.executable)
        install_dir = os.path.dirname(target_exe)

        try:
            req = urllib.request.Request(
                download_url,
                headers={"User-Agent": f"ModuBox/{APP_VERSION}"},
            )
            with urllib.request.urlopen(req, timeout=180) as resp, open(temp_exe, "wb") as out_f:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out_f.write(chunk)

            if not os.path.isfile(temp_exe) or os.path.getsize(temp_exe) < 100_000:
                return {"success": False, "error": "İndirilen güncelleme dosyası geçersiz veya eksik."}
        except Exception as e:
            return {"success": False, "error": f"İndirme başarısız: {str(e)}"}

        bat_path = os.path.join(temp_dir, "modubox_updater.bat")
        if is_setup_installer:
            bat_content = (
                "@echo off\r\n"
                "chcp 65001 >nul\r\n"
                "timeout /t 2 /nobreak >nul\r\n"
                f'"{temp_exe}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR="{install_dir}"\r\n'
                "set _MEIPASS=\r\n"
                "set _MEIPASS2=\r\n"
                "set PYINSTALLER_RESET_ENVIRONMENT=1\r\n"
                f'start "" "{target_exe}"\r\n'
                f'del /f /q "{temp_exe}" >nul 2>&1\r\n'
                'del "%~f0"\r\n'
            )
        else:
            bat_content = (
                "@echo off\r\n"
                "chcp 65001 >nul\r\n"
                "set /a count=0\r\n"
                "timeout /t 2 /nobreak >nul\r\n"
                ":retry\r\n"
                f'move /y "{temp_exe}" "{target_exe}" >nul 2>&1\r\n'
                "if errorlevel 1 (\r\n"
                "    set /a count+=1\r\n"
                "    if %count% GEQ 15 goto fail\r\n"
                "    timeout /t 1 /nobreak >nul\r\n"
                "    goto retry\r\n"
                ")\r\n"
                "set _MEIPASS=\r\n"
                "set _MEIPASS2=\r\n"
                "set PYINSTALLER_RESET_ENVIRONMENT=1\r\n"
                f'start "" "{target_exe}"\r\n'
                ':fail\r\n'
                'del "%~f0"\r\n'
            )
        try:
            with open(bat_path, "w", encoding="utf-8") as bf:
                bf.write(bat_content)

            clean_env = os.environ.copy()
            clean_env.pop("_MEIPASS", None)
            clean_env.pop("_MEIPASS2", None)
            clean_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"

            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(["cmd", "/c", bat_path], creationflags=creation_flags, env=clean_env)
            threading.Timer(0.4, lambda: os._exit(0)).start()
            return {"success": True, "restarting": True}
        except Exception as e:
            return {"success": False, "error": f"Güncelleyici başlatılamadı: {str(e)}"}


class ModuleStoreManager:
    """GitHub üzerinden modülleri ve harici CLI araçlarını (ffmpeg, yt-dlp, pandoc) indirip kuran yönetici."""

    REPO_ZIP_URL = f"https://codeload.github.com/{GITHUB_REPO}/zip/refs/heads/main"
    YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
    YTDLP_X86_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_x86.exe"
    FFMPEG_ZIP_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-win64-gpl.zip"
    PANDOC_API_URL = "https://api.github.com/repos/jgm/pandoc/releases/latest"

    MODULE_BINARY_DEPS: Dict[str, List[str]] = {
        "belge_donusturucu": ["pandoc"],
        "medya_donusturucu": ["ffmpeg"],
        "ses_duzenleyici": ["ffmpeg"],
        "ses_kaydedici": ["ffmpeg"],
        "youtube_indirici": ["yt-dlp", "ffmpeg"],
    }

    BINARY_LABELS: Dict[str, str] = {
        "ffmpeg": "FFmpeg & FFplay",
        "yt-dlp": "yt-dlp",
        "pandoc": "Pandoc",
    }

    def __init__(self, module_manager: ModuleManager):
        self.mgr = module_manager
        self._lock = threading.Lock()
        self._progress_lock = threading.Lock()
        self._progress: Dict[str, Any] = {
            "active": False,
            "stage": "",
            "percent": 0,
            "downloaded_mb": 0.0,
            "total_mb": 0.0,
            "speed_mbps": 0.0,
        }
        self._cache_zip_path = os.path.join(tempfile.gettempdir(), "modubox_repo_main.zip")
        self._cache_ts = 0.0

    def _set_progress(self, **kwargs: Any) -> None:
        with self._progress_lock:
            self._progress.update(kwargs)

    def get_progress(self) -> Dict[str, Any]:
        with self._progress_lock:
            return dict(self._progress)

    def _tools_dir(self) -> str:
        path = os.path.join(self.mgr.modules_dir, "tools_tools")
        os.makedirs(path, exist_ok=True)
        return path

    def _araclar_dir(self) -> str:
        path = os.path.join(self.mgr.modules_dir, "araclar")
        os.makedirs(path, exist_ok=True)
        return path

    def _is_binary_installed(self, dep_key: str) -> bool:
        tools_dir = self._tools_dir()
        if dep_key == "ffmpeg":
            return os.path.isfile(os.path.join(tools_dir, "ffmpeg.exe")) or bool(shutil.which("ffmpeg"))
        if dep_key == "yt-dlp":
            return (
                os.path.isfile(os.path.join(tools_dir, "yt-dlp.exe"))
                or os.path.isfile(os.path.join(tools_dir, "yt-dlp_x86.exe"))
                or bool(shutil.which("yt-dlp"))
                or bool(shutil.which("yt-dlp_x86"))
            )
        if dep_key == "pandoc":
            return os.path.isfile(os.path.join(tools_dir, "pandoc.exe")) or bool(shutil.which("pandoc"))
        return True

    def _download_file(self, url: str, dest_path: str, timeout: int = 120, label: str = "") -> None:
        req = urllib.request.Request(url, headers={"User-Agent": f"ModuBox/{APP_VERSION}"})
        start_ts = time.time()
        last_update = 0.0
        downloaded = 0
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest_path, "wb") as out_f:
            total_hdr = resp.headers.get("Content-Length")
            total_bytes = int(total_hdr) if total_hdr and total_hdr.isdigit() else 0
            if label:
                self._set_progress(
                    active=True,
                    stage=label,
                    percent=0 if total_bytes > 0 else -1,
                    downloaded_mb=0.0,
                    total_mb=round(total_bytes / (1024 * 1024), 1) if total_bytes > 0 else 0.0,
                    speed_mbps=0.0,
                )
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out_f.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if label and (now - last_update >= 0.15 or (total_bytes and downloaded >= total_bytes)):
                    elapsed = max(now - start_ts, 0.05)
                    speed = (downloaded / (1024 * 1024)) / elapsed
                    pct = int(min(100, (downloaded * 100) / total_bytes)) if total_bytes > 0 else -1
                    self._set_progress(
                        active=True,
                        stage=label,
                        percent=pct,
                        downloaded_mb=round(downloaded / (1024 * 1024), 1),
                        total_mb=round(total_bytes / (1024 * 1024), 1) if total_bytes > 0 else 0.0,
                        speed_mbps=round(speed, 2),
                    )
                    last_update = now

    def _ensure_repo_zip(self, force_refresh: bool = False) -> str:
        now = time.time()
        if (
            not force_refresh
            and os.path.isfile(self._cache_zip_path)
            and (now - self._cache_ts) < 300
        ):
            return self._cache_zip_path
        tmp_dl = self._cache_zip_path + ".tmp"
        self._download_file(self.REPO_ZIP_URL, tmp_dl, timeout=60, label="GitHub modül paketi indiriliyor...")
        os.replace(tmp_dl, self._cache_zip_path)
        self._cache_ts = now
        return self._cache_zip_path

    def _ensure_binary_dep(self, dep_key: str) -> None:
        if self._is_binary_installed(dep_key):
            return

        tools_dir = self._tools_dir()
        if dep_key == "yt-dlp":
            is_64bit = sys.maxsize > 2**32
            exe_name = "yt-dlp.exe" if is_64bit else "yt-dlp_x86.exe"
            download_url = self.YTDLP_URL if is_64bit else self.YTDLP_X86_URL
            dest = os.path.join(tools_dir, exe_name)
            tmp_exe = dest + ".tmp"
            self._download_file(download_url, tmp_exe, timeout=120, label="yt-dlp indiriliyor...")
            os.replace(tmp_exe, dest)
            return

        if dep_key == "ffmpeg":
            tmp_zip = os.path.join(tempfile.gettempdir(), "modubox_ffmpeg.zip")
            try:
                self._download_file(self.FFMPEG_ZIP_URL, tmp_zip, timeout=300, label="FFmpeg & FFplay indiriliyor...")
                self._set_progress(stage="FFmpeg arşivden çıkarılıyor...", percent=100)
                with zipfile.ZipFile(tmp_zip, "r") as zf:
                    for member in zf.namelist():
                        base = os.path.basename(member).lower()
                        if base in ("ffmpeg.exe", "ffplay.exe"):
                            target_path = os.path.join(tools_dir, base)
                            with zf.open(member) as src, open(target_path, "wb") as dst:
                                shutil.copyfileobj(src, dst)
            finally:
                if os.path.isfile(tmp_zip):
                    os.remove(tmp_zip)
            return

        if dep_key == "pandoc":
            self._set_progress(active=True, stage="Pandoc sürümü sorgulanıyor...", percent=-1, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)
            req = urllib.request.Request(
                self.PANDOC_API_URL,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"ModuBox/{APP_VERSION}",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                release_data = json.loads(resp.read().decode("utf-8"))
            zip_url = None
            for asset in release_data.get("assets") or []:
                name = (asset.get("name") or "").lower()
                if "windows-x86_64" in name and name.endswith(".zip"):
                    zip_url = asset.get("browser_download_url")
                    break
            if not zip_url:
                raise RuntimeError("Pandoc Windows paketi bulunamadı.")

            tmp_zip = os.path.join(tempfile.gettempdir(), "modubox_pandoc.zip")
            try:
                self._download_file(zip_url, tmp_zip, timeout=180, label="Pandoc indiriliyor...")
                self._set_progress(stage="Pandoc arşivden çıkarılıyor...", percent=100)
                with zipfile.ZipFile(tmp_zip, "r") as zf:
                    for member in zf.namelist():
                        if os.path.basename(member).lower() == "pandoc.exe":
                            target_path = os.path.join(tools_dir, "pandoc.exe")
                            with zf.open(member) as src, open(target_path, "wb") as dst:
                                shutil.copyfileobj(src, dst)
                            break
            finally:
                if os.path.isfile(tmp_zip):
                    os.remove(tmp_zip)
            return

    def _extract_module_from_zip(self, zip_path: str, module_id: str) -> bool:
        araclar_dir = self._araclar_dir()
        target_mod_dir = os.path.join(araclar_dir, module_id)
        os.makedirs(target_mod_dir, exist_ok=True)

        extracted_any = False
        marker = f"/modules/araclar/{module_id}/"
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if marker in member and not member.endswith("/"):
                    rel_path = member.split(marker, 1)[1]
                    if not rel_path or ".." in rel_path.split("/"):
                        continue
                    dest_file = os.path.join(target_mod_dir, rel_path.replace("/", os.sep))
                    os.makedirs(os.path.dirname(dest_file), exist_ok=True)
                    with zf.open(member) as src, open(dest_file, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    extracted_any = True
        return extracted_any

    def _get_local_module_version(self, module_id: str) -> Optional[str]:
        meta_path = os.path.join(self._araclar_dir(), module_id, "meta.json")
        if not os.path.isfile(meta_path):
            return None
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                local_meta = json.load(f)
            return str(local_meta.get("version") or "1.0.0")
        except Exception:
            return "1.0.0"

    def get_catalog(self, force_refresh: bool = False) -> Dict[str, Any]:
        try:
            with self._lock:
                zip_path = self._ensure_repo_zip(force_refresh=force_refresh)
                catalog: List[Dict[str, Any]] = []
                araclar_dir = self._araclar_dir()

                with zipfile.ZipFile(zip_path, "r") as zf:
                    for member in zf.namelist():
                        if "/modules/araclar/" in member and member.endswith("/meta.json"):
                            parts = member.split("/modules/araclar/", 1)[1].split("/")
                            if len(parts) != 2:
                                continue
                            mod_id = parts[0]
                            try:
                                meta = json.loads(zf.read(member).decode("utf-8"))
                            except Exception:
                                meta = {}
                            deps = self.MODULE_BINARY_DEPS.get(mod_id, [])
                            dep_statuses = [
                                {
                                    "key": d,
                                    "label": self.BINARY_LABELS.get(d, d),
                                    "installed": self._is_binary_installed(d),
                                }
                                for d in deps
                            ]
                            installed_mod = os.path.isfile(os.path.join(araclar_dir, mod_id, "tool.py"))
                            remote_version = str(meta.get("version") or "1.0.0")
                            local_version = self._get_local_module_version(mod_id) if installed_mod else None
                            update_available = bool(
                                installed_mod
                                and UpdateManager.parse_version(remote_version) > UpdateManager.parse_version(local_version or "1.0.0")
                            )
                            catalog.append({
                                "id": mod_id,
                                "name": meta.get("name", mod_id),
                                "description": meta.get("description", ""),
                                "icon": meta.get("icon", "tool"),
                                "languages": meta.get("languages", ["tr"]),
                                "version": remote_version,
                                "remote_version": remote_version,
                                "local_version": local_version,
                                "installed": installed_mod,
                                "update_available": update_available,
                                "deps": dep_statuses,
                            })

                catalog.sort(key=lambda item: tr_sort_key(item["name"]))
                return {"success": True, "catalog": catalog}
        except Exception as e:
            return {"success": False, "error": f"Modül kataloğu alınamadı: {str(e)}"}

    def install_module(self, module_id: str) -> Dict[str, Any]:
        try:
            with self._lock:
                self._set_progress(active=True, stage=f"'{module_id}' hazırlanıyor...", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)
                zip_path = self._ensure_repo_zip(force_refresh=False)
                self._set_progress(stage=f"'{module_id}' dosyaları çıkarılıyor...", percent=100)
                ok = self._extract_module_from_zip(zip_path, module_id)
                if not ok:
                    return {"success": False, "error": f"'{module_id}' modülü GitHub deposunda bulunamadı."}

                for dep in self.MODULE_BINARY_DEPS.get(module_id, []):
                    self._ensure_binary_dep(dep)

                modules = self.mgr.discover_and_load_modules()
                return {"success": True, "modules": modules, "installed_id": module_id}
        except Exception as e:
            return {"success": False, "error": f"Kurulum hatası: {str(e)}"}
        finally:
            self._set_progress(active=False, stage="", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)

    def install_all(self) -> Dict[str, Any]:
        cat_res = self.get_catalog(force_refresh=True)
        if not cat_res.get("success"):
            return cat_res
        try:
            with self._lock:
                self._set_progress(active=True, stage="Tüm modüller kuruluyor...", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)
                zip_path = self._ensure_repo_zip(force_refresh=False)
                needed_deps = set()
                for item in cat_res.get("catalog", []):
                    mod_id = item["id"]
                    self._extract_module_from_zip(zip_path, mod_id)
                    for dep in self.MODULE_BINARY_DEPS.get(mod_id, []):
                        needed_deps.add(dep)

                for dep in sorted(needed_deps):
                    self._ensure_binary_dep(dep)

                modules = self.mgr.discover_and_load_modules()
                return {"success": True, "modules": modules}
        except Exception as e:
            return {"success": False, "error": f"Toplu kurulum hatası: {str(e)}"}
        finally:
            self._set_progress(active=False, stage="", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)

    def update_all_outdated(self) -> Dict[str, Any]:
        cat_res = self.get_catalog(force_refresh=True)
        if not cat_res.get("success"):
            return cat_res
        outdated = [item for item in cat_res.get("catalog", []) if item.get("update_available")]
        if not outdated:
            return {"success": True, "modules": self.mgr.get_sorted_modules(), "updated": []}
        try:
            with self._lock:
                self._set_progress(active=True, stage="Güncellemeler indiriliyor...", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)
                zip_path = self._ensure_repo_zip(force_refresh=False)
                needed_deps = set()
                updated_ids = []
                total = len(outdated)
                for idx, item in enumerate(outdated, start=1):
                    mod_id = item["id"]
                    pct = int((idx * 100) / total)
                    self._set_progress(stage=f"'{mod_id}' güncelleniyor ({idx}/{total})...", percent=pct)
                    if self._extract_module_from_zip(zip_path, mod_id):
                        updated_ids.append(mod_id)
                        for dep in self.MODULE_BINARY_DEPS.get(mod_id, []):
                            needed_deps.add(dep)

                for dep in sorted(needed_deps):
                    self._ensure_binary_dep(dep)

                modules = self.mgr.discover_and_load_modules()
                return {"success": True, "modules": modules, "updated": updated_ids}
        except Exception as e:
            return {"success": False, "error": f"Toplu güncelleme hatası: {str(e)}"}
        finally:
            self._set_progress(active=False, stage="", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)

    def uninstall_module(self, module_id: str) -> Dict[str, Any]:
        try:
            with self._lock:
                target_dir = os.path.join(self._araclar_dir(), module_id)
                if os.path.isdir(target_dir):
                    shutil.rmtree(target_dir)
                self.mgr.settings_mgr.remove_pinned_module(module_id)
                modules = self.mgr.discover_and_load_modules()
                return {"success": True, "modules": modules, "uninstalled_id": module_id}
        except Exception as e:
            return {"success": False, "error": f"Kaldırma hatası: {str(e)}"}

    def _pending_file(self) -> str:
        return os.path.join(self.mgr.modules_dir, "veriler", "pending_install.json")

    def get_pending_installs(self) -> List[str]:
        pfile = self._pending_file()
        if not os.path.isfile(pfile):
            return []
        try:
            with open(pfile, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except Exception:
            pass
        return []

    def install_pending_modules(self) -> Dict[str, Any]:
        pending = self.get_pending_installs()
        if not pending:
            return {"success": True, "modules": self.mgr.get_sorted_modules(), "installed": []}
        try:
            with self._lock:
                self._set_progress(active=True, stage="Seçili modüller hazırlanıyor...", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)
                zip_path = self._ensure_repo_zip(force_refresh=True)
                needed_deps = set()
                installed_ids = []
                for mod_id in pending:
                    self._set_progress(stage=f"'{mod_id}' kuruluyor...", percent=100)
                    if self._extract_module_from_zip(zip_path, mod_id):
                        installed_ids.append(mod_id)
                        for dep in self.MODULE_BINARY_DEPS.get(mod_id, []):
                            needed_deps.add(dep)

                for dep in sorted(needed_deps):
                    self._ensure_binary_dep(dep)

                pfile = self._pending_file()
                if os.path.isfile(pfile):
                    os.remove(pfile)

                modules = self.mgr.discover_and_load_modules()
                return {"success": True, "modules": modules, "installed": installed_ids}
        except Exception as e:
            return {"success": False, "error": f"Kurulum hatası: {str(e)}"}
        finally:
            self._set_progress(active=False, stage="", percent=0, downloaded_mb=0.0, total_mb=0.0, speed_mbps=0.0)


def main():
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(os.path.abspath(sys.executable))
        bundle_dir = getattr(sys, "_MEIPASS", base_dir)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        bundle_dir = base_dir

    config_file = os.path.join(base_dir, "modules", "veriler", "ayarlar.json")

    # Eski kök dizinde kalmış ayarlar.json varsa yeni konuma otomatik taşı
    old_config_file = os.path.join(base_dir, "ayarlar.json")
    if os.path.isfile(old_config_file) and not os.path.isfile(config_file):
        try:
            os.makedirs(os.path.dirname(config_file), exist_ok=True)
            import shutil
            shutil.move(old_config_file, config_file)
        except Exception as e:
            print(f"[BİLGİ] Eski ayarlar dosyası taşınamadı: {e}")

    gui_dir = os.path.join(base_dir, "gui")
    if not os.path.isdir(gui_dir):
        gui_dir = os.path.join(bundle_dir, "gui")
    index_file = os.path.join(gui_dir, "index.html")

    # Ayarlar ve Modül yöneticilerini başlat
    settings_mgr = SettingsManager(config_file)
    module_mgr = ModuleManager(base_dir, settings_mgr)
    module_mgr.discover_and_load_modules()

    # JS API köprüsü
    api = AppAPI(module_mgr, settings_mgr)

    # pywebview ayarlarını yapılandır
    webview.settings["ALLOW_DOWNLOADS"] = True

    # pywebview penceresini oluştur ve başlat
    window = webview.create_window(
        title="ModuBox",
        url=index_file,
        js_api=api,
        width=1120,
        height=740,
        min_size=(880, 580),
        background_color="#202225" if settings_mgr.get("theme") == "dark" else "#ffffff",
        text_select=True,
    )

    webview.start(debug=False)


if __name__ == "__main__":
    main()
