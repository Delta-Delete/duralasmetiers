(() => {
  "use strict";

  const mode = document.currentScript.dataset.mode;
  const iframe = document.getElementById("embed-frame");
  const errorBox = document.getElementById("embed-error");
  const params = new URLSearchParams(location.search);
  const page = params.get("page");
  const max = Math.max(120, parseInt(params.get("max") || "800", 10) || 800);
  const fitMax = mode === "fitmax";

  function showError(text) {
    errorBox.style.display = "block";
    errorBox.textContent = text;
  }

  async function getGlobalVersion() {
    try {
      const res = await fetch("./version.json", { cache: "no-store" });
      if (!res.ok) return Date.now();
      const data = await res.json();
      const version = data.version || Date.now();
      // GitHub Pages actualise cet en-tête à chaque publication. Sans lui,
      // la valeur explicite du manifeste reste utilisable telle quelle.
      const published = Date.parse(res.headers.get("Last-Modified"));
      return Number.isFinite(published) ? version + "-" + published : version;
    } catch {
      return Date.now();
    }
  }

  function withVersion(url, version) {
    const sep = url.includes("?") ? "&" : "?";
    return url + sep + "_embedv=" + encodeURIComponent(version);
  }

  function postResize(height, origin = "*") {
    window.parent.postMessage({ type: "duralasmetiers:resize", height }, origin);
  }

  function getInnerDoc() {
    return iframe.contentDocument;
  }

  // La hauteur de défilement peut inclure celle de l'iframe dans un spoiler.
  // Le mode automatique mesure donc le bas du contenu, marges comprises.
  function getContentHeight() {
    const doc = getInnerDoc();
    const win = iframe.contentWindow;
    if (!doc?.body || !win) return 0;

    const roots = ["[data-embed-root]", ".quest-accordion", ".metier-page", ".page", "main"]
      .map(selector => doc.querySelector(selector)).filter(Boolean);
    const elements = roots.length ? roots : Array.from(doc.body.children)
      .filter(el => !el.matches("script, style, link, meta, title, base"));

    const scrollY = win.scrollY || doc.documentElement.scrollTop || doc.body.scrollTop || 0;
    let height = 0;
    for (const element of elements) {
      const rect = element.getBoundingClientRect();
      if (!rect.width && !rect.height) continue;
      const margin = parseFloat(win.getComputedStyle(element).marginBottom) || 0;
      height = Math.max(height, rect.bottom + scrollY + margin);
    }
    return Math.ceil(height || doc.body.getBoundingClientRect().height) + 2;
  }

  function getInnerHeight() {
    const doc = getInnerDoc();
    if (!doc?.body) return 0;
    const body = doc.body;
    const html = doc.documentElement;
    return Math.max(
      body.scrollHeight, body.offsetHeight, body.clientHeight,
      html.scrollHeight, html.offsetHeight, html.clientHeight
    );
  }

  // Fitmax doit pouvoir rétrécir après fermeture des volets. La mesure se fait
  // à hauteur minimale, puis on rétablit le défilement si le plafond est dépassé.
  function fitToMax() {
    const oldHeight = iframe.style.height;
    const oldScrolling = iframe.getAttribute("scrolling");
    const oldOverflow = iframe.style.overflow;
    iframe.setAttribute("scrolling", "no");
    iframe.style.overflow = "hidden";
    iframe.style.height = "1px";

    const contentHeight = getInnerHeight();
    if (!contentHeight) {
      iframe.style.height = oldHeight;
      iframe.setAttribute("scrolling", oldScrolling);
      iframe.style.overflow = oldOverflow;
      return 0;
    }
    const height = Math.min(contentHeight, max);
    iframe.style.height = height + "px";
    if (contentHeight > max) {
      iframe.setAttribute("scrolling", "auto");
      iframe.style.overflow = "auto";
    }
    return height;
  }

  let lastHeight = 0;
  function sendHeight() {
    // Un spoiler fermé peut conserver son innerWidth malgré une iframe masquée.
    if (window.innerWidth < 20 || iframe.offsetWidth === 0) return;
    const height = fitMax ? fitToMax() : getContentHeight();
    if (!height || Math.abs(height - lastHeight) < (fitMax ? 1 : 2)) return;
    lastHeight = height;
    if (!fitMax) iframe.style.height = height + "px";
    postResize(height);
  }

  const delays = fitMax ? [20, 80, 180, 350, 700] : [40, 120, 300, 700];
  let pendingFrame = false;
  let timers = [];
  function scheduleHeightChecks() {
    // Une rafale de modifications (Tout ouvrir) ne programme qu'une mesure
    // immédiate et une série de contrôles pour les images et polices tardives.
    if (pendingFrame) return;
    pendingFrame = true;
    timers.forEach(clearTimeout);
    timers = delays.map(delay => setTimeout(sendHeight, delay));
    requestAnimationFrame(() => {
      pendingFrame = false;
      sendHeight();
    });
  }

  let observedDocument;
  let resizeObserver;
  let mutationObserver;
  function installObservers() {
    const doc = getInnerDoc();
    if (!doc?.body || observedDocument === doc) return;
    observedDocument = doc;
    resizeObserver?.disconnect();
    mutationObserver?.disconnect();

    if (window.ResizeObserver) {
      resizeObserver = new ResizeObserver(scheduleHeightChecks);
      resizeObserver.observe(doc.body);
      resizeObserver.observe(doc.documentElement);
    }
    // Capturer aussi les volets et images ajoutés après l'initialisation.
    doc.addEventListener("toggle", scheduleHeightChecks, true);
    doc.addEventListener("load", scheduleHeightChecks, true);
    doc.addEventListener("error", scheduleHeightChecks, true);
    doc.fonts?.ready.then(scheduleHeightChecks).catch(() => {});

    const options = { childList: true, subtree: true, attributes: true };
    if (!fitMax) options.attributeFilter = ["open", "style", "class"];
    mutationObserver = new MutationObserver(scheduleHeightChecks);
    mutationObserver.observe(doc.body, options);

    // La réduction temporaire à 1 px en mode fitmax émet elle-même un resize.
    if (!fitMax) iframe.contentWindow.addEventListener("resize", scheduleHeightChecks);
    window.addEventListener("resize", scheduleHeightChecks);
    window.addEventListener("pageshow", scheduleHeightChecks);
    document.addEventListener("visibilitychange", scheduleHeightChecks);
    scheduleHeightChecks();
  }

  async function openPage() {
    if (!page) return showError("Aucune page à afficher.");

    const adminAtelier = "https://adminavatars.duralasavatars.workers.dev/editeur/";
    if (mode === "auto" && page === adminAtelier) {
      const { openPortraits } = await import("./embed-portraits.js?v=d299b70b647d");
      openPortraits({ iframe, errorBox, adminAtelier, postResize });
      return;
    }

    let target;
    try {
      target = new URL(page, location.href);
    } catch {
      return showError("URL externe refusée.");
    }
    if (target.origin !== location.origin || /^https?:\/\//i.test(page) || page.startsWith("//")) {
      return showError("URL externe refusée.");
    }

    if (mode === "auto") {
      const journalRaccord = target.pathname === "/Smilodon/Journal/Memoires-raccord-test.html";
      if (journalRaccord || target.pathname === "/Smilodon/Journal/Memoires-couverture-test.html") {
        const { openJournal } = await import("./embed-journal.js?v=aba95291254f");
        openJournal({ iframe, page, target, journalRaccord, getInnerDoc, installObservers, sendHeight });
        return;
      }
    }

    const journalPreview = mode === "auto" && target.pathname === "/Smilodon/Journal/Memoires-de-Vahresh.html";
    const src = journalPreview ? page : withVersion(page, await getGlobalVersion());
    if (mode !== "scroll") iframe.addEventListener("load", installObservers);
    if (fitMax) {
      window.addEventListener("message", event => {
        if (event.source !== window.parent || event.data?.type !== "duralasmetiers:requestResize") return;
        if (observedDocument) scheduleHeightChecks();
      });
    }
    iframe.src = src;
  }

  openPage().catch(() => showError("Impossible de charger la page."));
})();
