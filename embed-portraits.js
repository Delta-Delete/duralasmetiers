// L'atelier est la seule destination externe autorisée. Il transmet sa propre hauteur.
export function openPortraits({ iframe, errorBox, adminAtelier, postResize }) {
  const adminOrigin = new URL(adminAtelier).origin;
  const hosts = ["https://www.lemondededuralas.org", "https://lemondededuralas.org"];
  let shown = 0;
  function relay(height) {
    if (!Number.isSafeInteger(height) || height < 320 || height > 16000) return;
    if (Math.abs(height - shown) < 2) return;
    shown = height;
    iframe.style.height = height + "px";
    for (const host of hosts)
      postResize(height, host);
  }
  let ready = false;
  window.addEventListener("message", event => {
    if (event.origin !== adminOrigin || event.source !== iframe.contentWindow ||
        event.data?.type !== "duralas-admin:resize") return;
    const height = event.data.height;
    if (!Number.isSafeInteger(height) || height < 320 || height > 16000) return;
    if (!ready) shown = 0;
    ready = true;
    errorBox.style.display = "none";
    relay(height);
  });
  iframe.title = "Atelier des portraits Dùralas";
  iframe.style.height = "440px";
  iframe.setAttribute("sandbox", "allow-scripts allow-same-origin allow-downloads allow-popups allow-popups-to-escape-sandbox allow-modals");
  iframe.src = adminAtelier + "?embed=metiers";
  setTimeout(() => {
    if (ready) return;
    iframe.style.height = "360px";
    errorBox.replaceChildren(document.createTextNode("L’atelier ne répond pas encore. "));
    const link = document.createElement("a");
    link.href = adminAtelier;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Ouvrir l’atelier dans un onglet ↗";
    errorBox.append(link);
    errorBox.style.display = "block";
    // La réserve couvre le message et le lien sans imposer de mesure cross-origin.
    relay(440);
    // relay() ajuste l'iframe ; laisser une place distincte au message.
    iframe.style.height = "360px";
  }, 12000);
}
