/* BioSchool ID: المبيانات ديال صفحة الإحصائيات (Chart.js). */
(function () {
  "use strict";
  if (!window.Chart) return;
  const G = JSON.parse(document.getElementById("stats-donnees").textContent);
  const T = JSON.parse(document.getElementById("stats-textes").textContent);
  const rtl = document.dir === "rtl";
  const css = getComputedStyle(document.querySelector(".viz"));
  const c = (v) => css.getPropertyValue(v).trim();
  // الألوان: الأقسام كياخدو نفس اللون ديما (حسب الترتيب ديالهم)، والحالة (في الوقت/متأخر/غائب) عندها ألوانها
  const SERIES = [c("--s1"), c("--s2"), c("--s3"), c("--s4")];
  const SURFACE = "#ffffff", GRILLE = c("--grille"), TEXTE = "#6A748C";

  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.font.size = 12;
  Chart.defaults.color = TEXTE;
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.plugins.legend.rtl = rtl;
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.tooltip.rtl = rtl;
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.backgroundColor = "#0D1526";

  const grille = { color: GRILLE, drawTicks: false };
  const axeX = (extra) => Object.assign({ reverse: rtl, grid: { display: false }, border: { color: GRILLE } }, extra || {});
  const axeY = (extra) => Object.assign({ position: rtl ? "right" : "left", grid: grille, border: { display: false },
                                           ticks: { padding: 8 } }, extra || {});
  const pct = (v) => v + "%";
  Chart.defaults.layout.padding = { left: 22, right: 22 };
  const basPct = (vals) => (vals.length ? Math.min(80, Math.max(0, Math.floor((Math.min(...vals) - 5) / 10) * 10)) : 0);

  function tableau(id, entetes, lignes) {         // العرض ديال الجدول (للقراءة بلا ألوان)
    const t = document.getElementById(id);
    if (!t) return;
    const th = entetes.map((e) => `<th>${e}</th>`).join("");
    t.innerHTML = `<thead><tr>${th}</tr></thead><tbody></tbody>`;
    const tb = t.querySelector("tbody");
    lignes.forEach((l) => {
      const tr = document.createElement("tr");
      l.forEach((v) => { const td = document.createElement("td"); td.textContent = v == null ? "–" : v; tr.appendChild(td); });
      tb.appendChild(tr);
    });
  }

  // 1. نسبة الحضور كل أسبوع، خط لكل قسم
  const tous = G.classes.flatMap((k) => k.taux).filter((v) => v != null);
  const minY = basPct(tous);
  new Chart(document.getElementById("g-classes"), {
    type: "line",
    data: { labels: G.semaines, datasets: G.classes.map((k, i) => ({
      label: k.nom, data: k.taux, borderColor: SERIES[i % 4], backgroundColor: SERIES[i % 4],
      borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, pointHoverBorderWidth: 2, pointHoverBorderColor: SURFACE,
      tension: 0.25, spanGaps: true })) },
    options: {
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "top", align: "start" },
                 tooltip: { callbacks: { title: (it) => `${T.semaine} ${it[0].label}`, label: (x) => ` ${x.dataset.label}: ${x.parsed.y}%` } } },
      scales: { x: axeX({ ticks: { maxRotation: 0, autoSkipPadding: 14 } }), y: axeY({ min: minY, max: 100, ticks: { callback: pct, padding: 8 } }) },
    },
  });
  tableau("t-classes", [T.semaine].concat(G.classes.map((k) => k.nom)),
          G.semaines.map((s, i) => [s].concat(G.classes.map((k) => (k.taux[i] == null ? null : k.taux[i] + "%")))));

  // 2. الدخول حسب القسم: في الوقت / متأخر / غائب (بالنسبة المئوية)
  const R = G.repartition;
  const totaux = R.classes.map((_n, i) => R.a_l_heure[i] + R.retard[i] + R.absent[i]);
  const enPct = (arr) => arr.map((v, i) => (totaux[i] ? Math.round(1000 * v / totaux[i]) / 10 : 0));
  const etats = [["a_l_heure", c("--bon")], ["retard", c("--attention")], ["absent", c("--critique")]];
  new Chart(document.getElementById("g-repartition"), {
    type: "bar",
    data: { labels: R.classes, datasets: etats.map(([cle, couleur]) => ({
      label: T[cle], data: enPct(R[cle]), brut: R[cle], backgroundColor: couleur,
      borderColor: SURFACE, borderWidth: { top: 0, bottom: 0, left: 1, right: 1 }, borderSkipped: false, borderRadius: 4,
      barPercentage: 0.6, categoryPercentage: 0.9 })) },
    options: {
      indexAxis: "y",
      plugins: { legend: { position: "top", align: "start" },
                 tooltip: { callbacks: { label: (x) => ` ${x.dataset.label}: ${x.parsed.x}% (${x.dataset.brut[x.dataIndex]})` } } },
      scales: { x: axeX({ stacked: true, min: 0, max: 100, grid: grille, ticks: { callback: pct } }),
                y: axeY({ stacked: true, grid: { display: false } }) },
    },
  });
  tableau("t-repartition", [T.classe, T.a_l_heure, T.retard, T.absent],
          R.classes.map((n, i) => [n, R.a_l_heure[i], R.retard[i], R.absent[i]]));

  // 3 و 4. كل شهر: ساعات الغياب، وعدد التأخرات (جوج مبيانات، ماشي محور مزدوج)
  function barresMois(id, valeurs, unite) {
    new Chart(document.getElementById(id), {
      type: "bar",
      data: { labels: G.mois, datasets: [{ label: unite, data: valeurs, backgroundColor: SERIES[0], borderRadius: 4,
                                           borderSkipped: "start", maxBarThickness: 36 }] },
      options: {
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (x) => ` ${x.parsed.y} ${unite}` } } },
        scales: { x: axeX(), y: axeY({ beginAtZero: true, ticks: { precision: 0, padding: 8 } }) },
      },
    });
  }
  barresMois("g-heures", G.heures_mois, T.heures);
  barresMois("g-retards", G.retards_mois, T.retards);

  // 5. وقت الوصول: كل عمود = دقيقة. من بعد الهامش = متأخر (لون «انتباه» + الشرح فالـ legend)
  const A = G.arrivees;
  const libelle = (m) => (m === A.minutes[0] ? "≤" + m : m > 0 ? "+" + m : String(m));
  const aTemps = A.nombre.map((n, i) => (A.minutes[i] <= A.marge ? n : null));
  const enRetard = A.nombre.map((n, i) => (A.minutes[i] > A.marge ? n : null));
  new Chart(document.getElementById("g-arrivees"), {
    type: "bar",
    data: { labels: A.minutes.map(libelle), datasets: [
      { label: T.a_l_heure, data: aTemps, backgroundColor: SERIES[0], borderRadius: 4, borderSkipped: "start", grouped: false },
      { label: T.retard, data: enRetard, backgroundColor: c("--attention"), borderRadius: 4, borderSkipped: "start", grouped: false }] },
    options: {
      plugins: { legend: { position: "top", align: "start" },
                 tooltip: { callbacks: {
                   title: (it) => { const m = A.minutes[it[0].dataIndex];
                     return m < 0 ? `${-m} ${T.minutes} ${T.avant}` : `${m} ${T.minutes} ${T.apres}`; },
                   label: (x) => ` ${x.parsed.y} ${T.eleves}` } } },
      scales: { x: axeX({ ticks: { maxRotation: 0, autoSkipPadding: 8 } }), y: axeY({ beginAtZero: true, ticks: { precision: 0, padding: 8 } }) },
    },
  });

  // 6. ساعات الغياب حسب التلميذ (من الكثير للقليل)
  const E = G.eleves;
  const zoneEleves = document.getElementById("g-eleves");
  if (!E.noms.length) {
    zoneEleves.parentElement.innerHTML = `<div class="vide"><i class="bi bi-emoji-smile"></i>${T.aucune}</div>`;
  } else {
    new Chart(zoneEleves, {
      type: "bar",
      data: { labels: E.noms, datasets: [{ label: T.heures, data: E.heures, backgroundColor: SERIES[0], borderRadius: 4,
                                           borderSkipped: "start", maxBarThickness: 26 }] },
      options: {
        indexAxis: "y",
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (x) => ` ${x.parsed.x} ${T.heures}` } } },
        scales: { x: axeX({ beginAtZero: true, grid: grille, ticks: { precision: 0 } }), y: axeY({ grid: { display: false } }) },
      },
    });
  }

  // 7. حضور الأساتذة كل أسبوع (سلسلة وحدة: العنوان كيسميها، بلا legend)
  const tp = G.profs.filter((v) => v != null);
  new Chart(document.getElementById("g-profs"), {
    type: "line",
    data: { labels: G.semaines, datasets: [{ label: T.profs, data: G.profs, borderColor: c("--s7"), backgroundColor: c("--s7"),
      borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, pointHoverBorderColor: SURFACE, pointHoverBorderWidth: 2,
      tension: 0.25, spanGaps: true }] },
    options: {
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { display: false },
                 tooltip: { callbacks: { title: (it) => `${T.semaine} ${it[0].label}`, label: (x) => ` ${x.parsed.y}%` } } },
      scales: { x: axeX({ ticks: { maxRotation: 0, autoSkipPadding: 14 } }),
                y: axeY({ min: basPct(tp), max: 100, ticks: { callback: pct, padding: 8 } }) },
    },
  });
})();
