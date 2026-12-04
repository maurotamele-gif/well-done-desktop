// Endereços de cada sistema. Podem ser sobrepostos com variáveis de ambiente (WD_URL_GESTAO, etc.).
module.exports = {
  gestao: { name: "Well Done · Gestão", url: process.env.WD_URL_GESTAO || "https://well-done-gestao-production.up.railway.app", offlinePath: "/offline" },
  central: { name: "Well Done · Central", url: process.env.WD_URL_CENTRAL || "https://shimmering-empathy-production-7843.up.railway.app", offlinePath: null },
  portal: { name: "Well Done · Portal", url: process.env.WD_URL_PORTAL || "https://well-done-portal-production.up.railway.app", offlinePath: null },
};
