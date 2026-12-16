/**
 * ModuBox - Modern Masaüstü Uygulaması
 * İstemci Tarafı Etkileşim, Klavye Gezinimi, Ayarlar ve Python Köprüsü
 */

(function () {
  "use strict";

  const AppState = {
    modulesByTab: {
      tools: [],
    },
    activeModuleId: {
      tools: null,
    },
    activeTabId: "tools",
    settings: {
      theme: "dark",
      sort_by: "usage",
      modules_dir: "modules",
      usage_stats: {},
    },
    isReady: false,
    lastFocusedElement: null,
  };

  const WORKSPACE_TABS = ["tools"];

  const FILE_UPLOAD_MODULES = [
    "belge_donusturucu",
    "resim_donusturucu",
    "medya_donusturucu",
    "qr_tarayici",
    "exif_goruntuleyici",
  ];

  // DOM Elemanları
  const dom = {
    // Araçlar Sekmesi Elemanları
    toolList: document.getElementById("tool-list"),
    toolsCount: document.getElementById("tools-count"),
    moduleContainer: document.getElementById("module-container"),
    mainContent: document.getElementById("main-content"),

    srAnnouncements: document.getElementById("sr-announcements"),
    toastContainer: document.getElementById("toast-container"),
    connectionStatus: document.getElementById("connection-status"),

    // Sekmeler
    tabBtnTools: document.getElementById("tab-btn-tools"),
    pageTools: document.getElementById("page-tools"),

    // Ayarlar Modalı Elemanları
    settingsModal: document.getElementById("settings-modal"),
    btnOpenSettings: document.getElementById("btn-open-settings"),
    btnCloseSettings: document.getElementById("btn-close-settings"),
    settingsTabBtns: document.querySelectorAll(".settings-tab-btn"),
    settingsPanels: document.querySelectorAll(".settings-panel"),

    // Görünüm (Tema)
    cardThemeDark: document.getElementById("card-theme-dark"),
    cardThemeLight: document.getElementById("card-theme-light"),

    // Sıralama
    sortRadios: document.querySelectorAll('input[name="sort_by"]'),
    usageTableBody: document.getElementById("usage-stats-tbody"),
    btnResetStats: document.getElementById("btn-reset-stats"),

    // Gelişmiş
    modulesPathInput: document.getElementById("modules-path-input"),
    btnBrowseModules: document.getElementById("btn-browse-modules"),
    btnSaveModulesPath: document.getElementById("btn-save-modules-path"),
    btnExportSettings: document.getElementById("btn-export-settings"),
    importFileInput: document.getElementById("import-file-input"),
    selectedFileName: document.getElementById("selected-file-name"),
    importJsonTextarea: document.getElementById("import-json-textarea"),
    importStatusMsg: document.getElementById("import-status-msg"),
    btnApplyImportedJson: document.getElementById("btn-apply-imported-json"),
  };

  /**
   * Ekran Okuyucu için erişilebilir duyuru yapar.
   */
  function announce(message) {
    if (dom.srAnnouncements) {
      dom.srAnnouncements.textContent = "";
      setTimeout(() => {
        dom.srAnnouncements.textContent = message;
      }, 50);
    }
  }

  /**
   * Discord tarzı toast bildirim gösterir.
   */
  function showToast(message, type = "info", duration = 3200) {
    if (!dom.toastContainer) return;

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.setAttribute("role", "alert");

    let icon = "";
    if (type === "success") icon = "✓";
    else if (type === "warning") icon = "";
    else if (type === "error") icon = "✕";

    toast.innerHTML = `<span aria-hidden="true" style="font-weight: bold;">${icon}</span> <span>${escapeHtml(message)}</span>`;
    dom.toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.animation = "fadeOut 0.25s ease forwards";
      setTimeout(() => {
        if (toast.parentNode) {
          toast.parentNode.removeChild(toast);
        }
      }, 260);
    }, duration);
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  /**
   * Python pywebview API çağrısını gerçekleştirir.
   */
  async function callAction(moduleId, action, params = {}) {
    if (!window.pywebview || !window.pywebview.api) {
      throw new Error("Python arka ucu hazır değil.");
    }
    try {
      return await window.pywebview.api.call_module_action(moduleId, action, params);
    } catch (err) {
      console.error(`Eylem hatası (${moduleId}.${action}):`, err);
      showToast(`Hata: ${err.message || err}`, "error");
      throw err;
    }
  }

  /**
   * Belirtilen sekme kimliği için DOM elemanlarını ve etiketleri döner.
   */
  function getTabElements(tabId) {
    return {
      list: dom.toolList,
      count: dom.toolsCount,
      container: dom.moduleContainer,
      mainContent: dom.mainContent,
      emptyText: "Yüklü araç bulunamadı.",
      loadingText: "Araç",
    };
  }

  /**
   * Sekmelerin sol menüsündeki modülleri çizer.
   */
  function renderToolList(targetTab = null) {
    const tabsToRender = targetTab ? [targetTab] : WORKSPACE_TABS;

    tabsToRender.forEach((tabId) => {
      const tabEls = getTabElements(tabId);
      const listEl = tabEls.list;
      const countEl = tabEls.count;
      const emptyText = tabEls.emptyText;
      const modules = AppState.modulesByTab[tabId] || [];

      if (!listEl) return;
      listEl.innerHTML = "";
      if (countEl) countEl.textContent = modules.length;

      if (modules.length === 0) {
        listEl.innerHTML = `
          <div style="padding: 16px; text-align: center; color: var(--text-muted); font-size: 12px;">
            ${emptyText}
          </div>
        `;
        return;
      }

      const activeModId = AppState.activeModuleId[tabId];

      modules.forEach((mod, idx) => {
        const isActive = mod.id === activeModId;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `tool-item ${isActive ? "active" : ""}`;
        btn.setAttribute("role", "tab");
        btn.setAttribute("id", `tab-${tabId}-${mod.id}`);
        btn.setAttribute("aria-controls", tabEls.mainContent ? tabEls.mainContent.id : "main-content");
        btn.setAttribute("aria-selected", isActive ? "true" : "false");
        btn.setAttribute("tabindex", isActive ? "0" : "-1");
        btn.setAttribute("data-id", mod.id);
        btn.setAttribute("data-tab", tabId);
        btn.setAttribute("data-index", idx);

        const iconHtml = mod.icon ? `<span class="tool-item-icon" aria-hidden="true">${mod.icon}</span>` : "";
        const modName = window.I18N ? window.I18N.getModuleName(mod) : mod.name;
        const modDesc = window.I18N ? window.I18N.getModuleDesc(mod) : (mod.description || "");
        btn.innerHTML = `
          ${iconHtml}
          <div class="tool-item-info">
            <span class="tool-item-name">${escapeHtml(modName)}</span>
            <span class="tool-item-desc">${escapeHtml(modDesc)}</span>
          </div>
        `;

        btn.addEventListener("click", () => {
          selectModule(mod.id, true, tabId);
        });

        listEl.appendChild(btn);
      });
    });
  }

  /**
   * Bir modülü etkinleştirir ve arayüzünü yükler.
   */
  async function selectModule(moduleId, focusContent = false, tabId = null) {
    if (!tabId) {
      tabId = "tools";
    }

    const tabEls = getTabElements(tabId);
    const listEl = tabEls.list;
    const containerEl = tabEls.container;

    if (!containerEl) return;

    if (AppState.activeModuleId[tabId] === moduleId && containerEl.querySelector(".module-view")) {
      if (focusContent) moveFocusToContent(tabId);
      return;
    }

    AppState.activeModuleId[tabId] = moduleId;

    // Menü aktif durumlarını güncelle
    if (listEl) {
      const tabs = listEl.querySelectorAll(".tool-item");
      tabs.forEach((tab) => {
        const isCur = tab.getAttribute("data-id") === moduleId;
        tab.classList.toggle("active", isCur);
        tab.setAttribute("aria-selected", isCur ? "true" : "false");
        tab.setAttribute("tabindex", isCur ? "0" : "-1");
        if (isCur && AppState.activeTabId === tabId) {
          tab.focus();
        }
      });
    }

    // Gösterge yükleme durumu
    containerEl.innerHTML = `
      <div class="loading-state">
        <div class="spinner" aria-hidden="true"></div>
        <p>${tabEls.loadingText} yükleniyor...</p>
      </div>
    `;

    try {
      const viewHtml = await window.pywebview.api.load_module_view(moduleId);
      containerEl.innerHTML = viewHtml;

      // view.html içindeki inline <script> etiketlerini çalıştır
      const scripts = containerEl.querySelectorAll("script");
      scripts.forEach((oldScript) => {
        const newScript = document.createElement("script");
        Array.from(oldScript.attributes).forEach((attr) => {
          newScript.setAttribute(attr.name, attr.value);
        });
        newScript.appendChild(document.createTextNode(oldScript.innerHTML));
        oldScript.parentNode.replaceChild(newScript, oldScript);
      });

      if (window.ModuleI18N) {
        window.ModuleI18N.translateModuleContainer(AppState.settings.language || "tr");
      }

      const currentMod = (AppState.modulesByTab[tabId] || []).find((m) => m.id === moduleId);
      const modName = currentMod ? currentMod.name : moduleId;
      announce(`${modName} yüklendi.`);

      // Kullanım sayısını arkada kaydet
      if (window.pywebview && window.pywebview.api && window.pywebview.api.record_usage) {
        window.pywebview.api.record_usage(moduleId).then(() => {
          if (!AppState.settings.usage_stats) AppState.settings.usage_stats = {};
          AppState.settings.usage_stats[moduleId] = (AppState.settings.usage_stats[moduleId] || 0) + 1;
          renderUsageStatsTable();
        });
      }

      if (focusContent) {
        setTimeout(() => moveFocusToContent(tabId), 80);
      }
    } catch (err) {
      containerEl.innerHTML = `
        <div style="padding: 32px; color: var(--status-danger);">
          <h3>${tabEls.loadingText} yüklenirken hata oluştu</h3>
          <p>${escapeHtml(err.message || String(err))}</p>
        </div>
      `;
      announce(`${tabEls.loadingText} yüklenirken hata oluştu.`);
    }
  }

  /**
   * Odağı sağ içerik panelindeki ilk odağa elverişli elemana taşır.
   */
  function moveFocusToContent(tabId = "tools") {
    const tabEls = getTabElements(typeof tabId === "string" ? tabId : "tools");
    const container = tabEls.container;
    const mainEl = tabEls.mainContent;
    if (!container) return;

    const focusable = container.querySelector(
      'input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled]), button:not([disabled]), canvas, [tabindex="0"]'
    );
    if (focusable) {
      focusable.focus();
    } else if (mainEl) {
      mainEl.focus();
    }
  }

  // ==========================================================================
  // Ayarlar Yönetimi ve Arayüz Senkronizasyonu
  // ==========================================================================

  /**
   * Ayarları Python backend'den çeker ve arayüzü günceller.
   */
  async function loadSettings() {
    if (!window.pywebview || !window.pywebview.api) return;

    try {
      const settings = await window.pywebview.api.get_settings();
      if (settings) {
        AppState.settings = settings;
        applyTheme(settings.theme || "dark");
        applyLanguage(settings.language || "tr");
        syncSettingsUI(settings);
      }
    } catch (err) {
      console.error("Ayarlar yüklenirken hata:", err);
    }
  }

  /**
   * Temayı arayüze uygular (data-theme="dark" | "light").
   */
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    AppState.settings.theme = theme;

    const isDark = theme === "dark";
    if (dom.cardThemeDark && dom.cardThemeLight) {
      dom.cardThemeDark.classList.toggle("active", isDark);
      dom.cardThemeDark.setAttribute("aria-checked", isDark ? "true" : "false");
      dom.cardThemeLight.classList.toggle("active", !isDark);
      dom.cardThemeLight.setAttribute("aria-checked", !isDark ? "true" : "false");
    }
  }

  /**
   * Temayı kaydeder.
   */
  async function saveTheme(theme) {
    applyTheme(theme);
    try {
      await window.pywebview.api.save_settings({ theme: theme });
      showToast(`Tema değiştirildi: ${theme === "dark" ? "Koyu Mod" : "Açık Mod"}`, "info");
      announce(`Tema ${theme === "dark" ? "koyu" : "açık"} olarak ayarlandı.`);
    } catch (err) {
      showToast("Tema kaydedilemedi: " + err, "error");
    }
  }

  function applyLanguage(lang) {
    const activeLang = window.I18N ? window.I18N.setLanguage(lang) : (lang || "tr");
    AppState.settings.language = activeLang;
    const langSelect = document.getElementById("language-select");
    if (langSelect) {
      langSelect.value = activeLang;
    }
    if (AppState.isReady) {
      renderToolList("tools");
      if (AppState.modulesByTab.tools.length === 0) {
        renderEmptyModulesState();
      } else if (window.ModuleI18N) {
        window.ModuleI18N.translateModuleContainer(activeLang);
      }
      if (storeCatalogLoaded) {
        loadStoreCatalog(false);
      }
    }
  }

  async function saveLanguage(lang) {
    applyLanguage(lang);
    try {
      await window.pywebview.api.save_settings({ language: lang });
      const langLabel = window.I18N?.LANGUAGES.find((l) => l.code === lang)?.label || lang;
      const msg = window.I18N ? window.I18N.t("toast.lang_changed", { lang: langLabel }) : `Dil: ${langLabel}`;
      showToast(msg, "info");
    } catch (err) {
      showToast("Dil kaydedilemedi: " + err, "error");
    }
  }

  /**
   * Ayarlar UI elemanlarını değerlerle senkronize eder.
   */
  function syncSettingsUI(settings) {
    // Tema
    applyTheme(settings.theme || "dark");

    // Sıralama radyo butonları
    const sortBy = settings.sort_by || "usage";
    dom.sortRadios.forEach((radio) => {
      radio.checked = radio.value === sortBy;
    });

    // Modül dizini inputu
    if (dom.modulesPathInput) {
      dom.modulesPathInput.value = settings.modules_dir || "modules";
    }

    // İstatistik tablosunu doldur
    renderUsageStatsTable();
  }

  /**
   * Kullanım istatistikleri tablosunu çizer.
   */
  function renderUsageStatsTable() {
    if (!dom.usageTableBody) return;
    dom.usageTableBody.innerHTML = "";

    const stats = AppState.settings.usage_stats || {};
    const modules = AppState.modules || [];

    if (modules.length === 0) {
      dom.usageTableBody.innerHTML = `<tr><td colspan="3" style="text-align: center; color: var(--text-muted);">Kayıtlı modül yok.</td></tr>`;
      return;
    }

    modules.forEach((mod) => {
      const count = stats[mod.id] || 0;
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(mod.name)}</strong></td>
        <td><code>${escapeHtml(mod.id)}</code></td>
        <td><span class="brand-badge">${count} kez</span></td>
      `;
      dom.usageTableBody.appendChild(tr);
    });
  }

  /**
   * Sıralama tercihini değiştirir ve modülleri yeniden sıralar.
   */
  async function changeSorting(sortBy) {
    try {
      AppState.settings.sort_by = sortBy;
      await window.pywebview.api.save_settings({ sort_by: sortBy });
      
      // Sıralı modülleri tekrar al
      const updatedModules = await window.pywebview.api.get_modules();
      AppState.modules = updatedModules || [];
      renderToolList();

      showToast("Modül sıralaması güncellendi.", "success");
      announce("Modül sıralaması güncellendi.");
    } catch (err) {
      showToast("Sıralama değiştirilemedi: " + err, "error");
    }
  }

  /**
   * Ayarlar modalını açar.
   */
  function openSettingsModal() {
    AppState.lastFocusedElement = document.activeElement;
    dom.settingsModal.removeAttribute("hidden");
    syncSettingsUI(AppState.settings);

    // İlk sekmeye odaklan
    const activeTabBtn = dom.settingsModal.querySelector(".settings-tab-btn.active") || dom.settingsModal.querySelector(".settings-tab-btn");
    if (activeTabBtn) activeTabBtn.focus();

    announce("Ayarlar penceresi açıldı.");
  }

  /**
   * Ayarlar modalını kapatır.
   */
  function closeSettingsModal() {
    dom.settingsModal.setAttribute("hidden", "true");
    if (AppState.lastFocusedElement) {
      AppState.lastFocusedElement.focus();
    } else {
      const activeTab = dom.toolList.querySelector(".tool-item.active");
      if (activeTab) activeTab.focus();
    }
    announce("Ayarlar penceresi kapatıldı.");
  }

  /**
   * Ayarlar sekmesi değiştirme.
   */
  function switchSettingsTab(targetPanelId) {
    dom.settingsTabBtns.forEach((btn) => {
      const isTarget = btn.getAttribute("data-target") === targetPanelId;
      btn.classList.toggle("active", isTarget);
      btn.setAttribute("aria-selected", isTarget ? "true" : "false");
    });

    dom.settingsPanels.forEach((panel) => {
      const isTarget = panel.id === targetPanelId;
      panel.classList.toggle("active", isTarget);
      if (isTarget) {
        panel.removeAttribute("hidden");
      } else {
        panel.setAttribute("hidden", "true");
      }
    });
  }

  /**
   * Yapıştırılan veya seçilen JSON metnini doğrular ve durum mesajını günceller.
   */
  function validateImportJson(text) {
    const trimmed = (text || "").trim();
    if (!trimmed) {
      dom.importStatusMsg.textContent = "JSON girişi bekleniyor...";
      dom.importStatusMsg.className = "import-status-msg";
      dom.btnApplyImportedJson.disabled = true;
      return null;
    }

    try {
      const parsed = JSON.parse(trimmed);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("JSON bir anahtar-değer nesnesi olmalıdır.");
      }

      // Algılanan ayarları özetle
      const keys = Object.keys(parsed);
      dom.importStatusMsg.textContent = `✓ Geçerli JSON Algılandı (${keys.length} ayar: ${keys.join(", ")})`;
      dom.importStatusMsg.className = "import-status-msg valid";
      dom.btnApplyImportedJson.disabled = false;
      return parsed;
    } catch (e) {
      dom.importStatusMsg.textContent = `✕ Geçersiz JSON: ${e.message}`;
      dom.importStatusMsg.className = "import-status-msg invalid";
      dom.btnApplyImportedJson.disabled = true;
      return null;
    }
  }

  /**
   * Ayarlar Etkinliklerini Başlatır.
   */
  function setupSettingsEvents() {
    // Açma / Kapatma
    dom.btnOpenSettings.addEventListener("click", openSettingsModal);
    dom.btnCloseSettings.addEventListener("click", closeSettingsModal);

    // Dışarıya tıklayınca kapatma
    dom.settingsModal.addEventListener("click", (e) => {
      if (e.target === dom.settingsModal) {
        closeSettingsModal();
      }
    });

    // Sekme Geçişleri
    dom.settingsTabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-target");
        switchSettingsTab(target);
        if (target === "panel-store" && !storeCatalogLoaded) {
          loadStoreCatalog(false);
        }
      });
    });

    // Sol menüdeki Modül Yükle butonu
    const btnOpenStore = document.getElementById("btn-open-store");
    if (btnOpenStore) {
      btnOpenStore.addEventListener("click", openModuleStore);
    }

    const btnStoreRefresh = document.getElementById("btn-store-refresh");
    if (btnStoreRefresh) {
      btnStoreRefresh.addEventListener("click", () => loadStoreCatalog(true));
    }

    const btnStoreInstallAll = document.getElementById("btn-store-install-all");
    if (btnStoreInstallAll) {
      btnStoreInstallAll.addEventListener("click", () => installAllStoreModules());
    }

    const langSelect = document.getElementById("language-select");
    if (langSelect) {
      langSelect.addEventListener("change", (e) => saveLanguage(e.target.value));
    }

    const chkStartup = document.getElementById("chk-windows-startup");
    if (chkStartup) {
      chkStartup.addEventListener("change", async (e) => {
        if (!window.pywebview?.api?.set_startup_enabled) return;
        const enabled = Boolean(e.target.checked);
        try {
          const res = await window.pywebview.api.set_startup_enabled(enabled);
          if (res && res.success) {
            showToast(enabled ? "Windows başlangıcına eklendi." : "Windows başlangıcından kaldırıldı.", "info");
          } else {
            e.target.checked = !enabled;
            showToast(res?.error || "Başlangıç ayarı değiştirilemedi.", "error");
          }
        } catch (err) {
          e.target.checked = !enabled;
          showToast("Başlangıç ayarı hatası: " + err, "error");
        }
      });
    }

    // Tema Kartları
    dom.cardThemeDark.addEventListener("click", () => saveTheme("dark"));
    dom.cardThemeDark.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        saveTheme("dark");
      }
    });

    dom.cardThemeLight.addEventListener("click", () => saveTheme("light"));
    dom.cardThemeLight.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        saveTheme("light");
      }
    });

    // Sıralama Radyo Değişimi
    dom.sortRadios.forEach((radio) => {
      radio.addEventListener("change", () => {
        if (radio.checked) {
          changeSorting(radio.value);
        }
      });
    });

    // İstatistikleri Sıfırla
    dom.btnResetStats.addEventListener("click", async () => {
      if (!confirm("Tüm araç kullanım sayılarını sıfırlamak istediğinize emin misiniz?")) return;
      try {
        const res = await window.pywebview.api.reset_usage_stats();
        if (res.success) {
          AppState.settings.usage_stats = {};
          if (res.modules) AppState.modules = res.modules;
          renderUsageStatsTable();
          renderToolList();
          showToast("Kullanım istatistikleri sıfırlandı.", "info");
        }
      } catch (err) {
        showToast("Sıfırlama hatası: " + err, "error");
      }
    });

    // Modül Dizin Yolu Kaydet
    dom.btnSaveModulesPath.addEventListener("click", async () => {
      const newPath = (dom.modulesPathInput.value || "").trim();
      if (!newPath) {
        showToast("Lütfen bir modül dizin yolu girin!", "warning");
        return;
      }
      try {
        const res = await window.pywebview.api.save_settings({ modules_dir: newPath });
        if (res.success) {
          AppState.settings.modules_dir = newPath;
          const reloaded = await window.pywebview.api.reload_modules();
          AppState.modules = reloaded || [];
          renderToolList();
          if (AppState.modules.length > 0) {
            selectModule(AppState.modules[0].id, false);
          }
          showToast(`Modül dizini güncellendi (${AppState.modules.length} modül bulundu).`, "success");
        }
      } catch (err) {
        showToast("Dizin güncellenirken hata: " + err, "error");
      }
    });

    // Dizin Gözat (Klasör Seçici)
    dom.btnBrowseModules.addEventListener("click", async () => {
      try {
        const folder = await window.pywebview.api.select_modules_directory();
        if (folder) {
          dom.modulesPathInput.value = folder;
          showToast("Klasör seçildi, 'Kaydet & Yenile' ile uygulayın.", "info");
        }
      } catch (err) {
        showToast("Klasör penceresi açılamadı: " + err, "error");
      }
    });

    // JSON Dışa Aktar
    dom.btnExportSettings.addEventListener("click", async () => {
      try {
        const jsonStr = await window.pywebview.api.export_settings_json();
        await navigator.clipboard.writeText(jsonStr);
        showToast("Mevcut ayarlar JSON olarak panoya kopyalandı!", "success");
        announce("Ayarlar JSON olarak kopyalandı");
      } catch (err) {
        showToast("Ayarlar dışa aktarılamadı: " + err, "error");
      }
    });

    // JSON İçe Aktar: Dosya Seçimi
    dom.importFileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (!file) return;

      dom.selectedFileName.textContent = file.name;
      const reader = new FileReader();
      reader.onload = (ev) => {
        const content = ev.target.result;
        dom.importJsonTextarea.value = content;
        validateImportJson(content);
        showToast("Dosya okundu ve otomatik algılandı.", "info");
      };
      reader.readAsText(file);
    });

    // JSON İçe Aktar: Metin Yapıştırma / Yazma
    dom.importJsonTextarea.addEventListener("input", (e) => {
      validateImportJson(e.target.value);
    });

    // JSON İçe Aktar: Uygula
    dom.btnApplyImportedJson.addEventListener("click", async () => {
      const content = dom.importJsonTextarea.value;
      const parsed = validateImportJson(content);
      if (!parsed) {
        showToast("Lütfen önce geçerli bir JSON girin!", "warning");
        return;
      }

      try {
        const res = await window.pywebview.api.import_settings_json(content);
        if (res.success) {
          AppState.settings = res.settings;
          if (res.modules) {
            AppState.modules = res.modules;
            renderToolList();
          }
          syncSettingsUI(res.settings);
          showToast("Yeni ayarlar başarıyla içe aktarıldı ve uygulandı!", "success");
          announce("Yeni ayarlar içe aktarıldı.");
        } else {
          showToast(`İçe aktarma hatası: ${res.error}`, "error");
        }
      } catch (err) {
        showToast(`İçe aktarma hatası: ${err}`, "error");
      }
    });

    // Güncellemeleri Denetle & Uygula
    const btnCheckUpdates = document.getElementById("btn-check-updates");
    const btnApplyUpdate = document.getElementById("btn-apply-update");
    if (btnCheckUpdates) {
      btnCheckUpdates.addEventListener("click", () => checkForUpdates(false));
    }
    if (btnApplyUpdate) {
      btnApplyUpdate.addEventListener("click", () => applyUpdate());
    }
  }

  let pendingUpdateDownloadUrl = null;

  async function syncAppInfo() {
    if (!window.pywebview?.api?.get_app_info) return;
    try {
      const info = await window.pywebview.api.get_app_info();
      const verText = "v" + (info.version || "1.0.0");
      const badge = document.getElementById("app-version-badge");
      const curVer = document.getElementById("update-current-version");
      if (badge) badge.textContent = verText;
      if (curVer) curVer.textContent = verText;

      if (window.pywebview?.api?.get_startup_enabled) {
        const st = await window.pywebview.api.get_startup_enabled();
        const chk = document.getElementById("chk-windows-startup");
        if (chk) chk.checked = Boolean(st?.enabled);
      }
    } catch (e) {
      console.warn("Sürüm bilgisi alınamadı:", e);
    }
  }

  async function checkForUpdates(silent = false) {
    if (!window.pywebview?.api?.check_for_updates) return;
    const btnCheck = document.getElementById("btn-check-updates");
    const statusDesc = document.getElementById("update-status-desc");
    const notesBox = document.getElementById("update-notes-box");
    const latestLabel = document.getElementById("update-latest-label");
    const assetSizeEl = document.getElementById("update-asset-size");
    const notesBody = document.getElementById("update-notes-body");
    const btnApply = document.getElementById("btn-apply-update");
    const linkRelease = document.getElementById("link-release-page");

    if (btnCheck && !silent) {
      btnCheck.disabled = true;
      btnCheck.textContent = "Kontrol ediliyor...";
    }
    if (statusDesc && !silent) {
      statusDesc.textContent = "GitHub üzerinden son sürüm kontrol ediliyor...";
    }

    try {
      const res = await window.pywebview.api.check_for_updates();
      if (!res || !res.success) {
        if (!silent) {
          const errMsg = res?.error || "Güncelleme kontrolü başarısız.";
          if (statusDesc) statusDesc.textContent = errMsg;
          showToast(errMsg, "error");
        }
        return;
      }

      if (res.no_release) {
        if (!silent) {
          if (statusDesc) statusDesc.textContent = res.message || "Henüz yayınlanmış bir sürüm yok.";
          if (notesBox) notesBox.style.display = "none";
          showToast("Henüz GitHub'da yayınlanmış bir sürüm bulunmuyor.", "info");
        }
        return;
      }

      if (res.update_available) {
        pendingUpdateDownloadUrl = res.download_url || null;
        if (statusDesc) {
          statusDesc.textContent = `Yeni bir sürüm mevcut: v${res.latest_version}`;
        }
        if (notesBox) notesBox.style.display = "block";
        if (latestLabel) latestLabel.textContent = `Sürüm v${res.latest_version}`;
        if (assetSizeEl) {
          const mb = res.asset_size ? (res.asset_size / (1024 * 1024)).toFixed(1) + " MB" : "";
          assetSizeEl.textContent = res.asset_name ? `${res.asset_name}${mb ? " (" + mb + ")" : ""}` : "";
        }
        if (notesBody) {
          notesBody.textContent = res.release_notes || "Bu sürüm için açıklama eklenmemiş.";
        }
        if (btnApply) {
          btnApply.style.display = res.download_url ? "inline-flex" : "none";
        }
        if (linkRelease && res.html_url) {
          linkRelease.href = res.html_url;
          linkRelease.style.display = "inline-flex";
        }
        showToast(`Yeni güncelleme mevcut: v${res.latest_version}`, "info", 5000);
      } else {
        pendingUpdateDownloadUrl = null;
        if (notesBox) notesBox.style.display = "none";
        if (statusDesc) {
          statusDesc.textContent = `Uygulamanız güncel (v${res.current_version}).`;
        }
        if (!silent) {
          showToast("Uygulamanız zaten en güncel sürümde.", "success");
        }
      }
    } catch (err) {
      if (!silent) {
        if (statusDesc) statusDesc.textContent = "Kontrol sırasında hata oluştu.";
        showToast("Güncelleme kontrolü hatası: " + err, "error");
      }
    } finally {
      if (btnCheck && !silent) {
        btnCheck.disabled = false;
        btnCheck.textContent = "Güncellemeleri Denetle";
      }
    }
  }

  async function applyUpdate() {
    if (!pendingUpdateDownloadUrl || !window.pywebview?.api?.download_and_apply_update) {
      showToast("İndirilebilir .exe dosyası bulunamadı.", "warning");
      return;
    }
    const btnApply = document.getElementById("btn-apply-update");
    const statusDesc = document.getElementById("update-status-desc");
    if (btnApply) {
      btnApply.disabled = true;
      btnApply.textContent = "İndiriliyor ve uygulanıyor...";
    }
    if (statusDesc) {
      statusDesc.textContent = "Yeni sürüm indiriliyor, lütfen bekleyin...";
    }

    try {
      const res = await window.pywebview.api.download_and_apply_update(pendingUpdateDownloadUrl);
      if (res && res.success) {
        showToast("Güncelleme indirildi! Uygulama yeniden başlatılıyor...", "success", 5000);
        if (statusDesc) statusDesc.textContent = "Uygulama yeniden başlatılıyor...";
      } else {
        const errMsg = res?.error || "Güncelleme uygulanamadı.";
        showToast(errMsg, "error", 5000);
        if (statusDesc) statusDesc.textContent = errMsg;
        if (btnApply) {
          btnApply.disabled = false;
          btnApply.textContent = "Güncelle ve Yeniden Başlat";
        }
      }
    } catch (err) {
      showToast("Güncelleme hatası: " + err, "error");
      if (btnApply) {
        btnApply.disabled = false;
        btnApply.textContent = "Güncelle ve Yeniden Başlat";
      }
    }
  }

  let storeCatalogLoaded = false;

  function openModuleStore() {
    openSettingsModal();
    switchSettingsTab("panel-store");
    if (!storeCatalogLoaded) {
      loadStoreCatalog(false);
    }
  }

  function renderEmptyModulesState() {
    const container = document.getElementById("module-container");
    if (!container) return;
    const trFn = window.I18N ? window.I18N.t : (k) => k;
    container.innerHTML = `
      <div class="empty-modules-state">
        <h2>${escapeHtml(trFn("empty.title"))}</h2>
        <p>${escapeHtml(trFn("empty.desc"))}</p>
        <button type="button" class="btn btn-primary" id="btn-empty-open-store">
          ${escapeHtml(trFn("empty.btn"))}
        </button>
      </div>
    `;
    const btn = document.getElementById("btn-empty-open-store");
    if (btn) btn.addEventListener("click", openModuleStore);
  }

  function applyUpdatedModulesList(modules) {
    AppState.modulesByTab.tools = modules || [];
    renderToolList("tools");
    if (AppState.modulesByTab.tools.length > 0) {
      const currentId = AppState.activeModuleId.tools;
      const stillExists = AppState.modulesByTab.tools.some((m) => m.id === currentId);
      if (!stillExists) {
        selectModule(AppState.modulesByTab.tools[0].id, false, "tools");
      }
    } else {
      AppState.activeModuleId.tools = null;
      renderEmptyModulesState();
    }
  }

  async function loadStoreCatalog(forceRefresh = false) {
    if (!window.pywebview?.api?.get_store_catalog) return;
    const statusLine = document.getElementById("store-status-line");
    const listEl = document.getElementById("store-catalog-list");
    const btnRefresh = document.getElementById("btn-store-refresh");

    if (statusLine) statusLine.textContent = "GitHub üzerinden modül kataloğu alınıyor...";
    if (btnRefresh) btnRefresh.disabled = true;

    try {
      const res = await window.pywebview.api.get_store_catalog(forceRefresh);
      if (!res || !res.success) {
        const msg = res?.error || "Modül listesi alınamadı.";
        if (statusLine) statusLine.textContent = msg;
        showToast(msg, "error");
        return;
      }
      storeCatalogLoaded = true;
      const catalog = res.catalog || [];
      if (statusLine) statusLine.textContent = `${catalog.length} modül listelendi.`;
      renderStoreCatalog(catalog);
    } catch (err) {
      if (statusLine) statusLine.textContent = "Katalog yüklenirken hata oluştu.";
      showToast("Katalog hatası: " + err, "error");
    } finally {
      if (btnRefresh) btnRefresh.disabled = false;
    }
  }

  function renderStoreCatalog(catalog) {
    const listEl = document.getElementById("store-catalog-list");
    if (!listEl) return;
    listEl.innerHTML = "";
    const trFn = window.I18N ? window.I18N.t : (k) => k;

    catalog.forEach((item) => {
      const card = document.createElement("div");
      card.className = "store-card";

      const info = document.createElement("div");
      info.className = "store-card-info";

      const titleRow = document.createElement("div");
      titleRow.className = "store-card-title-row";
      const titleText = document.createElement("span");
      titleText.textContent = window.I18N ? window.I18N.getModuleName(item) : item.name;
      titleRow.appendChild(titleText);

      if (item.installed) {
        const instBadge = document.createElement("span");
        instBadge.className = "store-dep-badge ready";
        instBadge.textContent = trFn("store.installed");
        titleRow.appendChild(instBadge);
      }

      if (item.languages && item.languages.length > 0) {
        const langBadge = document.createElement("span");
        langBadge.className = "store-lang-badge";
        langBadge.textContent = item.languages.map((l) => l.toUpperCase()).join(" · ");
        titleRow.appendChild(langBadge);
      }

      const desc = document.createElement("p");
      desc.className = "store-card-desc";
      desc.textContent = window.I18N ? window.I18N.getModuleDesc(item) : (item.description || "");

      info.appendChild(titleRow);
      info.appendChild(desc);

      if (item.deps && item.deps.length > 0) {
        const depsRow = document.createElement("div");
        depsRow.className = "store-deps-row";
        item.deps.forEach((dep) => {
          const badge = document.createElement("span");
          badge.className = "store-dep-badge" + (dep.installed ? " ready" : "");
          badge.textContent = dep.installed ? `${dep.label} ✓` : trFn("store.auto_dep", { label: dep.label });
          depsRow.appendChild(badge);
        });
        info.appendChild(depsRow);
      }

      const actions = document.createElement("div");
      actions.className = "store-card-actions";

      const actionBtn = document.createElement("button");
      actionBtn.type = "button";
      actionBtn.className = item.installed ? "btn btn-sm btn-secondary" : "btn btn-sm btn-primary";
      actionBtn.textContent = item.installed ? trFn("store.update") : trFn("store.install");
      actionBtn.addEventListener("click", () => installStoreModule(item.id, actionBtn));
      actions.appendChild(actionBtn);

      if (item.installed) {
        const removeBtn = document.createElement("button");
        removeBtn.type = "button";
        removeBtn.className = "btn btn-sm btn-secondary";
        removeBtn.textContent = trFn("store.remove");
        removeBtn.addEventListener("click", () => uninstallStoreModule(item.id, removeBtn));
        actions.appendChild(removeBtn);
      }

      card.appendChild(info);
      card.appendChild(actions);
      listEl.appendChild(card);
    });
  }

  let storeProgressTimer = null;

  function startStoreProgressPolling() {
    const wrap = document.getElementById("store-progress-wrap");
    const stageEl = document.getElementById("store-progress-stage");
    const statsEl = document.getElementById("store-progress-stats");
    const fillEl = document.getElementById("store-progress-fill");
    const barEl = document.getElementById("store-progress-bar");
    if (wrap) wrap.style.display = "block";
    if (stageEl) stageEl.textContent = "Hazırlanıyor...";
    if (statsEl) statsEl.textContent = "0%";
    if (fillEl) fillEl.style.width = "0%";

    stopStoreProgressPolling(false);
    storeProgressTimer = setInterval(async () => {
      if (!window.pywebview?.api?.get_store_progress) return;
      try {
        const p = await window.pywebview.api.get_store_progress();
        if (!p || !p.active) return;
        if (stageEl && p.stage) stageEl.textContent = p.stage;

        const pct = typeof p.percent === "number" ? p.percent : 0;
        const speedStr = p.speed_mbps > 0 ? ` • ${p.speed_mbps.toFixed(1)} MB/s` : "";
        const sizeStr = p.total_mb > 0
          ? ` (${p.downloaded_mb.toFixed(1)} / ${p.total_mb.toFixed(1)} MB)`
          : (p.downloaded_mb > 0 ? ` (${p.downloaded_mb.toFixed(1)} MB)` : "");

        if (pct >= 0) {
          if (fillEl) fillEl.style.width = `${pct}%`;
          if (barEl) barEl.setAttribute("aria-valuenow", String(pct));
          if (statsEl) statsEl.textContent = `${pct}%${sizeStr}${speedStr}`;
        } else {
          if (fillEl) fillEl.style.width = "100%";
          if (statsEl) statsEl.textContent = `${sizeStr.trim() || "..."}${speedStr}`;
        }
      } catch (_) {}
    }, 250);
  }

  function stopStoreProgressPolling(hideWrap = true) {
    if (storeProgressTimer) {
      clearInterval(storeProgressTimer);
      storeProgressTimer = null;
    }
    if (hideWrap) {
      const wrap = document.getElementById("store-progress-wrap");
      if (wrap) wrap.style.display = "none";
    }
  }

  async function installStoreModule(moduleId, btn) {
    if (!window.pywebview?.api?.install_store_module) return;
    const statusLine = document.getElementById("store-status-line");
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = window.I18N ? window.I18N.t("store.installing") : "Kuruluyor...";
    if (statusLine) statusLine.textContent = `'${moduleId}' ve gerekli araçlar indiriliyor, lütfen bekleyin...`;
    startStoreProgressPolling();

    try {
      const res = await window.pywebview.api.install_store_module(moduleId);
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        showToast(`'${moduleId}' başarıyla kuruldu!`, "success");
        await loadStoreCatalog(false);
      } else {
        const msg = res?.error || "Modül kurulamadı.";
        if (statusLine) statusLine.textContent = msg;
        showToast(msg, "error", 5000);
        btn.disabled = false;
        btn.textContent = origText;
      }
    } catch (err) {
      showToast("Kurulum hatası: " + err, "error");
      btn.disabled = false;
      btn.textContent = origText;
    } finally {
      stopStoreProgressPolling(true);
    }
  }

  async function installAllStoreModules() {
    if (!window.pywebview?.api?.install_all_store_modules) return;
    const btnAll = document.getElementById("btn-store-install-all");
    const statusLine = document.getElementById("store-status-line");
    if (btnAll) {
      btnAll.disabled = true;
      btnAll.textContent = window.I18N ? window.I18N.t("store.installing") : "Kuruluyor...";
    }
    if (statusLine) statusLine.textContent = "Tüm modüller ve harici araçlar (FFmpeg, yt-dlp, Pandoc) indiriliyor, bu işlem birkaç dakika sürebilir...";
    startStoreProgressPolling();

    try {
      const res = await window.pywebview.api.install_all_store_modules();
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        showToast("Tüm modüller ve araçlar başarıyla kuruldu!", "success", 5000);
        await loadStoreCatalog(false);
      } else {
        const msg = res?.error || "Toplu kurulum başarısız.";
        if (statusLine) statusLine.textContent = msg;
        showToast(msg, "error", 5000);
      }
    } catch (err) {
      showToast("Toplu kurulum hatası: " + err, "error");
    } finally {
      stopStoreProgressPolling(true);
      if (btnAll) {
        btnAll.disabled = false;
        btnAll.textContent = window.I18N ? window.I18N.t("store.install_all") : "Tüm Modülleri & Araçları Kur";
      }
    }
  }

  async function checkAndRunPendingInstalls() {
    if (!window.pywebview?.api?.get_pending_installs) return;
    try {
      const pending = await window.pywebview.api.get_pending_installs();
      if (!pending || pending.length === 0) return;

      openModuleStore();
      const statusLine = document.getElementById("store-status-line");
      if (statusLine) {
        statusLine.textContent = `Kurulumda seçilen ${pending.length} modül ve gerekli araçlar indiriliyor...`;
      }
      startStoreProgressPolling();
      const res = await window.pywebview.api.install_pending_modules();
      stopStoreProgressPolling(true);
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        showToast(`${(res.installed || []).length} modül kuruldu!`, "success", 5000);
        await loadStoreCatalog(false);
      } else {
        showToast(res?.error || "Seçili modüller kurulamadı.", "error", 5000);
      }
    } catch (err) {
      stopStoreProgressPolling(true);
      console.warn("Pending install hatası:", err);
    }
  }

  async function uninstallStoreModule(moduleId, btn) {
    if (!window.pywebview?.api?.uninstall_store_module) return;
    btn.disabled = true;
    btn.textContent = "Kaldırılıyor...";
    try {
      const res = await window.pywebview.api.uninstall_store_module(moduleId);
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        showToast(`'${moduleId}' kaldırıldı.`, "info");
        await loadStoreCatalog(false);
      } else {
        showToast(res?.error || "Modül kaldırılamadı.", "error");
        btn.disabled = false;
        btn.textContent = "Kaldır";
      }
    } catch (err) {
      showToast("Kaldırma hatası: " + err, "error");
      btn.disabled = false;
      btn.textContent = "Kaldır";
    }
  }

  /**
   * Google Chrome Tarzı Sekmeler Arasında Geçiş Yapar.
   */
  function switchTab(tabId) {
    if (!WORKSPACE_TABS.includes(tabId)) return;

    AppState.activeTabId = tabId;

    // Sekme butonlarını güncelle
    document.querySelectorAll(".chrome-tab").forEach((tab) => {
      const isTarget = tab.getAttribute("data-tab") === tabId;
      tab.classList.toggle("active", isTarget);
      tab.setAttribute("aria-selected", isTarget ? "true" : "false");
    });

    // Sekme sayfalarını güncelle
    document.querySelectorAll(".tab-page").forEach((page) => {
      const pageId = page.getAttribute("id");
      if (pageId === `page-${tabId}`) {
        page.removeAttribute("hidden");
        page.classList.add("active");
      } else {
        page.setAttribute("hidden", "");
        page.classList.remove("active");
      }
    });

    announce("Araçlar sayfasına geçildi");

    // İlgili sekmenin seçili modülü yoksa ilk modülünü seç
    const activeMod = AppState.activeModuleId[tabId];
    const tabModules = AppState.modulesByTab[tabId] || [];
    if (!activeMod && tabModules.length > 0) {
      selectModule(tabModules[0].id, false, tabId);
    }

    // Aktif sekmenin menüsüne odaklan
    const currentListEl = getTabElements(tabId).list;
    if (currentListEl) {
      const activeItem = currentListEl.querySelector('.tool-item.active, [aria-selected="true"]') || currentListEl.querySelector(".tool-item");
      if (activeItem && document.activeElement && document.activeElement.tagName === "BODY") {
        activeItem.focus();
      }
    }
  }

  /**
   * Sekmelerin Tıklama Olaylarını Başlatır.
   */
  function setupWorkspaceTabs() {
    if (dom.tabBtnTools) {
      dom.tabBtnTools.addEventListener("click", () => switchTab("tools"));
    }
  }

  /**
   * Klavye Navigasyon Sistemi
   */
  function setupKeyboardNavigation() {
    function bindListNavigation(listEl, tabId) {
      if (!listEl) return;

      listEl.addEventListener("keydown", (e) => {
        const items = Array.from(listEl.querySelectorAll(".tool-item"));
        if (items.length === 0) return;

        const currentActiveIndex = items.findIndex((item) => item === document.activeElement);
        let nextIndex = currentActiveIndex;

        switch (e.key) {
          case "ArrowDown":
            e.preventDefault();
            nextIndex = currentActiveIndex + 1;
            if (nextIndex >= items.length) nextIndex = 0;
            items[nextIndex].focus();
            break;

          case "ArrowUp":
            e.preventDefault();
            nextIndex = currentActiveIndex - 1;
            if (nextIndex < 0) nextIndex = items.length - 1;
            items[nextIndex].focus();
            break;

          case "Home":
            e.preventDefault();
            items[0].focus();
            break;

          case "End":
            e.preventDefault();
            items[items.length - 1].focus();
            break;

          case "Enter":
          case " ":
            e.preventDefault();
            if (document.activeElement && document.activeElement.classList.contains("tool-item")) {
              const modId = document.activeElement.getAttribute("data-id");
              selectModule(modId, true, tabId);
            }
            break;
        }
      });
    }

    bindListNavigation(dom.toolList, "tools");

    // Global Kısayollar
    window.addEventListener("keydown", (e) => {
      // Ctrl + 1: 1. Sekme (Araçlar)
      if ((e.ctrlKey || e.metaKey) && (e.key === "1" || e.code === "Digit1")) {
        e.preventDefault();
        switchTab("tools");
        return;
      }

      // Ctrl + , (Virgül) ile Ayarları Aç / Kapat (Discord kısayolu)
      if ((e.ctrlKey || e.metaKey) && e.key === ",") {
        e.preventDefault();
        if (dom.settingsModal.hasAttribute("hidden")) {
          openSettingsModal();
        } else {
          closeSettingsModal();
        }
        return;
      }

      // Ctrl + K veya Ctrl + M ile doğrudan aktif menüye odaklan
      if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K" || e.key === "m" || e.key === "M")) {
        e.preventDefault();
        if (!dom.settingsModal.hasAttribute("hidden")) {
          closeSettingsModal();
        }
        const currentListEl = getTabElements(AppState.activeTabId).list;
        if (currentListEl) {
          const activeTab = currentListEl.querySelector('.tool-item.active, [aria-selected="true"]') || currentListEl.querySelector(".tool-item");
          if (activeTab) {
            activeTab.focus();
            announce("Menüye odaklanıldı");
          }
        }
        return;
      }

      // Escape tuşu ile modalı kapat veya menüye dön
      if (e.key === "Escape") {
        if (!dom.settingsModal.hasAttribute("hidden")) {
          e.preventDefault();
          closeSettingsModal();
          return;
        }
        const currentListEl = getTabElements(AppState.activeTabId).list;
        if (currentListEl) {
          const activeTab = currentListEl.querySelector('.tool-item.active, [aria-selected="true"]');
          if (activeTab) {
            activeTab.focus();
            announce("Menüye geri dönüldü");
          }
        }
      }

      // Ctrl + V: Dosya Yüklemeli Araçlar İçin Doğrudan Panodan Yapıştırma
      if ((e.ctrlKey || e.metaKey) && (e.key === "v" || e.key === "V")) {
        const activeId = AppState.activeModuleId[AppState.activeTabId];
        const isSettingsOpen = !dom.settingsModal.hasAttribute("hidden");
        const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : "";
        const isEditable = activeTag === "input" || activeTag === "textarea" || (document.activeElement && document.activeElement.isContentEditable);

        // Ayarlar açıkken veya metin kutusunda yazı yazılırken varsayılan metin yapıştırmaya izin ver
        if (isSettingsOpen || isEditable) {
          return;
        }

        if (FILE_UPLOAD_MODULES.includes(activeId)) {
          e.preventDefault();
          window.dispatchEvent(new CustomEvent("module-paste", { detail: { moduleId: activeId } }));
          return;
        }
      }
    });
  }

  /**
   * Uygulama Başlangıcı
   */
  async function initializeApp() {
    setupWorkspaceTabs();
    setupKeyboardNavigation();
    setupSettingsEvents();

    // pywebview API hazır olmasını bekle
    const checkApiReady = async () => {
      if (window.pywebview && window.pywebview.api) {
        try {
          // Ayarları yükle ve temayı uygula
          await loadSettings();
          await syncAppInfo();

          // Araç modüllerini çek
          const toolsMods = await window.pywebview.api.get_modules("tools");

          AppState.modulesByTab.tools = toolsMods || [];
          AppState.isReady = true;

          // Menüyü oluştur
          renderToolList("tools");

          // İlk modülü otomatik seç veya boş durum ekranını göster
          if (AppState.modulesByTab.tools.length > 0) {
            selectModule(AppState.modulesByTab.tools[0].id, false, "tools");
          } else {
            renderEmptyModulesState();
          }

          announce(`${AppState.modulesByTab.tools.length} adet araç başarıyla yüklendi.`);
          setTimeout(() => checkForUpdates(true), 2000);
          setTimeout(() => checkAndRunPendingInstalls(), 400);
        } catch (err) {
          console.error("Modüller alınırken hata:", err);
          showToast("Modül listesi alınamadı: " + err, "error");
        }
      } else {
        setTimeout(checkApiReady, 100);
      }
    };

    if (window.pywebview) {
      checkApiReady();
    } else {
      window.addEventListener("pywebviewready", checkApiReady);
      setTimeout(checkApiReady, 500);
    }
  }

  // Global App nesnesini dışa aktar
  window.App = {
    callAction: callAction,
    selectModule: selectModule,
    switchTab: switchTab,
    getActiveTabId: () => AppState.activeTabId,
    showToast: showToast,
    announce: announce,
    openSettings: openSettingsModal,
    closeSettings: closeSettingsModal,
    t: (key, params) => (window.I18N ? window.I18N.t(key, params) : key),
    getLanguage: () => (window.I18N ? window.I18N.getLanguage() : "tr"),
    getActiveModuleId: (tabId = null) => AppState.activeModuleId[tabId || AppState.activeTabId],
    pasteClipboard: () => {
      const activeId = AppState.activeModuleId[AppState.activeTabId];
      if (activeId && FILE_UPLOAD_MODULES.includes(activeId)) {
        window.dispatchEvent(new CustomEvent("module-paste", { detail: { moduleId: activeId } }));
      }
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeApp);
  } else {
    initializeApp();
  }
})();
