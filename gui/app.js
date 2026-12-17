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
      pinned_modules: [],
    },
    moduleUpdates: {},
    storeCatalog: [],
    storeFilter: "all",
    contextMenu: {
      moduleId: null,
      triggerEl: null,
      menuBtnEl: null,
    },
    confirmState: {
      onConfirm: null,
      returnFocusEl: null,
    },
    isReady: false,
    lastFocusedElement: null,
  };

  function tr(key, params = {}) {
    return window.I18N ? window.I18N.t(key, params) : key;
  }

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
      const hasPinned = modules.some((m) => Boolean(m.pinned));
      const hasUnpinned = modules.some((m) => !m.pinned);
      let dividerInserted = false;

      modules.forEach((mod, idx) => {
        if (hasPinned && hasUnpinned && !mod.pinned && !dividerInserted) {
          const divider = document.createElement("div");
          divider.className = "tool-pinned-divider";
          divider.setAttribute("aria-hidden", "true");
          listEl.appendChild(divider);
          dividerInserted = true;
        }

        const isActive = mod.id === activeModId;
        const isPinned = Boolean(mod.pinned);
        const updateInfo = AppState.moduleUpdates[mod.id];
        const hasUpdate = Boolean(updateInfo && updateInfo.update_available);

        const row = document.createElement("div");
        row.className = `tool-item-row ${isActive ? "active" : ""}`;
        row.setAttribute("data-id", mod.id);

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
        const pinBadgeHtml = isPinned
          ? `<span class="tool-item-pin-badge" title="${escapeHtml(tr("sidebar.pinned"))}" aria-hidden="true">📌</span>`
          : "";
        const updateTooltip = hasUpdate
          ? tr("sidebar.update_tooltip", {
              local: updateInfo.local_version || mod.version || "1.0.0",
              remote: updateInfo.remote_version || "",
            })
          : "";
        const updateBadgeHtml = hasUpdate
          ? `<span class="tool-item-update-badge" title="${escapeHtml(updateTooltip)}" aria-hidden="true">↑ ${escapeHtml(tr("sidebar.update_badge"))}</span>`
          : "";

        const ariaParts = [modName];
        if (isPinned) ariaParts.push(tr("sidebar.pinned"));
        if (hasUpdate) ariaParts.push(updateTooltip);
        btn.setAttribute("aria-label", ariaParts.join(" — "));

        btn.innerHTML = `
          ${iconHtml}
          <div class="tool-item-info">
            <div class="tool-item-name-row">
              <span class="tool-item-name">${escapeHtml(modName)}</span>
              ${pinBadgeHtml}
              ${updateBadgeHtml}
            </div>
            <span class="tool-item-desc">${escapeHtml(modDesc)}</span>
          </div>
        `;

        btn.addEventListener("click", () => {
          selectModule(mod.id, true, tabId);
        });

        const menuBtn = document.createElement("button");
        menuBtn.type = "button";
        menuBtn.className = "tool-item-menu-btn";
        menuBtn.setAttribute("aria-haspopup", "menu");
        menuBtn.setAttribute("aria-expanded", "false");
        const moreLabel = tr("ctx.more_actions", { name: modName });
        menuBtn.setAttribute("aria-label", moreLabel);
        menuBtn.setAttribute("title", moreLabel);
        menuBtn.textContent = "⋮";
        menuBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          openModuleContextMenu(mod.id, {
            anchorEl: menuBtn,
            triggerEl: menuBtn,
            menuBtnEl: menuBtn,
          });
        });

        row.addEventListener("contextmenu", (e) => {
          e.preventDefault();
          openModuleContextMenu(mod.id, {
            x: e.clientX,
            y: e.clientY,
            triggerEl: btn,
            menuBtnEl: menuBtn,
          });
        });

        row.appendChild(btn);
        row.appendChild(menuBtn);
        listEl.appendChild(row);
      });
    });
  }

  /**
   * Bir modülü etkinleştirir ve arayüzünü yükler.
   */
  async function selectModule(moduleId, focusContent = false, tabId = null, forceReload = false) {
    if (!tabId) {
      tabId = "tools";
    }

    const tabEls = getTabElements(tabId);
    const listEl = tabEls.list;
    const containerEl = tabEls.container;

    if (!containerEl) return;

    if (!forceReload && AppState.activeModuleId[tabId] === moduleId && containerEl.querySelector(".module-view")) {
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
        const row = tab.closest(".tool-item-row");
        if (row) row.classList.toggle("active", isCur);
        if (isCur && AppState.activeTabId === tabId && !forceReload) {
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
      if (AppState.storeCatalog.length > 0) {
        updateModuleUpdateBadges(AppState.storeCatalog, false);
        renderStoreCatalog(AppState.storeCatalog);
        const statusLine = document.getElementById("store-status-line");
        if (statusLine && storeCatalogLoaded) {
          statusLine.textContent = tr("store.listed", { count: AppState.storeCatalog.length });
        }
      } else if (storeCatalogLoaded) {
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

    const btnStoreUpdateAll = document.getElementById("btn-store-update-all");
    if (btnStoreUpdateAll) {
      btnStoreUpdateAll.addEventListener("click", () => updateAllStoreModules());
    }

    document.querySelectorAll(".store-filter-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const filterKey = btn.getAttribute("data-filter") || "all";
        setStoreFilter(filterKey);
      });
    });

    setupContextMenuAndConfirmEvents();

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
    } else if (AppState.storeCatalog.length > 0) {
      renderStoreCatalog(AppState.storeCatalog);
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

  function updateModuleUpdateBadges(catalog, rerenderSidebar = true) {
    const items = Array.isArray(catalog) ? catalog : [];
    const updatesMap = {};
    let installedCount = 0;
    let availableCount = 0;
    let updatesCount = 0;

    items.forEach((item) => {
      if (item.installed) {
        installedCount += 1;
        if (item.update_available) {
          updatesCount += 1;
        }
        updatesMap[item.id] = {
          local_version: item.local_version || "1.0.0",
          remote_version: item.remote_version || item.version || "1.0.0",
          update_available: Boolean(item.update_available),
        };
      } else {
        availableCount += 1;
      }
    });

    AppState.moduleUpdates = updatesMap;

    const sidebarBadge = document.getElementById("sidebar-store-update-badge");
    const settingsBadge = document.getElementById("settings-store-update-badge");
    [sidebarBadge, settingsBadge].forEach((badge) => {
      if (!badge) return;
      if (updatesCount > 0) {
        badge.textContent = String(updatesCount);
        badge.removeAttribute("hidden");
      } else {
        badge.setAttribute("hidden", "");
      }
    });

    const countAll = document.getElementById("store-count-all");
    const countAvail = document.getElementById("store-count-available");
    const countInst = document.getElementById("store-count-installed");
    const countUpd = document.getElementById("store-count-updates");
    if (countAll) countAll.textContent = String(items.length);
    if (countAvail) countAvail.textContent = String(availableCount);
    if (countInst) countInst.textContent = String(installedCount);
    if (countUpd) countUpd.textContent = String(updatesCount);

    const updatesFilterBtn = document.querySelector('.store-filter-btn[data-filter="updates"]');
    if (updatesFilterBtn) {
      updatesFilterBtn.classList.toggle("has-updates", updatesCount > 0);
    }

    const btnUpdateAll = document.getElementById("btn-store-update-all");
    if (btnUpdateAll) {
      if (updatesCount > 0) {
        btnUpdateAll.textContent = tr("store.update_all", { count: updatesCount });
        btnUpdateAll.removeAttribute("hidden");
      } else {
        btnUpdateAll.setAttribute("hidden", "");
      }
    }

    if (rerenderSidebar && AppState.isReady) {
      renderToolList("tools");
    }
  }

  function setStoreFilter(filterKey) {
    AppState.storeFilter = filterKey || "all";
    document.querySelectorAll(".store-filter-btn").forEach((btn) => {
      const isSelected = btn.getAttribute("data-filter") === AppState.storeFilter;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-selected", isSelected ? "true" : "false");
    });
    renderStoreCatalog(AppState.storeCatalog);
  }

  async function checkModuleUpdatesInBackground() {
    if (!window.pywebview?.api?.get_store_catalog) return;
    try {
      const res = await window.pywebview.api.get_store_catalog(false);
      if (!res || !res.success) return;
      const catalog = res.catalog || [];
      AppState.storeCatalog = catalog;
      storeCatalogLoaded = true;
      updateModuleUpdateBadges(catalog, true);
      renderStoreCatalog(catalog);
      const statusLine = document.getElementById("store-status-line");
      if (statusLine) statusLine.textContent = tr("store.listed", { count: catalog.length });

      const updatesCount = catalog.filter((i) => i.installed && i.update_available).length;
      if (updatesCount > 0) {
        const msg = tr("toast.module_updates_found", { count: updatesCount });
        showToast(msg, "info", 4500);
        announce(msg);
      }
    } catch (_) {}
  }

  async function loadStoreCatalog(forceRefresh = false) {
    if (!window.pywebview?.api?.get_store_catalog) return;
    const statusLine = document.getElementById("store-status-line");
    const btnRefresh = document.getElementById("btn-store-refresh");

    if (statusLine) statusLine.textContent = tr("store.loading");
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
      AppState.storeCatalog = catalog;
      updateModuleUpdateBadges(catalog, true);
      if (statusLine) statusLine.textContent = tr("store.listed", { count: catalog.length });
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
    const allItems = Array.isArray(catalog) ? catalog : [];
    const filter = AppState.storeFilter || "all";

    const filtered = allItems.filter((item) => {
      if (filter === "available") return !item.installed;
      if (filter === "installed") return Boolean(item.installed);
      if (filter === "updates") return Boolean(item.installed && item.update_available);
      return true;
    });

    if (filtered.length === 0) {
      const emptyDiv = document.createElement("div");
      emptyDiv.className = "store-empty-filter";
      emptyDiv.textContent = trFn(`store.empty_filter.${filter}`);
      listEl.appendChild(emptyDiv);
      return;
    }

    filtered.forEach((item) => {
      const card = document.createElement("div");
      card.className = "store-card";

      const info = document.createElement("div");
      info.className = "store-card-info";

      const titleRow = document.createElement("div");
      titleRow.className = "store-card-title-row";
      const titleText = document.createElement("span");
      titleText.textContent = window.I18N ? window.I18N.getModuleName(item) : item.name;
      titleRow.appendChild(titleText);

      const verBadge = document.createElement("span");
      verBadge.className = "store-version-badge";
      if (item.installed && item.update_available) {
        verBadge.textContent = `v${item.local_version || "1.0.0"} → v${item.remote_version || item.version || "1.0.0"}`;
      } else {
        verBadge.textContent = `v${item.remote_version || item.version || "1.0.0"}`;
      }
      titleRow.appendChild(verBadge);

      if (item.installed && item.update_available) {
        const updBadge = document.createElement("span");
        updBadge.className = "store-update-badge";
        updBadge.textContent = trFn("store.update_available");
        titleRow.appendChild(updBadge);
      } else if (item.installed) {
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
      const isPrimaryAction = !item.installed || Boolean(item.update_available);
      actionBtn.className = isPrimaryAction ? "btn btn-sm btn-primary" : "btn btn-sm btn-secondary";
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
        if (AppState.activeModuleId.tools === moduleId) {
          selectModule(moduleId, false, "tools", true);
        }
        const modObj = (res.modules || []).find((m) => m.id === moduleId) || { id: moduleId, name: moduleId };
        const modName = window.I18N ? window.I18N.getModuleName(modObj) : modObj.name;
        showToast(tr("toast.updated_module", { name: modName }), "success");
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

  async function updateAllStoreModules() {
    if (!window.pywebview?.api?.update_all_store_modules) return;
    const btnUpdAll = document.getElementById("btn-store-update-all");
    const statusLine = document.getElementById("store-status-line");
    if (btnUpdAll) {
      btnUpdAll.disabled = true;
      btnUpdAll.textContent = tr("store.updating_all");
    }
    if (statusLine) statusLine.textContent = tr("store.updating_all");
    startStoreProgressPolling();

    try {
      const res = await window.pywebview.api.update_all_store_modules();
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        const updatedIds = res.updated || [];
        if (AppState.activeModuleId.tools && updatedIds.includes(AppState.activeModuleId.tools)) {
          selectModule(AppState.activeModuleId.tools, false, "tools", true);
        }
        const msg = tr("toast.all_updates_done", { count: updatedIds.length });
        showToast(msg, "success", 4500);
        announce(msg);
        await loadStoreCatalog(false);
      } else {
        const msg = res?.error || "Toplu güncelleme başarısız.";
        if (statusLine) statusLine.textContent = msg;
        showToast(msg, "error", 5000);
      }
    } catch (err) {
      showToast("Toplu güncelleme hatası: " + err, "error");
    } finally {
      stopStoreProgressPolling(true);
      if (btnUpdAll) {
        btnUpdAll.disabled = false;
      }
    }
  }

  async function uninstallStoreModule(moduleId, btn) {
    if (!window.pywebview?.api?.uninstall_store_module) return;
    const modObj = (AppState.modulesByTab.tools || []).find((m) => m.id === moduleId) || { id: moduleId, name: moduleId };
    const modName = window.I18N ? window.I18N.getModuleName(modObj) : modObj.name;
    if (btn) {
      btn.disabled = true;
      btn.textContent = tr("store.removing");
    }
    try {
      const res = await window.pywebview.api.uninstall_store_module(moduleId);
      if (res && res.success) {
        delete AppState.moduleUpdates[moduleId];
        applyUpdatedModulesList(res.modules);
        const msg = tr("toast.deleted_module", { name: modName });
        showToast(msg, "info");
        announce(msg);
        if (storeCatalogLoaded) {
          await loadStoreCatalog(false);
        }
      } else {
        showToast(res?.error || "Modül kaldırılamadı.", "error");
        if (btn) {
          btn.disabled = false;
          btn.textContent = tr("store.remove");
        }
      }
    } catch (err) {
      showToast("Kaldırma hatası: " + err, "error");
      if (btn) {
        btn.disabled = false;
        btn.textContent = tr("store.remove");
      }
    }
  }

  // ==========================================================================
  // Modül Bağlam Menüsü (Sağ Tık / Uygulama Tuşu / Üç Nokta) & Onay Penceresi
  // ==========================================================================

  function getModuleDisplayNameById(moduleId) {
    const mod = (AppState.modulesByTab.tools || []).find((m) => m.id === moduleId);
    if (!mod) return moduleId;
    return window.I18N ? window.I18N.getModuleName(mod) : mod.name;
  }

  function openModuleContextMenu(moduleId, opts = {}) {
    const menu = document.getElementById("module-context-menu");
    if (!menu) return;

    const mod = (AppState.modulesByTab.tools || []).find((m) => m.id === moduleId);
    if (!mod) return;

    closeModuleContextMenu(false);

    const isPinned = Boolean(mod.pinned);
    const updateInfo = AppState.moduleUpdates[moduleId];
    const hasUpdate = Boolean(updateInfo && updateInfo.update_available);

    const pinLabel = document.getElementById("ctx-label-pin");
    const updateBtn = document.getElementById("ctx-btn-update");
    const updateLabel = document.getElementById("ctx-label-update");

    if (pinLabel) {
      pinLabel.textContent = isPinned ? tr("ctx.unpin") : tr("ctx.pin");
    }
    if (updateBtn && updateLabel) {
      updateBtn.classList.toggle("highlight", hasUpdate);
      updateLabel.textContent = hasUpdate
        ? tr("ctx.update_version", { version: updateInfo.remote_version || "" })
        : tr("ctx.update");
    }

    AppState.contextMenu = {
      moduleId,
      triggerEl: opts.triggerEl || null,
      menuBtnEl: opts.menuBtnEl || null,
    };

    if (opts.menuBtnEl) {
      opts.menuBtnEl.setAttribute("aria-expanded", "true");
    }

    menu.removeAttribute("hidden");
    menu.style.visibility = "hidden";
    menu.style.left = "0px";
    menu.style.top = "0px";

    const menuRect = menu.getBoundingClientRect();
    let left = 0;
    let top = 0;

    if (typeof opts.x === "number" && typeof opts.y === "number") {
      left = opts.x;
      top = opts.y;
    } else if (opts.anchorEl) {
      const rect = opts.anchorEl.getBoundingClientRect();
      left = rect.right + 4;
      top = rect.top;
      if (left + menuRect.width > window.innerWidth - 8) {
        left = Math.max(8, rect.left - menuRect.width - 4);
      }
    }

    left = Math.max(8, Math.min(left, window.innerWidth - menuRect.width - 8));
    top = Math.max(8, Math.min(top, window.innerHeight - menuRect.height - 8));

    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
    menu.style.visibility = "visible";

    const firstItem = menu.querySelector(".context-menu-item:not([disabled])");
    if (firstItem) {
      firstItem.focus();
    }
  }

  function closeModuleContextMenu(restoreFocus = true) {
    const menu = document.getElementById("module-context-menu");
    if (!menu || menu.hasAttribute("hidden")) return;

    menu.setAttribute("hidden", "");
    const { triggerEl, menuBtnEl } = AppState.contextMenu;
    if (menuBtnEl) {
      menuBtnEl.setAttribute("aria-expanded", "false");
    }
    AppState.contextMenu = { moduleId: null, triggerEl: null, menuBtnEl: null };

    if (restoreFocus && triggerEl && document.contains(triggerEl)) {
      triggerEl.focus();
    }
  }

  function openConfirmModal({ title, message, confirmText, onConfirm, returnFocusEl }) {
    const modal = document.getElementById("confirm-modal");
    if (!modal) return;

    const titleEl = document.getElementById("confirm-modal-title");
    const msgEl = document.getElementById("confirm-modal-message");
    const okBtn = document.getElementById("confirm-btn-ok");
    const cancelBtn = document.getElementById("confirm-btn-cancel");

    if (titleEl) titleEl.textContent = title || tr("confirm.delete_title");
    if (msgEl) msgEl.textContent = message || "";
    if (okBtn) okBtn.textContent = confirmText || tr("confirm.delete_btn");
    if (cancelBtn) cancelBtn.textContent = tr("confirm.cancel");

    AppState.confirmState = {
      onConfirm: typeof onConfirm === "function" ? onConfirm : null,
      returnFocusEl: returnFocusEl || document.activeElement,
    };

    modal.removeAttribute("hidden");
    if (cancelBtn) {
      cancelBtn.focus();
    }
  }

  function closeConfirmModal(restoreFocus = true) {
    const modal = document.getElementById("confirm-modal");
    if (!modal || modal.hasAttribute("hidden")) return;

    modal.setAttribute("hidden", "");
    const returnEl = AppState.confirmState.returnFocusEl;
    AppState.confirmState = { onConfirm: null, returnFocusEl: null };

    if (restoreFocus && returnEl && document.contains(returnEl)) {
      returnEl.focus();
    }
  }

  async function togglePinModule(moduleId) {
    if (!window.pywebview?.api?.toggle_pin_module) return;
    const modName = getModuleDisplayNameById(moduleId);
    try {
      const res = await window.pywebview.api.toggle_pin_module(moduleId);
      if (res && res.success) {
        AppState.settings.pinned_modules = res.pinned_modules || [];
        AppState.modulesByTab.tools = res.modules || AppState.modulesByTab.tools;
        renderToolList("tools");
        const targetTab = document.getElementById(`tab-tools-${moduleId}`);
        if (targetTab) targetTab.focus();
        const msg = res.pinned
          ? tr("toast.pinned", { name: modName })
          : tr("toast.unpinned", { name: modName });
        showToast(msg, "info");
        announce(msg);
      } else {
        showToast(res?.error || "Sabitleme değiştirilemedi.", "error");
      }
    } catch (err) {
      showToast("Sabitleme hatası: " + err, "error");
    }
  }

  async function updateModuleFromContextMenu(moduleId) {
    if (!window.pywebview?.api?.install_store_module) return;
    const modName = getModuleDisplayNameById(moduleId);
    showToast(tr("toast.updating_module", { name: modName }), "info");
    try {
      const res = await window.pywebview.api.install_store_module(moduleId);
      if (res && res.success) {
        applyUpdatedModulesList(res.modules);
        if (AppState.activeModuleId.tools === moduleId) {
          selectModule(moduleId, false, "tools", true);
        }
        const msg = tr("toast.updated_module", { name: modName });
        showToast(msg, "success");
        announce(msg);
        await checkModuleUpdatesInBackground();
      } else {
        showToast(res?.error || "Modül güncellenemedi.", "error", 5000);
      }
    } catch (err) {
      showToast("Güncelleme hatası: " + err, "error");
    }
  }

  async function openModuleFolder(moduleId) {
    if (!window.pywebview?.api?.open_module_folder) return;
    try {
      const res = await window.pywebview.api.open_module_folder(moduleId);
      if (res && res.success) {
        showToast(tr("toast.folder_opened"), "info");
      } else {
        showToast(res?.error || "Klasör açılamadı.", "error");
      }
    } catch (err) {
      showToast("Klasör açma hatası: " + err, "error");
    }
  }

  function deleteModuleWithConfirm(moduleId, returnFocusEl) {
    const modName = getModuleDisplayNameById(moduleId);
    openConfirmModal({
      title: tr("confirm.delete_title"),
      message: tr("confirm.delete_message", { name: modName }),
      confirmText: tr("confirm.delete_btn"),
      returnFocusEl,
      onConfirm: async () => {
        await uninstallStoreModule(moduleId, null);
        if (AppState.storeCatalog.length > 0) {
          const updatedCat = AppState.storeCatalog.map((item) =>
            item.id === moduleId
              ? { ...item, installed: false, local_version: null, update_available: false }
              : item
          );
          AppState.storeCatalog = updatedCat;
          updateModuleUpdateBadges(updatedCat, false);
          renderStoreCatalog(updatedCat);
        }
      },
    });
  }

  function setupContextMenuAndConfirmEvents() {
    const menu = document.getElementById("module-context-menu");
    if (menu) {
      menu.addEventListener("click", (e) => {
        const item = e.target.closest(".context-menu-item");
        if (!item) return;
        const action = item.getAttribute("data-action");
        const moduleId = AppState.contextMenu.moduleId;
        const triggerEl = AppState.contextMenu.triggerEl;
        if (!moduleId) {
          closeModuleContextMenu(false);
          return;
        }
        closeModuleContextMenu(false);

        if (action === "pin") {
          togglePinModule(moduleId);
        } else if (action === "update") {
          updateModuleFromContextMenu(moduleId);
        } else if (action === "folder") {
          openModuleFolder(moduleId);
        } else if (action === "delete") {
          deleteModuleWithConfirm(moduleId, triggerEl);
        }
      });

      menu.addEventListener("keydown", (e) => {
        const items = Array.from(menu.querySelectorAll(".context-menu-item:not([disabled])"));
        if (items.length === 0) return;
        const idx = items.indexOf(document.activeElement);

        if (e.key === "ArrowDown") {
          e.preventDefault();
          items[(idx + 1) % items.length].focus();
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          items[(idx - 1 + items.length) % items.length].focus();
        } else if (e.key === "Home") {
          e.preventDefault();
          items[0].focus();
        } else if (e.key === "End") {
          e.preventDefault();
          items[items.length - 1].focus();
        } else if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          closeModuleContextMenu(true);
        } else if (e.key === "Tab") {
          e.preventDefault();
          closeModuleContextMenu(true);
        }
      });
    }

    document.addEventListener("click", (e) => {
      const m = document.getElementById("module-context-menu");
      if (!m || m.hasAttribute("hidden")) return;
      if (!m.contains(e.target) && !e.target.closest(".tool-item-menu-btn")) {
        closeModuleContextMenu(false);
      }
    });

    window.addEventListener("resize", () => closeModuleContextMenu(false));
    if (dom.toolList) {
      dom.toolList.addEventListener("scroll", () => closeModuleContextMenu(false));
    }

    const confirmModal = document.getElementById("confirm-modal");
    const cancelBtn = document.getElementById("confirm-btn-cancel");
    const okBtn = document.getElementById("confirm-btn-ok");

    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => closeConfirmModal(true));
    }
    if (okBtn) {
      okBtn.addEventListener("click", async () => {
        const cb = AppState.confirmState.onConfirm;
        closeConfirmModal(false);
        if (cb) await cb();
      });
    }
    if (confirmModal) {
      confirmModal.addEventListener("click", (e) => {
        if (e.target === confirmModal) {
          closeConfirmModal(true);
        }
      });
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
            if (document.activeElement && document.activeElement.classList.contains("tool-item")) {
              e.preventDefault();
              const modId = document.activeElement.getAttribute("data-id");
              selectModule(modId, true, tabId);
            }
            break;

          case "ContextMenu":
          case "F10":
            if (e.key === "F10" && !e.shiftKey) break;
            if (document.activeElement) {
              const row = document.activeElement.closest(".tool-item-row");
              if (row) {
                e.preventDefault();
                const modId = row.getAttribute("data-id");
                const tabBtn = row.querySelector(".tool-item");
                const menuBtn = row.querySelector(".tool-item-menu-btn");
                openModuleContextMenu(modId, {
                  anchorEl: menuBtn || tabBtn,
                  triggerEl: document.activeElement,
                  menuBtnEl: menuBtn,
                });
              }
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

      // Escape tuşu ile açık menü/modalı kapat veya sol menüye dön
      if (e.key === "Escape") {
        const confirmModal = document.getElementById("confirm-modal");
        if (confirmModal && !confirmModal.hasAttribute("hidden")) {
          e.preventDefault();
          closeConfirmModal(true);
          return;
        }
        const ctxMenu = document.getElementById("module-context-menu");
        if (ctxMenu && !ctxMenu.hasAttribute("hidden")) {
          e.preventDefault();
          closeModuleContextMenu(true);
          return;
        }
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
          setTimeout(() => checkModuleUpdatesInBackground(), 2600);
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
