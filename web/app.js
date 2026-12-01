(() => {
  "use strict";
  const titles = {
    overview: "نظرة عامة", tasks: "المهام والخطط", agents: "الطيارون",
    knowledge: "المعرفة والأدلة", forge: "مصنع البناء", security: "الأمن والحوكمة",
    operations: "التشغيل والتعافي", console: "Console"
  };
  const nav = document.getElementById("main-nav");
  const views = [...document.querySelectorAll(".view")];
  function showView(name) {
    if (!Object.hasOwn(titles, name)) return;
    views.forEach(v => v.classList.toggle("active", v.id === "view-" + name));
    nav.querySelectorAll("[data-view]").forEach(b => b.classList.toggle("active", b.dataset.view === name));
    document.getElementById("page-title").textContent = name === "overview" ? "أهلاً بك في SAADA" : titles[name];
    document.getElementById("crumb").textContent = titles[name];
  }
  nav.addEventListener("click", e => {
    const b = e.target.closest("[data-view]");
    if (b) showView(b.dataset.view);
  });
  document.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => showView(b.dataset.go)));
  const log = document.getElementById("terminal-log");
  const input = document.getElementById("console-input");
  const form = document.getElementById("console-form");
  const append = (text, cls = "") => {
    const p = document.createElement("p");
    if (cls) p.className = cls;
    p.textContent = text;
    log.appendChild(p);
    log.scrollTop = log.scrollHeight;
  };
  const responses = {
    help: ["أوامر الواجهة المتاحة:", "help     — عرض هذه المساعدة", "status   — حالة الواجهة والاتصال", "modules  — عرض أقسام SAADA", "clear    — مسح شاشة Console", "هذه الأوامر محلية للواجهة فقط."],
    status: ["UI: ready", "Engine: not connected", "Database: not connected", "Agents: 0 running (roles are design-only)", "External actions: disabled", "24/7 runtime: not verified"],
    modules: ["overview · tasks · agents · knowledge", "forge · security · operations · console"],
  };
  form.addEventListener("submit", e => {
    e.preventDefault();
    const command = input.value.trim().toLowerCase();
    if (!command) return;
    append("saada $ " + command);
    input.value = "";
    if (command === "clear") { log.replaceChildren(); return; }
    if (Object.hasOwn(responses, command)) responses[command].forEach(line => append(line, "terminal-muted"));
    else append("أمر غير معروف. اكتب help لعرض الأوامر.", "terminal-muted");
  });
  async function checkHealth() {
    const label = document.getElementById("connection-label");
    const out = document.getElementById("health-output");
    out.hidden = false;
    out.textContent = "محاولة فحص GET /health على نفس مصدر الواجهة…";
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 2500);
      const response = await fetch("/health", { method: "GET", credentials: "same-origin", cache: "no-store", headers: { "Accept": "application/json" }, signal: controller.signal });
      clearTimeout(timeout);
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      label.textContent = "تم الوصول إلى /health";
      label.parentElement.querySelector(".dot").className = "dot green";
      out.textContent = "استجابة /health:\n" + JSON.stringify(data, null, 2);
    } catch (err) {
      label.textContent = "غير متصلة بالمحرك";
      label.parentElement.querySelector(".dot").className = "dot amber";
      out.textContent = "لم يتم تأكيد اتصال بمحرك SAADA. " + (err.name === "AbortError" ? "انتهت مهلة الفحص." : err.message) + "\nلم تُرسل أي بيانات إلى خدمة خارجية.";
    }
  }
  document.getElementById("health-btn").addEventListener("click", checkHealth);
  document.getElementById("refresh-btn").addEventListener("click", checkHealth);
  // The UI never stores credentials, sends commands to a shell, or performs external writes.
})();