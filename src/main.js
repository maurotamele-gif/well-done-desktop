const { app, BrowserWindow, Menu, shell } = require("electron");
const path = require("path");
const fs = require("fs");
const SITES = require("./sites");

// Datas e números no formato português (DD/MM/AAAA)
app.commandLine.appendSwitch("lang", "pt-PT");
// Identidade da aplicação no Windows: necessária para afixar na barra de tarefas com o ícone certo
app.setAppUserModelId("mz.welldone.desktop");
app.setPath("userData", path.join(app.getPath("appData"), "WellDone"));
if (!app.requestSingleInstanceLock()) app.quit();

// Endereços personalizados (opcional): %APPDATA%\WellDone\sites.json  →  {"portal":"https://..."}
try {
  const o = JSON.parse(fs.readFileSync(path.join(app.getPath("userData"), "sites.json"), "utf8"));
  for (const k of Object.keys(SITES)) if (typeof o[k] === "string" && /^https:\/\//.test(o[k])) SITES[k].url = o[k].replace(/\/$/, "");
} catch { /* sem personalização */ }

const origins = Object.values(SITES).map((s) => new URL(s.url).origin);
const isOurs = (u) => { try { return origins.includes(new URL(u).origin); } catch { return false; } };

let win;
function failPage(url, desc) {
  const g = SITES.gestao;
  return "data:text/html;charset=utf-8," + encodeURIComponent(`<!doctype html><meta charset="utf-8"><title>Sem ligação</title>
<body style="font-family:system-ui;background:#fff;color:#1b1915;text-align:center;padding:14vh 24px">
<h2>Sem ligação à internet</h2><p style="color:#6b665b">${String(desc || "").replace(/</g, "")}</p>
<p><a class="b" href="${url}">Tentar de novo</a> <a class="b" href="${g.url}${g.offlinePath}">Acesso offline</a></p>
<style>.b{display:inline-block;margin:6px;padding:10px 18px;border-radius:10px;background:#dc2626;color:#fff;text-decoration:none;font-weight:600}</style>`);
}

function create() {
  win = new BrowserWindow({
    width: 1280, height: 820, minWidth: 380, minHeight: 560, title: "Well Done",
    icon: path.join(__dirname, "..", "build", "icon.ico"), backgroundColor: "#ffffff",
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: true },
  });
  const go = (u) => win.loadURL(u);
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: "Sistemas", submenu: [
      { label: "Início (Portal)", accelerator: "CmdOrCtrl+H", click: () => go(SITES.portal.url) },
      { type: "separator" },
      { label: "Gestão", accelerator: "CmdOrCtrl+1", click: () => go(SITES.gestao.url) },
      { label: "Central de Publicações", accelerator: "CmdOrCtrl+2", click: () => go(SITES.central.url) },
      { label: "Portal", accelerator: "CmdOrCtrl+3", click: () => go(SITES.portal.url) },
      { type: "separator" },
      { label: "Modo offline (Gestão)", accelerator: "CmdOrCtrl+Shift+O", click: () => go(SITES.gestao.url + SITES.gestao.offlinePath) },
      { type: "separator" },
      { label: "Recarregar", accelerator: "CmdOrCtrl+R", click: () => win.webContents.reload() },
      { label: "Ecrã inteiro", accelerator: "F11", click: () => win.setFullScreen(!win.isFullScreen()) },
      { role: "quit", label: "Sair" },
    ] },
    { label: "Editar", submenu: [{ role: "undo", label: "Anular" }, { role: "redo", label: "Refazer" }, { type: "separator" }, { role: "cut", label: "Cortar" }, { role: "copy", label: "Copiar" }, { role: "paste", label: "Colar" }, { role: "selectAll", label: "Seleccionar tudo" }] },
    { label: "Ver", submenu: [{ role: "zoomIn", label: "Aumentar" }, { role: "zoomOut", label: "Diminuir" }, { role: "resetZoom", label: "Tamanho normal" }] },
  ]));
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (isOurs(url)) return { action: "allow" };
    shell.openExternal(url); return { action: "deny" };
  });
  win.webContents.on("will-navigate", (e, url) => {
    if (url.startsWith("data:") || url.startsWith("file:") || isOurs(url)) return;
    e.preventDefault(); shell.openExternal(url);
  });
  win.webContents.on("page-title-updated", () => {});
  win.webContents.on("did-fail-load", (_e, code, desc, url, isMain) => {
    if (!isMain || code === -3 || url.startsWith("data:") || url.startsWith("file:")) return;
    go(failPage(url, desc));
  });
  go(SITES.portal.url);
}

app.on("second-instance", () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.whenReady().then(create);
app.on("window-all-closed", () => app.quit());
