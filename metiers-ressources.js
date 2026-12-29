(function () {
  const tiers = [
    "Novice (0 à 40 p.m)",
    "Apprenti (41 à 80 p.m)",
    "Compagnon (81 à 120 p.m)",
    "Expert (121 à 160 p.m)",
    "Maître (161 à 200 p.m)"
  ];

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function renderCell(value) {
    if (Array.isArray(value)) {
      return `<div class="res-lines">${value.map(line => `<div>${escapeHtml(line)}</div>`).join("")}</div>`;
    }
    if (value === "/") {
      return `<span class="quest-empty">/</span>`;
    }
    return escapeHtml(value);
  }

  function renderValues(resource) {
    return resource.values.map(value => `<td>${renderCell(value)}</td>`).join("");
  }

  function renderTable({ heading, nameClass, resources, bonusText }, single) {
    // Une fiche ciblée par ?res=… omet la colonne des noms.
    const nameHeader = single ? "" : `<th>${escapeHtml(heading)}</th>
              `;
    const columnCount = single ? tiers.length : tiers.length + 1;
    const rows = single
      ? `<tr>
              ${renderValues(single)}
            </tr>`
      : resources.map(resource => `
              <tr>
                <td class="${escapeHtml(nameClass)}">${escapeHtml(resource.label)}</td>
                ${renderValues(resource)}
              </tr>
            `).join("");

    return `
        <div class="quest-accordion">
          <table class="quest-table quest-table-ressources quest-table-fusion">
            <tr>
              ${nameHeader}${tiers.map(t => `<th>${escapeHtml(t)}</th>`).join("")}
            </tr>
            ${rows}
            <tr>
              <td colspan="${columnCount}" class="bonus-row">${escapeHtml(bonusText)}</td>
            </tr>
          </table>
        </div>
      `;
  }

  const app = document.getElementById("app");
  const data = JSON.parse(document.getElementById("ressources-data").textContent);
  const params = new URLSearchParams(window.location.search);
  const key = (params.get("res") || "").toLowerCase();

  if (!key) {
    app.innerHTML = renderTable(data);
    return;
  }

  const normalizedKey = data.aliases[key] || key;
  const resource = data.resources.find(item => item.key === normalizedKey);
  app.innerHTML = resource ? renderTable(data, resource) : `<p>${escapeHtml(data.notFound)}</p>`;
})();
