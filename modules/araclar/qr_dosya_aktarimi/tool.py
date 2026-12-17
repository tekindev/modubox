"""
QR Dosya Aktarımı - Python Arka Plan Araç Sınıfı
Yerel Wi-Fi ağı üzerinden, harici uygulama gerektirmeden telefon ve bilgisayar
arasında çift yönlü (dosya + metin/link) kablosuz aktarım sağlar.
"""

import atexit
import base64
import datetime
import hmac
import html
import io
import json
import mimetypes
import os
import re
import secrets
import socket
import subprocess
import threading
import urllib.parse
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

import qrcode
from qrcode.constants import ERROR_CORRECT_M

try:
    import webview
except Exception:
    webview = None


CHUNK_SIZE = 65536  # 64 KB akış boyutu
MAX_TEXT_BYTES = 256 * 1024  # 256 KB metin sınırı

INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
URL_PATTERN = re.compile(r"^https?://\S+$", re.IGNORECASE)


def _sanitize_filename(raw_name: str) -> str:
    """Dosya adını path traversal ve Windows geçersiz karakterlerinden temizler."""
    name = os.path.basename((raw_name or "").replace("\\", "/")).strip()
    name = INVALID_FILENAME_CHARS.sub("_", name).strip(". ")
    if not name:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"dosya_{stamp}"
    return name


def _unique_filepath(directory: str, filename: str) -> str:
    """Aynı isimde dosya varsa üzerine yazmadan 'ad (1).uzanti' üretir."""
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(directory, filename)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(directory, f"{base} ({counter}){ext}")
        counter += 1
    return candidate


def _detect_local_ips() -> List[Dict[str, Any]]:
    """Bilgisayarın yerel IPv4 adreslerini öncelik sırasına göre listeler."""
    primary_ip: Optional[str] = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.4)
            s.connect(("8.8.8.8", 80))
            primary_ip = s.getsockname()[0]
    except Exception:
        primary_ip = None

    found_ips: List[str] = []
    if primary_ip and not primary_ip.startswith(("127.", "169.254.")):
        found_ips.append(primary_ip)

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith(("127.", "169.254.")) and ip not in found_ips:
                found_ips.append(ip)
    except Exception:
        pass

    if not found_ips:
        found_ips.append("127.0.0.1")

    def _priority(ip: str) -> int:
        if ip == primary_ip:
            return 0
        if ip.startswith("192.168."):
            return 1
        if ip.startswith("10."):
            return 2
        if ip.startswith("172."):
            return 3
        return 4

    found_ips.sort(key=_priority)

    result: List[Dict[str, Any]] = []
    for ip in found_ips:
        label = ip
        if ip == primary_ip:
            label = f"{ip} (Önerilen)"
        elif ip == "127.0.0.1":
            label = f"{ip} (Yerel)"
        result.append({"ip": ip, "label": label, "primary": ip == primary_ip})
    return result


def _default_save_dir() -> str:
    """Varsayılan indirme/kayıt klasörünü belirler."""
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    if os.path.isdir(downloads):
        return os.path.join(downloads, "ModuBox_Aktarim")
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(base, "..", "..", "veriler", "cikti_belgeleri", "qr_aktarim"))


def _generate_qr_data_url(text: str) -> str:
    """Verilen URL için yüksek kontrastlı PNG QR kodu (base64 data URL) üretir."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#111317", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _build_mobile_html(token: str, host_name: str) -> str:
    """Telefon tarayıcısında açılacak mobil uyumlu web arayüzünü oluşturur."""
    safe_host = html.escape(host_name or "ModuBox PC")
    safe_token_js = json.dumps(token)
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>ModuBox — QR Aktarım</title>
  <style>
    :root {{
      --bg: #181a1f;
      --surface: #23262e;
      --surface-2: #2c303a;
      --border: rgba(255,255,255,0.09);
      --text: #eef0f4;
      --muted: #9aa0ad;
      --brand: #5865F2;
      --brand-hover: #4752C4;
      --green: #3ba55c;
      --red: #ed4245;
      --radius: 14px;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      padding: 16px 14px 36px;
      line-height: 1.45;
    }}
    .wrap {{ max-width: 520px; margin: 0 auto; }}
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
      margin-bottom: 14px;
    }}
    .brand-title {{ font-size: 16px; font-weight: 700; }}
    .host-sub {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 999px;
      background: rgba(59, 165, 92, 0.16);
      color: #6ee799;
      white-space: nowrap;
    }}
    .pill.offline {{
      background: rgba(237, 66, 69, 0.16);
      color: #ff8a8c;
    }}
    .dot {{
      width: 8px; height: 8px; border-radius: 50%; background: currentColor;
    }}
    .tabs {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 6px;
      margin-bottom: 14px;
    }}
    .tab-btn {{
      appearance: none;
      border: none;
      background: transparent;
      color: var(--muted);
      font-size: 14px;
      font-weight: 600;
      padding: 11px 8px;
      border-radius: 10px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: background 0.18s, color 0.18s;
    }}
    .tab-btn.active {{
      background: var(--brand);
      color: #ffffff;
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 20px;
      height: 20px;
      padding: 0 6px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: rgba(255,255,255,0.2);
      color: #fff;
    }}
    .tab-btn:not(.active) .badge {{
      background: var(--brand);
    }}
    .badge.hidden {{ display: none; }}
    .panel {{ display: none; }}
    .panel.active {{ display: block; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px;
      margin-bottom: 14px;
    }}
    .card-title {{
      font-size: 14px;
      font-weight: 700;
      margin-bottom: 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .pick-zone {{
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 8px;
      border: 2px dashed rgba(88, 101, 242, 0.55);
      background: rgba(88, 101, 242, 0.08);
      border-radius: 12px;
      padding: 26px 14px;
      text-align: center;
      cursor: pointer;
      transition: background 0.18s, border-color 0.18s;
    }}
    .pick-zone:active {{
      background: rgba(88, 101, 242, 0.16);
      border-color: var(--brand);
    }}
    .pick-icon {{ font-size: 32px; line-height: 1; }}
    .pick-main {{ font-size: 15px; font-weight: 700; color: #fff; }}
    .pick-sub {{ font-size: 12px; color: var(--muted); }}
    input[type="file"] {{ display: none; }}
    .queue {{ margin-top: 12px; display: flex; flex-direction: column; gap: 8px; }}
    .q-item {{
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
    }}
    .q-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 13px;
      margin-bottom: 6px;
    }}
    .q-name {{
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .q-status {{ font-size: 12px; color: var(--muted); white-space: nowrap; }}
    .q-status.ok {{ color: #6ee799; font-weight: 600; }}
    .q-status.err {{ color: #ff8a8c; font-weight: 600; }}
    .bar {{
      width: 100%;
      height: 6px;
      border-radius: 999px;
      background: rgba(255,255,255,0.08);
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      width: 0%;
      background: var(--brand);
      transition: width 0.12s linear;
    }}
    .bar-fill.ok {{ background: var(--green); }}
    .bar-fill.err {{ background: var(--red); }}
    textarea {{
      width: 100%;
      min-height: 92px;
      resize: vertical;
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 11px 12px;
      font-size: 15px;
      font-family: inherit;
      outline: none;
    }}
    textarea:focus {{ border-color: var(--brand); }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      border: none;
      border-radius: 10px;
      padding: 12px 16px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      transition: opacity 0.15s, background 0.15s;
    }}
    .btn:active {{ opacity: 0.85; }}
    .btn-primary {{ background: var(--brand); color: #fff; width: 100%; margin-top: 10px; }}
    .btn-sm {{
      padding: 8px 12px;
      font-size: 13px;
      border-radius: 8px;
      width: auto;
      margin-top: 0;
    }}
    .btn-secondary {{
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--border);
    }}
    .item-list {{ display: flex; flex-direction: column; gap: 10px; }}
    .shared-item {{
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}
    .shared-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}
    .shared-meta {{ min-width: 0; flex: 1; }}
    .shared-name {{
      font-size: 14px;
      font-weight: 600;
      word-break: break-word;
    }}
    .shared-sub {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
    .shared-text {{
      font-size: 14px;
      white-space: pre-wrap;
      word-break: break-word;
      background: rgba(0,0,0,0.18);
      padding: 10px;
      border-radius: 8px;
    }}
    .actions-row {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .empty {{
      text-align: center;
      color: var(--muted);
      font-size: 13px;
      padding: 18px 8px;
    }}
    .toast {{
      position: fixed;
      left: 50%;
      bottom: 20px;
      transform: translateX(-50%) translateY(20px);
      background: #111317;
      color: #fff;
      border: 1px solid var(--border);
      padding: 10px 16px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s, transform 0.2s;
      z-index: 99;
      max-width: 90vw;
      text-align: center;
    }}
    .toast.show {{ opacity: 1; transform: translateX(-50%) translateY(0); }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div>
        <div class="brand-title">ModuBox Aktarım</div>
        <div class="host-sub">{safe_host}</div>
      </div>
      <div class="pill" id="conn-pill"><span class="dot"></span><span id="conn-text">Bağlı</span></div>
    </div>

    <div class="tabs" role="tablist">
      <button type="button" class="tab-btn active" id="tab-send">PC'ye Gönder</button>
      <button type="button" class="tab-btn" id="tab-recv">
        PC'den Gelenler <span class="badge hidden" id="recv-badge">0</span>
      </button>
    </div>

    <!-- Sekme 1: Telefon -> PC -->
    <div class="panel active" id="panel-send">
      <div class="card">
        <div class="card-title"><span>Dosya / Fotoğraf Gönder</span></div>
        <label class="pick-zone" for="file-input">
          <div class="pick-icon">📤</div>
          <div class="pick-main">Dosya veya Fotoğraf Seç</div>
          <div class="pick-sub">Birden fazla dosya, fotoğraf veya video seçebilirsiniz</div>
        </label>
        <input type="file" id="file-input" multiple />
        <div class="queue" id="upload-queue"></div>
      </div>

      <div class="card">
        <div class="card-title"><span>Metin / Link Gönder</span></div>
        <textarea id="text-input" placeholder="Bilgisayara göndermek istediğiniz metin veya bağlantıyı buraya yazın..."></textarea>
        <button type="button" class="btn btn-primary" id="btn-send-text">Bilgisayara Gönder</button>
      </div>
    </div>

    <!-- Sekme 2: PC -> Telefon -->
    <div class="panel" id="panel-recv">
      <div class="card">
        <div class="card-title">
          <span>Paylaşılan Dosyalar</span>
          <button type="button" class="btn btn-sm btn-secondary" id="btn-refresh">Yenile</button>
        </div>
        <div class="item-list" id="shared-files">
          <div class="empty">Bilgisayardan paylaşılan dosya yok.</div>
        </div>
      </div>

      <div class="card">
        <div class="card-title"><span>Paylaşılan Metin &amp; Linkler</span></div>
        <div class="item-list" id="shared-texts">
          <div class="empty">Bilgisayardan gönderilen metin yok.</div>
        </div>
      </div>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    (function () {{
      const TOKEN = {safe_token_js};
      const tabSend = document.getElementById("tab-send");
      const tabRecv = document.getElementById("tab-recv");
      const panelSend = document.getElementById("panel-send");
      const panelRecv = document.getElementById("panel-recv");
      const recvBadge = document.getElementById("recv-badge");
      const fileInput = document.getElementById("file-input");
      const uploadQueue = document.getElementById("upload-queue");
      const textInput = document.getElementById("text-input");
      const btnSendText = document.getElementById("btn-send-text");
      const sharedFilesEl = document.getElementById("shared-files");
      const sharedTextsEl = document.getElementById("shared-texts");
      const btnRefresh = document.getElementById("btn-refresh");
      const connPill = document.getElementById("conn-pill");
      const connText = document.getElementById("conn-text");
      const toastEl = document.getElementById("toast");

      let toastTimer = null;
      function showToast(msg) {{
        toastEl.textContent = msg;
        toastEl.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2600);
      }}

      function formatSize(bytes) {{
        if (!bytes) return "0 B";
        const units = ["B", "KB", "MB", "GB"];
        let i = 0, v = bytes;
        while (v >= 1024 && i < units.length - 1) {{ v /= 1024; i++; }}
        return (i === 0 ? v : v.toFixed(1)) + " " + units[i];
      }}

      function escapeHtml(str) {{
        const d = document.createElement("div");
        d.textContent = str;
        return d.innerHTML;
      }}

      function switchTab(which) {{
        const isSend = which === "send";
        tabSend.classList.toggle("active", isSend);
        tabRecv.classList.toggle("active", !isSend);
        panelSend.classList.toggle("active", isSend);
        panelRecv.classList.toggle("active", !isSend);
        if (!isSend) fetchShared();
      }}

      tabSend.addEventListener("click", () => switchTab("send"));
      tabRecv.addEventListener("click", () => switchTab("recv"));
      btnRefresh.addEventListener("click", () => fetchShared(true));

      function uploadSingleFile(file) {{
        return new Promise((resolve) => {{
          const item = document.createElement("div");
          item.className = "q-item";
          item.innerHTML =
            '<div class="q-top">' +
              '<span class="q-name">' + escapeHtml(file.name) + ' (' + formatSize(file.size) + ')</span>' +
              '<span class="q-status">0%</span>' +
            '</div>' +
            '<div class="bar"><div class="bar-fill"></div></div>';
          uploadQueue.prepend(item);

          const statusEl = item.querySelector(".q-status");
          const barFill = item.querySelector(".bar-fill");

          const xhr = new XMLHttpRequest();
          xhr.open("POST", "/api/upload?t=" + encodeURIComponent(TOKEN), true);
          xhr.setRequestHeader("Content-Type", "application/octet-stream");
          xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
          xhr.setRequestHeader("X-Auth-Token", TOKEN);

          xhr.upload.onprogress = function (e) {{
            if (e.lengthComputable && e.total > 0) {{
              const pct = Math.min(100, Math.round((e.loaded / e.total) * 100));
              barFill.style.width = pct + "%";
              statusEl.textContent = pct + "%";
            }}
          }};

          xhr.onload = function () {{
            if (xhr.status >= 200 && xhr.status < 300) {{
              barFill.style.width = "100%";
              barFill.classList.add("ok");
              statusEl.textContent = "Gönderildi ✓";
              statusEl.classList.add("ok");
            }} else {{
              barFill.classList.add("err");
              statusEl.textContent = "Hata (" + xhr.status + ")";
              statusEl.classList.add("err");
            }}
            resolve();
          }};

          xhr.onerror = function () {{
            barFill.classList.add("err");
            statusEl.textContent = "Bağlantı hatası";
            statusEl.classList.add("err");
            resolve();
          }};

          xhr.send(file);
        }});
      }}

      fileInput.addEventListener("change", async function () {{
        const files = Array.from(fileInput.files || []);
        if (!files.length) return;
        fileInput.value = "";
        for (const f of files) {{
          await uploadSingleFile(f);
        }}
        showToast(files.length + " dosya aktarıldı");
      }});

      btnSendText.addEventListener("click", async function () {{
        const txt = textInput.value.trim();
        if (!txt) {{
          showToast("Lütfen önce bir metin yazın.");
          return;
        }}
        btnSendText.disabled = true;
        try {{
          const res = await fetch("/api/text?t=" + encodeURIComponent(TOKEN), {{
            method: "POST",
            headers: {{
              "Content-Type": "application/json",
              "X-Auth-Token": TOKEN
            }},
            body: JSON.stringify({{ text: txt }})
          }});
          if (res.ok) {{
            textInput.value = "";
            showToast("Metin bilgisayara gönderildi ✓");
          }} else {{
            showToast("Gönderilemedi (" + res.status + ")");
          }}
        }} catch (e) {{
          showToast("Bilgisayara ulaşılamadı.");
        }} finally {{
          btnSendText.disabled = false;
        }}
      }});

      function copyTextFallback(text) {{
        if (navigator.clipboard && window.isSecureContext) {{
          navigator.clipboard.writeText(text).then(() => {{
            showToast("Panoya kopyalandı ✓");
          }}).catch(() => legacyCopy(text));
        }} else {{
          legacyCopy(text);
        }}
      }}

      function legacyCopy(text) {{
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        ta.setSelectionRange(0, 999999);
        try {{
          document.execCommand("copy");
          showToast("Panoya kopyalandı ✓");
        }} catch (e) {{
          showToast("Kopyalanamadı, metni basılı tutup seçin.");
        }}
        document.body.removeChild(ta);
      }}

      let lastRenderSig = "";

      async function fetchShared(manual) {{
        try {{
          const res = await fetch("/api/shared?t=" + encodeURIComponent(TOKEN), {{
            cache: "no-store"
          }});
          if (!res.ok) throw new Error("HTTP " + res.status);
          const data = await res.json();
          connPill.classList.remove("offline");
          connText.textContent = "Bağlı";

          const files = data.files || [];
          const texts = data.texts || [];
          const total = files.length + texts.length;
          if (total > 0) {{
            recvBadge.textContent = String(total);
            recvBadge.classList.remove("hidden");
          }} else {{
            recvBadge.classList.add("hidden");
          }}

          const sig = JSON.stringify(files) + "|" + JSON.stringify(texts);
          if (sig === lastRenderSig && !manual) return;
          lastRenderSig = sig;

          if (!files.length) {{
            sharedFilesEl.innerHTML = '<div class="empty">Bilgisayardan paylaşılan dosya yok.</div>';
          }} else {{
            sharedFilesEl.innerHTML = "";
            files.forEach((f) => {{
              const row = document.createElement("div");
              row.className = "shared-item";
              const dlUrl = "/api/download/" + encodeURIComponent(f.id) + "?t=" + encodeURIComponent(TOKEN);
              row.innerHTML =
                '<div class="shared-row">' +
                  '<div class="shared-meta">' +
                    '<div class="shared-name">' + escapeHtml(f.name) + '</div>' +
                    '<div class="shared-sub">' + formatSize(f.size) + ' · ' + escapeHtml(f.time || "") + '</div>' +
                  '</div>' +
                  '<a class="btn btn-sm btn-primary" style="background:var(--brand);color:#fff;" href="' + dlUrl + '" download>İndir</a>' +
                '</div>';
              sharedFilesEl.appendChild(row);
            }});
          }}

          if (!texts.length) {{
            sharedTextsEl.innerHTML = '<div class="empty">Bilgisayardan gönderilen metin yok.</div>';
          }} else {{
            sharedTextsEl.innerHTML = "";
            texts.forEach((t) => {{
              const box = document.createElement("div");
              box.className = "shared-item";
              const pre = document.createElement("div");
              pre.className = "shared-text";
              pre.textContent = t.text;
              box.appendChild(pre);

              const actions = document.createElement("div");
              actions.className = "actions-row";

              const copyBtn = document.createElement("button");
              copyBtn.type = "button";
              copyBtn.className = "btn btn-sm btn-secondary";
              copyBtn.textContent = "Kopyala";
              copyBtn.addEventListener("click", () => copyTextFallback(t.text));
              actions.appendChild(copyBtn);

              if (t.is_url) {{
                const openLink = document.createElement("a");
                openLink.className = "btn btn-sm btn-primary";
                openLink.style.background = "var(--brand)";
                openLink.style.color = "#fff";
                openLink.href = t.text;
                openLink.target = "_blank";
                openLink.rel = "noopener noreferrer";
                openLink.textContent = "Linki Aç";
                actions.appendChild(openLink);
              }}

              const timeSpan = document.createElement("span");
              timeSpan.className = "shared-sub";
              timeSpan.style.marginLeft = "auto";
              timeSpan.style.alignSelf = "center";
              timeSpan.textContent = t.time || "";
              actions.appendChild(timeSpan);

              box.appendChild(actions);
              sharedTextsEl.appendChild(box);
            }});
          }}

          if (manual) showToast("Liste güncellendi");
        }} catch (e) {{
          connPill.classList.add("offline");
          connText.textContent = "Bağlantı Yok";
        }}
      }}

      fetchShared(false);
      setInterval(() => {{
        if (!document.hidden) fetchShared(false);
      }}, 2000);
    }})();
  </script>
</body>
</html>"""


class _TransferHTTPServer(ThreadingHTTPServer):
    """Tool referansını taşıyan çok iş parçacıklı yerel HTTP sunucusu."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass, tool_ref: "Tool"):
        self.tool_ref = tool_ref
        super().__init__(server_address, RequestHandlerClass)


class _TransferRequestHandler(BaseHTTPRequestHandler):
    """Telefon istemcisinden gelen yükleme, indirme ve metin isteklerini işler."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Konsolu gereksiz HTTP erişim loglarıyla doldurma
        return

    def _get_query_token(self) -> str:
        parsed = urllib.parse.urlsplit(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        token = (qs.get("t") or [""])[0]
        if not token:
            token = self.headers.get("X-Auth-Token", "")
        return token

    def _is_authorized(self) -> bool:
        expected = self.server.tool_ref._token  # type: ignore[attr-defined]
        provided = self._get_query_token()
        if not expected or not provided:
            return False
        return hmac.compare_digest(expected, provided)

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, content: str, status: int = 200) -> None:
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_unauthorized(self) -> None:
        self._send_html(
            "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Yetkisiz Erişim</title>"
            "<style>body{font-family:sans-serif;background:#181a1f;color:#eef0f4;"
            "display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px;text-align:center;}"
            ".box{max-width:380px;background:#23262e;padding:24px;border-radius:14px;}</style>"
            "</head><body><div class='box'><h2>Oturum Geçersiz</h2>"
            "<p style='margin-top:8px;color:#9aa0ad;'>Lütfen bilgisayardaki ModuBox ekranından güncel QR kodu tekrar okutun.</p>"
            "</div></body></html>",
            status=HTTPStatus.FORBIDDEN,
        )

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if not self._is_authorized():
            if path.startswith("/api/"):
                self._send_json({"success": False, "error": "Yetkisiz erişim"}, status=403)
            else:
                self._send_unauthorized()
            return

        tool: Tool = self.server.tool_ref  # type: ignore[attr-defined]

        if path == "/" or path == "":
            page = _build_mobile_html(tool._token, socket.gethostname())
            self._send_html(page, status=200)
            return

        if path == "/api/shared":
            self._send_json(tool._get_shared_payload(), status=200)
            return

        if path.startswith("/api/download/"):
            file_id = urllib.parse.unquote(path[len("/api/download/"):]).strip("/")
            file_info = tool._find_shared_file(file_id)
            if not file_info or not os.path.isfile(file_info["path"]):
                self._send_json({"success": False, "error": "Dosya bulunamadı"}, status=404)
                return

            file_path = file_info["path"]
            filename = file_info["name"]
            file_size = os.path.getsize(file_path)
            mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            ascii_fallback = re.sub(r"[^\x20-\x7e]", "_", filename).replace('"', "_")
            utf8_encoded = urllib.parse.quote(filename, safe="")

            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(file_size))
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}',
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            try:
                with open(file_path, "rb") as f:
                    while True:
                        chunk = f.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        self._send_json({"success": False, "error": "Bulunamadı"}, status=404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if not self._is_authorized():
            self._send_json({"success": False, "error": "Yetkisiz erişim"}, status=403)
            return

        tool: Tool = self.server.tool_ref  # type: ignore[attr-defined]

        if path == "/api/upload":
            try:
                content_length = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                content_length = -1

            if content_length < 0:
                self._send_json({"success": False, "error": "Content-Length gerekli"}, status=411)
                return

            raw_name = urllib.parse.unquote(self.headers.get("X-File-Name", ""))
            safe_name = _sanitize_filename(raw_name)

            save_dir = tool._save_dir
            os.makedirs(save_dir, exist_ok=True)

            with tool._lock:
                final_path = _unique_filepath(save_dir, safe_name)
                part_path = final_path + ".part"
                # Aynı anda gelen aynı isimli dosyaların çakışmaması için yer ayır
                open(part_path, "wb").close()

            written = 0
            try:
                with open(part_path, "wb") as out_f:
                    remaining = content_length
                    while remaining > 0:
                        chunk = self.rfile.read(min(CHUNK_SIZE, remaining))
                        if not chunk:
                            raise IOError("Bağlantı aktarım sırasında kesildi.")
                        out_f.write(chunk)
                        written += len(chunk)
                        remaining -= len(chunk)

                os.replace(part_path, final_path)
            except Exception as e:
                if os.path.exists(part_path):
                    try:
                        os.remove(part_path)
                    except Exception:
                        pass
                self._send_json({"success": False, "error": str(e)}, status=500)
                return

            record = tool._record_received_file(final_path, written)
            self._send_json({"success": True, "file": record}, status=200)
            return

        if path == "/api/text":
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                content_length = 0

            if content_length <= 0 or content_length > MAX_TEXT_BYTES:
                self._send_json({"success": False, "error": "Geçersiz metin boyutu"}, status=400)
                return

            raw_body = self.rfile.read(content_length)
            try:
                payload = json.loads(raw_body.decode("utf-8"))
                text = str(payload.get("text", "")).strip()
            except Exception:
                self._send_json({"success": False, "error": "Geçersiz JSON"}, status=400)
                return

            if not text:
                self._send_json({"success": False, "error": "Metin boş olamaz"}, status=400)
                return

            record = tool._record_received_text(text)
            self._send_json({"success": True, "item": record}, status=200)
            return

        self._send_json({"success": False, "error": "Bulunamadı"}, status=404)


class Tool:
    """QR Kod ile Çift Yönlü Dosya ve Metin Aktarım Aracı."""

    def __init__(self):
        self._lock = threading.Lock()
        self._server: Optional[_TransferHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._ip: str = ""
        self._port: int = 0
        self._token: str = ""
        self._qr_data_url: str = ""
        self._save_dir: str = _default_save_dir()

        self._received_files: List[Dict[str, Any]] = []
        self._received_texts: List[Dict[str, Any]] = []
        self._shared_files: List[Dict[str, Any]] = []
        self._shared_texts: List[Dict[str, Any]] = []

        atexit.register(self._safe_cleanup)

    def _safe_cleanup(self) -> None:
        try:
            self.stop_server()
        except Exception:
            pass

    def _now_str(self) -> str:
        return datetime.datetime.now().strftime("%H:%M:%S")

    def _record_received_file(self, file_path: str, size: int) -> Dict[str, Any]:
        name = os.path.basename(file_path)
        ext = os.path.splitext(name)[1].lower().lstrip(".")
        item = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "path": file_path,
            "size": size,
            "ext": ext,
            "time": self._now_str(),
        }
        with self._lock:
            self._received_files.insert(0, item)
        return item

    def _record_received_text(self, text: str) -> Dict[str, Any]:
        item = {
            "id": uuid.uuid4().hex[:10],
            "text": text,
            "is_url": bool(URL_PATTERN.match(text.strip())),
            "time": self._now_str(),
        }
        with self._lock:
            self._received_texts.insert(0, item)
        return item

    def _get_shared_payload(self) -> Dict[str, Any]:
        with self._lock:
            # Diskte hâlâ mevcut olan dosyaları filtrele
            valid_files = []
            for f in self._shared_files:
                if os.path.isfile(f["path"]):
                    valid_files.append({
                        "id": f["id"],
                        "name": f["name"],
                        "size": os.path.getsize(f["path"]),
                        "time": f["time"],
                    })
            texts = list(self._shared_texts)
        return {
            "files": valid_files,
            "texts": texts,
            "host": socket.gethostname(),
        }

    def _find_shared_file(self, file_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for f in self._shared_files:
                if f["id"] == file_id:
                    return dict(f)
        return None

    def _build_url(self) -> str:
        if not self._running or not self._ip or not self._port:
            return ""
        return f"http://{self._ip}:{self._port}/?t={self._token}"

    # --- Arayüzden Çağrılan Metodlar ---

    def get_network_interfaces(self) -> Dict[str, Any]:
        return {"success": True, "interfaces": _detect_local_ips()}

    def start_server(
        self,
        ip: Optional[str] = None,
        port: int = 0,
        save_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Yerel HTTP aktarım sunucusunu başlatır ve QR kod üretir."""
        with self._lock:
            if save_dir and isinstance(save_dir, str) and save_dir.strip():
                self._save_dir = os.path.abspath(save_dir.strip())

        if self._running:
            self.stop_server()

        interfaces = _detect_local_ips()
        chosen_ip = (ip or "").strip() or (interfaces[0]["ip"] if interfaces else "127.0.0.1")

        try:
            bind_port = int(port) if port else 0
        except (TypeError, ValueError):
            bind_port = 0

        try:
            # Tüm arayüzlerde (0.0.0.0) dinle ki seçilen IP üzerinden erişim sorunsuz olsun
            server = _TransferHTTPServer(("0.0.0.0", bind_port), _TransferRequestHandler, self)
            actual_port = server.server_address[1]
            token = secrets.token_urlsafe(12)
            url = f"http://{chosen_ip}:{actual_port}/?t={token}"
            qr_data_url = _generate_qr_data_url(url)

            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.4}, daemon=True)
            thread.start()

            with self._lock:
                self._server = server
                self._thread = thread
                self._running = True
                self._ip = chosen_ip
                self._port = actual_port
                self._token = token
                self._qr_data_url = qr_data_url

            return self.get_status()
        except Exception as e:
            return {"success": False, "error": f"Sunucu başlatılamadı: {str(e)}"}

    def stop_server(self) -> Dict[str, Any]:
        """Çalışan aktarım sunucusunu durdurur."""
        with self._lock:
            server = self._server
            self._server = None
            self._thread = None
            self._running = False
            self._port = 0
            self._qr_data_url = ""

        if server is not None:
            try:
                server.shutdown()
            except Exception:
                pass
            try:
                server.server_close()
            except Exception:
                pass

        return self.get_status()

    def regenerate_token(self) -> Dict[str, Any]:
        """Mevcut oturum anahtarını ve QR kodunu yeniler."""
        with self._lock:
            if not self._running:
                return {"success": False, "error": "Sunucu çalışmıyor."}
            self._token = secrets.token_urlsafe(12)
            url = self._build_url()
            self._qr_data_url = _generate_qr_data_url(url)
        return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        """Sunucu durumu, QR verisi ve çift yönlü aktarım listelerini döner."""
        with self._lock:
            total_bytes = sum(int(f.get("size", 0)) for f in self._received_files)
            return {
                "success": True,
                "running": self._running,
                "ip": self._ip,
                "port": self._port,
                "url": self._build_url(),
                "qr_data_url": self._qr_data_url,
                "save_dir": self._save_dir,
                "interfaces": _detect_local_ips(),
                "received_files": list(self._received_files),
                "received_texts": list(self._received_texts),
                "shared_files": list(self._shared_files),
                "shared_texts": list(self._shared_texts),
                "total_received_bytes": total_bytes,
            }

    def select_save_folder(self) -> Dict[str, Any]:
        """Gelen dosyalar için klasör seçme diyaloğunu açar."""
        if not webview or not webview.windows:
            return {"success": False, "error": "Pencere referansı bulunamadı."}
        try:
            folder = webview.windows[0].create_file_dialog(
                webview.FOLDER_DIALOG,
                directory=self._save_dir if os.path.isdir(self._save_dir) else os.path.expanduser("~"),
            )
            if not folder:
                return {"success": False, "cancelled": True}
            chosen = folder if isinstance(folder, str) else folder[0]
            with self._lock:
                self._save_dir = os.path.abspath(chosen)
            return {"success": True, "save_dir": self._save_dir}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_save_folder(self) -> Dict[str, Any]:
        """Kayıt klasörünü Windows Gezgini'nde açar."""
        try:
            os.makedirs(self._save_dir, exist_ok=True)
            os.startfile(self._save_dir)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_file(self, path: str) -> Dict[str, Any]:
        """Gelen dosyayı varsayılan uygulama ile açar."""
        try:
            if not path or not os.path.isfile(path):
                return {"success": False, "error": "Dosya bulunamadı."}
            os.startfile(path)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def show_in_folder(self, path: str) -> Dict[str, Any]:
        """Dosyayı Windows Gezgini'nde seçili olarak gösterir."""
        try:
            if not path or not os.path.exists(path):
                return {"success": False, "error": "Dosya bulunamadı."}
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def clear_received_history(self) -> Dict[str, Any]:
        """Gelen dosya ve metin listesini temizler (diskteki dosyalar silinmez)."""
        with self._lock:
            self._received_files.clear()
            self._received_texts.clear()
        return self.get_status()

    # --- PC -> Telefon Paylaşım Metodları ---

    def add_shared_files_dialog(self) -> Dict[str, Any]:
        """Telefona gönderilecek dosyaları seçmek için dosya diyaloğunu açar."""
        if not webview or not webview.windows:
            return {"success": False, "error": "Pencere referansı bulunamadı."}
        try:
            chosen = webview.windows[0].create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=True,
            )
            if not chosen:
                return {"success": False, "cancelled": True}
            paths = [chosen] if isinstance(chosen, str) else list(chosen)
            return self.add_shared_file_paths(paths)
        except Exception as e:
            return {"success": False, "error": str(e)}

    def add_shared_file_paths(self, paths: List[str]) -> Dict[str, Any]:
        """Verilen dosya yollarını telefona paylaşım listesine ekler."""
        added = 0
        with self._lock:
            existing_paths = {f["path"] for f in self._shared_files}
            for p in paths or []:
                abs_p = os.path.abspath(str(p))
                if not os.path.isfile(abs_p) or abs_p in existing_paths:
                    continue
                self._shared_files.insert(0, {
                    "id": uuid.uuid4().hex[:10],
                    "name": os.path.basename(abs_p),
                    "path": abs_p,
                    "size": os.path.getsize(abs_p),
                    "time": self._now_str(),
                })
                existing_paths.add(abs_p)
                added += 1
        res = self.get_status()
        res["added"] = added
        return res

    def remove_shared_file(self, file_id: str) -> Dict[str, Any]:
        with self._lock:
            self._shared_files = [f for f in self._shared_files if f["id"] != file_id]
        return self.get_status()

    def clear_shared_files(self) -> Dict[str, Any]:
        with self._lock:
            self._shared_files.clear()
        return self.get_status()

    def send_text_to_phone(self, text: str) -> Dict[str, Any]:
        """PC'den telefona metin veya link paylaşır."""
        cleaned = (text or "").strip()
        if not cleaned:
            return {"success": False, "error": "Metin boş olamaz."}
        if len(cleaned.encode("utf-8")) > MAX_TEXT_BYTES:
            return {"success": False, "error": "Metin boyutu çok büyük."}
        item = {
            "id": uuid.uuid4().hex[:10],
            "text": cleaned,
            "is_url": bool(URL_PATTERN.match(cleaned)),
            "time": self._now_str(),
        }
        with self._lock:
            self._shared_texts.insert(0, item)
        res = self.get_status()
        res["item"] = item
        return res

    def remove_shared_text(self, text_id: str) -> Dict[str, Any]:
        with self._lock:
            self._shared_texts = [t for t in self._shared_texts if t["id"] != text_id]
        return self.get_status()

    def clear_shared_texts(self) -> Dict[str, Any]:
        with self._lock:
            self._shared_texts.clear()
        return self.get_status()

    # --- Pano ve Tarayıcı Yardımcıları ---

    def copy_text_to_clipboard(self, text: str) -> Dict[str, Any]:
        """Metni Windows panosuna kopyalar."""
        try:
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            app.clipboard().setText(str(text or ""))
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_clipboard_text(self) -> Dict[str, Any]:
        """Windows panosundaki metni okur."""
        try:
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            txt = app.clipboard().text() or ""
            return {"success": True, "text": txt}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def open_url_in_browser(self, url: str) -> Dict[str, Any]:
        """HTTP/HTTPS bağlantısını varsayılan tarayıcıda açar."""
        cleaned = (url or "").strip()
        if not URL_PATTERN.match(cleaned):
            return {"success": False, "error": "Geçerli bir HTTP/HTTPS adresi değil."}
        try:
            webbrowser.open(cleaned)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
