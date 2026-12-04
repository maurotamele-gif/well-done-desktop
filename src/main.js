const { app, BrowserWindow, Menu, shell } = require("electron");
const path = require("path");
const fs = require("fs");
const SITES = require("./sites");

// O site vem do argumento --site=... ou do ficheiro site.json colocado ao lado do programa (gerado no build).
function pickSite() {
  const arg = process.argv.find((a) => a.startsWith("--site="));
  if (arg) return arg.slice(7);
  try { return JSON.parse(fs.readFileSync(path.join(__dirname, "site.json"), "utf8")).site; } catch { /* usa a Gestão */ }
  return "gestao";
}
const key = pickSite();
const site = SITES[key] || SITES.gestao;
const origin = new URL(site.url).origin;

// Cada site tem os seus dados (sessão, modo offline) separados.
app.setPath("userData", path.join(app.getPath("appData"), "WellDone-" + key));
if (!app.requestSingleInstanceLock()) app.quit();

let win;
function failPage(url, desc) {
  const offlineBtn = site.offlinePath ? `<a class="b" href="${origin}${site.offlinePath}">Abrir o modo offline</a>` : "";
  return "data:text/html;charset=utf-8," + encodeURIComponent(`<!doctype html><meta charset="utf-8"><title>Sem ligação</title>
<body style="font-family:system-ui;background:#fff;color:#1b1915;text-align:center;padding:14vh 24px">
<h2>Sem ligação à internet</h2><p style="color:#6b665b">${desc || ""}</p>
<p><a class="b" href="${url}">Tentar de novo</a> ${offlineBtn}</p>
<style>.b{display:inline-block;margin:6px;padding:10px 18px;border-radius:10px;background:#dc2626;color:#fff;text-decoration:none;font-weight:600}</style>`);
}

function create() {
  win = new BrowserWindow({
    width: 1280, height: 820, minWidth: 380, minHeight: 560,
    title: site.name, icon: path.join(__dirname, "..", "build", "icon.ico"), backgroundColor: "#ffffff", autoHideMenuBar: false,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: true },
  });
  const menu = [
    { label: "Aplicação", submenu: [
      { label: "Início", accelerator: "CmdOrCtrl+H", click: () => win.loadURL(site.url) },
      ...(site.offlinePath ? [{ label: "Modo offline (preencher sem internet)", accelerator: "CmdOrCtrl+Shift+O", click: () => win.loadURL(origin + site.offlinePath) }] : []),
      { type: "separator" }, { label: "Recarregar", accelerator: "CmdOrCtrl+R", click: () => win.webContents.reload() },
      { label: "Ecrã inteiro", accelerator: "F11", click: () => win.setFullScreen(!win.isFullScreen()) },
      { type: "separator" }, { role: "quit", label: "Sair" },
    ] },
    { label: "Editar", submenu: [{ role: "undo", label: "Anular" }, { role: "redo", label: "Refazer" }, { type: "separator" }, { role: "cut", label: "Cortar" }, { role: "copy", label: "Copiar" }, { role: "paste", label: "Colar" }, { role: "selectAll", label: "Seleccionar tudo" }] },
    { label: "Ver", submenu: [{ role: "zoomIn", label: "Aumentar" }, { role: "zoomOut", label: "Diminuir" }, { role: "resetZoom", label: "Tamanho normal" }] },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(menu));

  // Ligações para fora do site abrem no navegador do Windows.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (new URL(url).origin === origin) return { action: "allow" };
    shell.openExternal(url); return { action: "deny" };
  });
  win.webContents.on("will-navigate", (e, url) => {
    if (url.startsWith("data:")) return;
    if (new URL(url).origin !== origin) { e.preventDefault(); shell.openExternal(url); }
  });
  // Sem internet: o service worker do site serve o modo offline; senão mostra uma página simples.
  win.webContents.on("did-fail-load", (_e, code, desc, url, isMain) => {
    if (!isMain || code === -3) return;
    win.loadURL(failPage(url.startsWith("data:") ? site.url : url, desc));
  });
  win.loadURL(site.url);
}

app.on("second-instance", () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.whenReady().then(create);
app.on("window-all-closed", () => app.quit());
