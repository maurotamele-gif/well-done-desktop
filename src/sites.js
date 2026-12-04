// Endereços de cada sistema. Podem ser sobrepostos com variáveis de ambiente (WD_URL_GESTAO, etc.)
// ou com um ficheiro sites.json em %APPDATA%\WellDone (ex.: {"portal":"https://..."}).
module.exports = {
  gestao: { name: "Gestão", desc: "Encomendas, orçamentos, pagamentos, despesas e clientes", url: process.env.WD_URL_GESTAO || "https://well-done-gestao-production.up.railway.app", offlinePath: "/offline" },
  central: { name: "Central de Publicações", desc: "Publicações no Instagram, Facebook e TikTok", url: process.env.WD_URL_CENTRAL || "https://shimmering-empathy-production-7843.up.railway.app", offlinePath: null },
  portal: { name: "Portal", desc: "Acesso geral aos sistemas Well Done", url: process.env.WD_URL_PORTAL || "https://well-done-portal-production.up.railway.app", offlinePath: null },
};
