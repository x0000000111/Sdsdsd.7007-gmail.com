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
    status: ["UI: ready", "API: local WSGI endpoint available when server is started", "Agents: roles are design-only", "External actions: disabled", "24/7 runtime: not verified"],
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
    out.textContent = "فحص GET /health على خادم SAADA المحلي…";
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    try {
      const response = await fetch("/health", {
        method: "GET", credentials: "same-origin", cache: "no-store",
        headers: { "Accept": "application/json" }, signal: controller.signal
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      label.textContent = "محرك SAADA متاح";
      label.parentElement.querySelector(".dot").className = "dot green";
      out.textContent = "استجابة /health:\n" + JSON.stringify(data, null, 2);
    } catch (err) {
      label.textContent = "غير متصلة بالمحرك";
      label.parentElement.querySelector(".dot").className = "dot amber";
      out.textContent = "لم يتم تأكيد اتصال بمحرك SAADA. " + (err.name === "AbortError" ? "انتهت مهلة الفحص." : err.message);
    } finally {
      clearTimeout(timer);
    }
  }
  document.getElementById("health-btn").addEventListener("click", checkHealth);
  document.getElementById("refresh-btn").addEventListener("click", checkHealth);

  // A task token is held only in this page's memory and is never persisted.
  let sessionToken = null;
  let taskRequestController = null;
  const authForm = document.getElementById("task-auth-form");
  const tokenInput = document.getElementById("api-token");
  const taskMessage = document.getElementById("task-message");
  const taskResults = document.getElementById("task-results");
  const clearToken = () => {
    sessionToken = null;
    tokenInput.value = "";
    if (taskRequestController) {
      taskRequestController.abort();
      taskRequestController = null;
    }
    taskResults.replaceChildren();
    const count = document.getElementById("metric-task-count");
    const note = document.getElementById("metric-task-note");
    if (count) count.textContent = "—";
    if (note) note.textContent = "بانتظار جلب موثّق";
    taskMessage.textContent = "تم مسح رمز الوصول وبيانات المهام من ذاكرة الصفحة.";
  };
  document.getElementById("clear-token").addEventListener("click", clearToken);

  function renderTasks(items) {
    taskResults.replaceChildren();
    const count = document.getElementById("metric-task-count");
    const note = document.getElementById("metric-task-note");
    if (count) count.textContent = String(items.length);
    if (note) note.textContent = "آخر جلب موثّق من قاعدة المهام";
    if (!items.length) {
      const empty = document.createElement("div");
      empty.className = "task-empty";
      empty.textContent = "لا توجد مهام مسجلة في قاعدة البيانات حالياً.";
      taskResults.appendChild(empty);
      return;
    }
    const transitions = {
      pending: [["in_progress", "بدء"], ["cancelled", "إلغاء"]],
      in_progress: [["blocked", "تعليق"], ["completed", "إكمال"], ["cancelled", "إلغاء"]],
      blocked: [["in_progress", "استئناف"], ["cancelled", "إلغاء"]],
      completed: [],
      cancelled: []
    };
    const table = document.createElement("table");
    table.className = "task-table";
    const head = document.createElement("thead");
    const headerRow = document.createElement("tr");
    ["المعرّف", "المهمة", "الحالة", "الأولوية", "الإجراء"].forEach(label => {
      const th = document.createElement("th");
      th.textContent = label;
      headerRow.appendChild(th);
    });
    head.appendChild(headerRow);
    table.appendChild(head);
    const body = document.createElement("tbody");
    for (const task of items) {
      const row = document.createElement("tr");
      for (const value of [task.task_id, task.title, task.state, String(task.priority)]) {
        const cell = document.createElement("td");
        if (value === task.state) {
          const state = document.createElement("span");
          state.className = "task-state";
          state.textContent = value;
          cell.appendChild(state);
        } else {
          cell.textContent = value == null ? "" : String(value);
        }
        row.appendChild(cell);
      }
      const actionCell = document.createElement("td");
      const allowed = transitions[task.state] || [];
      if (!allowed.length) {
        actionCell.textContent = "مغلقة";
      } else {
        for (const [nextState, label] of allowed) {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "secondary task-action";
          button.dataset.taskAction = "transition";
          button.dataset.taskId = task.task_id;
          button.dataset.nextState = nextState;
          button.textContent = label;
          actionCell.appendChild(button);
        }
      }
      row.appendChild(actionCell);
      body.appendChild(row);
    }
    table.appendChild(body);
    taskResults.appendChild(table);
  }

  async function apiCall(path, method, data) {
    if (!sessionToken) throw new Error("أدخل رمز الوصول أولاً.");
    if (taskRequestController) taskRequestController.abort();
    const controller = new AbortController();
    taskRequestController = controller;
    const timer = setTimeout(() => controller.abort(), 5000);
    const headers = { "Accept": "application/json", "Authorization": "Bearer " + sessionToken };
    const options = {
      method, credentials: "same-origin", cache: "no-store", headers, signal: controller.signal
    };
    if (data !== undefined) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(data);
    }
    try {
      const response = await fetch(path, options);
      let payload = {};
      try { payload = await response.json(); } catch (_) { /* handled as an empty error payload */ }
      if (response.status === 401) {
        sessionToken = null;
        throw new Error("رمز الوصول مرفوض. أعد إدخاله.");
      }
      if (!response.ok) throw new Error(payload.message || ("HTTP " + response.status));
      return payload;
    } finally {
      clearTimeout(timer);
      if (taskRequestController === controller) taskRequestController = null;
    }
  }

  async function refreshTasks() {
    taskMessage.textContent = "جارٍ جلب المهام…";
    try {
      const payload = await apiCall("/v1/tasks", "GET");
      if (!payload || !Array.isArray(payload.items)) throw new Error("صيغة استجابة المهام غير متوقعة.");
      renderTasks(payload.items);
      taskMessage.textContent = "تم جلب " + payload.items.length + " مهمة من قاعدة البيانات.";
    } catch (err) {
      if (err.name === "AbortError") return;
      const box = document.createElement("div");
      box.className = "task-error";
      box.textContent = err.message;
      taskResults.replaceChildren(box);
      taskMessage.textContent = "تعذر جلب المهام.";
    }
  }

  authForm.addEventListener("submit", async e => {
    e.preventDefault();
    const supplied = tokenInput.value;
    tokenInput.value = "";
    if (typeof supplied !== "string" || supplied.length < 32) {
      taskMessage.textContent = "رمز الوصول غير صالح؛ يلزم 32 حرفاً على الأقل.";
      return;
    }
    sessionToken = supplied;
    await refreshTasks();
  });

  const createForm = document.getElementById("task-create-form");
  createForm.addEventListener("submit", async e => {
    e.preventDefault();
    if (!sessionToken) {
      taskMessage.textContent = "أدخل رمز الوصول قبل إنشاء مهمة.";
      return;
    }
    const formData = new FormData(createForm);
    const data = {
      task_id: String(formData.get("task_id") || "").trim(),
      title: String(formData.get("title") || "").trim(),
      description: String(formData.get("description") || "").trim(),
      priority: Number(formData.get("priority"))
    };
    const submit = createForm.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      await apiCall("/v1/tasks", "POST", data);
      createForm.reset();
      taskMessage.textContent = "تم إنشاء المهمة. جارٍ تحديث القائمة…";
      await refreshTasks();
    } catch (err) {
      taskMessage.textContent = err.name === "AbortError" ? "انتهت مهلة إنشاء المهمة." : err.message;
    } finally {
      submit.disabled = false;
    }
  });

  taskResults.addEventListener("click", async e => {
    const button = e.target.closest("[data-task-action='transition']");
    if (!button) return;
    if (!sessionToken) {
      taskMessage.textContent = "انتهت الجلسة؛ أدخل رمز الوصول مجدداً.";
      return;
    }
    const taskId = button.dataset.taskId;
    const nextState = button.dataset.nextState;
    if (!taskId || !nextState) return;
    button.disabled = true;
    try {
      await apiCall("/v1/tasks/" + encodeURIComponent(taskId) + "/transitions", "POST", { state: nextState });
      taskMessage.textContent = "تم تحديث حالة المهمة. جارٍ تحديث القائمة…";
      await refreshTasks();
    } catch (err) {
      taskMessage.textContent = err.name === "AbortError" ? "انتهت مهلة تحديث المهمة." : err.message;
      button.disabled = false;
    }
  });

  // No browser storage, shell execution, or third-party requests. Task writes require an explicit user action and the authenticated local API.
})();