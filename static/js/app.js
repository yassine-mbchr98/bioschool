/* BioSchool ID: الإشعارات ديال الباب، القبول والرفض بلا ما تتعاود الصفحة، والمبيان. */
(function () {
  "use strict";
  const T = JSON.parse(document.getElementById("textes-js").textContent);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const toasts = document.getElementById("toasts");

  // ---------------------------------------------------------------- رسائل Django (حفظ، حذف...)
  document.querySelectorAll(".toast-msg").forEach((t) => setTimeout(() => t.remove(), 5000));

  // ---------------------------------------------------------------- تأكيد الحذف
  document.querySelectorAll("form[data-confirmer]").forEach((f) =>
    f.addEventListener("submit", (e) => { if (!confirm(f.dataset.confirmer)) e.preventDefault(); }));

  // ---------------------------------------------------------------- المبيان ديال لوحة التحكم
  const donnees = document.getElementById("graphe-donnees");
  if (donnees && window.Chart) {
    const g = JSON.parse(donnees.textContent);
    const ctx = document.getElementById("graphe").getContext("2d");
    const degrade = ctx.createLinearGradient(0, 0, 0, 260);
    degrade.addColorStop(0, "#F6C45F");
    degrade.addColorStop(1, "#E3A33A");
    new Chart(ctx, {
      type: "bar",
      data: { labels: g.classes, datasets: [{ data: g.taux, backgroundColor: degrade, borderRadius: 8, maxBarThickness: 34 }] },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { rtl: document.dir === "rtl", callbacks: { label: (c) => c.parsed.y + " %" } } },
        scales: { y: { beginAtZero: true, ticks: { callback: (v) => v + "%" }, grid: { color: "#EEF1F6" } },
                  x: { reverse: document.dir === "rtl", grid: { display: false } } },
      },
    });
  }

  // ---------------------------------------------------------------- الطلبات قدام الباب (غير الإدارة)
  const url = document.body.dataset.notifications;
  if (!url) return;
  const vues = new Set(JSON.parse(sessionStorage.getItem("demandes-vues") || "[]"));
  let premier = true;

  function texte(d) {
    if (d.type === "absences") {
      const j = T["justif_" + d.justificatif];            // ولي الأمر صيفط المبرر ولا لا
      return T.absences.replace("%n", d.nb_absences) + (j ? ` | ${j}` : "");
    }
    return T.retard.replace("%m", d.minutes_retard);
  }

  function bip() {                                       // صوت صغير ملي كيوصل طلب جديد
    try {
      const a = new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.18].forEach((t) => {
        const o = a.createOscillator(), v = a.createGain();
        o.frequency.value = 880; o.connect(v); v.connect(a.destination);
        v.gain.setValueAtTime(0.12, a.currentTime + t); v.gain.exponentialRampToValueAtTime(0.001, a.currentTime + t + 0.15);
        o.start(a.currentTime + t); o.stop(a.currentTime + t + 0.16);
      });
    } catch (e) { /* المتصفح منع الصوت */ }
  }

  async function decider(id, decision, el) {
    el && el.querySelectorAll("button").forEach((b) => (b.disabled = true));
    const r = await fetch(`/demandes/${id}/${decision}/`, {
      method: "POST", headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" }, credentials: "same-origin",
    });
    if (r.ok) {
      const d = await r.json();
      document.querySelectorAll(`[data-demande="${id}"]`).forEach((x) => x.remove());
      message(d.statut === "accepte" ? T.ouvert.replace("%s", d.eleve) : T.ferme.replace("%s", d.eleve),
              d.statut === "accepte" ? "success" : "warning");
      verifier();
    }
  }

  function boutons(d) {
    return `<div class="d-flex gap-2"><button class="btn btn-accepter btn-sm" data-action="accepter"><i class="bi bi-door-open"></i> ${T.accepter}</button>
            <button class="btn btn-refuser btn-sm" data-action="refuser"><i class="bi bi-x-lg"></i> ${T.refuser}</button></div>`;
  }

  function brancher(el, d) {
    el.querySelectorAll("button[data-action]").forEach((b) => b.addEventListener("click", () => decider(d.id, b.dataset.action, el)));
  }

  function message(txt, genre) {
    const m = document.createElement("div");
    m.className = `toast-msg ${genre}`;
    m.innerHTML = `<i class="bi bi-${genre === "success" ? "check-circle" : "exclamation-triangle"}"></i><span></span>`;
    m.querySelector("span").textContent = txt;
    toasts.prepend(m);
    setTimeout(() => m.remove(), 5000);
  }

  function alerte(d) {                                   // البطاقة اللي كتطلع فوق
    const t = document.createElement("div");
    t.className = "toast-bs";
    t.dataset.demande = d.id;
    t.innerHTML = `<div class="titre"><span class="feu ${d.type === "absences" ? "rouge" : "jaune"}"></span>${T.devant}</div>
                   <p><b></b> <span class="opacity-75"></span><br><small></small></p>${boutons(d)}`;
    t.querySelector("b").textContent = d.eleve;
    t.querySelector("span.opacity-75").textContent = `(${d.classe})`;
    t.querySelector("small").textContent = `${d.heure} | ${texte(d)}`;
    brancher(t, d);
    toasts.prepend(t);
    bip();
    if ("Notification" in window && Notification.permission === "granted" && document.hidden) {
      new Notification("BioSchool ID", { body: `${d.eleve} (${d.classe}): ${texte(d)}`, icon: "/static/img/logo.png" });
    }
  }

  function panneau(liste) {                              // اللائحة ديال لوحة التحكم
    const p = document.getElementById("panneau-attente");
    if (!p) return;
    if (!liste.length) { p.innerHTML = `<div class="vide"><i class="bi bi-door-closed"></i>${T.personne}</div>`; return; }
    p.innerHTML = "";
    liste.forEach((d) => {
      const el = document.createElement("div");
      el.className = "attente-item";
      el.dataset.demande = d.id;
      el.innerHTML = `<span class="feu ${d.type === "absences" ? "rouge" : "jaune"}"></span>
        <div class="info"><b></b><small></small></div><div class="actions">${boutons(d)}</div>`;
      el.querySelector("b").textContent = `${d.eleve} (${d.classe})`;
      el.querySelector("small").textContent = `${d.heure} | ${texte(d)}`;
      brancher(el, d);
      p.appendChild(el);
    });
  }

  // ---------------------------------------------------------------- أستاذ ما جاش لحصة ديالو
  const profsVus = new Set();
  function alerteProf(a) {
    const cle = a.id + "-" + a.arrive;                  // كتعاود تبان ملي كيوصل (متأخر)
    if (profsVus.has(cle)) return;
    profsVus.add(cle);
    let txt = T.prof_texte.replace("%p", a.prof).replace("%m", a.matiere).replace("%d", `${a.debut}–${a.fin}`).replace("%c", a.classe);
    if (a.arrive) txt += " " + T.prof_arrive.replace("%h", a.arrive);
    const t = document.createElement("div");
    t.className = "toast-bs";
    t.innerHTML = `<div class="titre"><span class="feu ${a.arrive ? "jaune" : "rouge"}"></span>${T.prof_absent}</div><p><small></small></p>
      <div class="d-flex gap-2"><button class="btn btn-doux btn-sm" data-ok><i class="bi bi-check2"></i> ${T.compris}</button>
      <a class="btn btn-fantome btn-sm" href="/presence-profs/">${T.voir}</a></div>`;
    t.querySelector("small").textContent = txt;
    t.querySelector("[data-ok]").addEventListener("click", () => {
      fetch(`/presence-profs/alertes/${a.id}/vu/`, { method: "POST", headers: { "X-CSRFToken": csrf }, credentials: "same-origin" });
      t.remove();
    });
    toasts.prepend(t);
    bip();
    if ("Notification" in window && Notification.permission === "granted" && document.hidden) {
      new Notification(T.prof_absent, { body: txt, icon: "/static/img/logo.png" });
    }
  }

  async function verifier() {
    try {
      const r = await fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } });
      if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) return;
      const { demandes, profs } = await r.json();
      (profs || []).forEach(alerteProf);
      document.querySelectorAll("[data-compteur]").forEach((c) => { c.textContent = demandes.length; c.hidden = !demandes.length; });
      document.querySelectorAll(".cloche").forEach((c) => c.classList.toggle("active", demandes.length > 0));
      panneau(demandes);
      demandes.filter((d) => !vues.has(d.id)).forEach((d) => { vues.add(d.id); if (!premier || !document.getElementById("panneau-attente")) alerte(d); });
      sessionStorage.setItem("demandes-vues", JSON.stringify([...vues]));
      premier = false;
    } catch (e) { /* السيرفر طافي: نعاودو من بعد */ }
  }

  document.querySelectorAll(".cloche").forEach((c) => c.addEventListener("click", () => {
    if ("Notification" in window && Notification.permission === "default") Notification.requestPermission();
  }));
  verifier();
  setInterval(verifier, 3000);
})();
