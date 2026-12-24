const csrfToken = { value: "" };
const statusLabels = {
  pending: "Pendente",
  in_progress: "Em andamento",
  resolved: "Resolvido",
};
let categories = [];
let currentUser = null;

function showFeedback(message, isError = false) {
  const element = document.querySelector("#adminFeedback");
  element.textContent = message;
  element.classList.toggle("error", isError);
}

async function api(path, options = {}) {
  const method = options.method || "GET";
  const headers = { ...(options.headers || {}) };
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken.value;
  if (options.body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, { ...options, headers });
  if (response.status === 204) return null;
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || "A operação não foi concluída.");
  return body;
}

async function initializeAdmin() {
  const response = await fetch("/api/auth/me");
  if (!response.ok) {
    window.location.replace("/login");
    return;
  }
  const session = await response.json();
  if (session.user.role !== "admin") {
    window.location.replace("/analytics");
    return;
  }
  currentUser = session.user;
  csrfToken.value = session.csrf_token;
  document.querySelector("#adminUsername").textContent = currentUser.username;
  await loadAdmin();
}

async function loadAdmin() {
  try {
    const [summary, logData, categoryData, userData] = await Promise.all([
      api("/api/admin/summary"),
      api("/api/admin/logs"),
      api("/api/admin/categories"),
      api("/api/admin/users"),
    ]);
    categories = categoryData.categories;
    renderSummary(summary);
    renderLogs(logData.logs);
    renderCategories();
    renderUsers(userData.users);
    showFeedback("");
  } catch (error) {
    showFeedback(error.message, true);
  }
}

function renderSummary(summary) {
  document.querySelector("#totalLogs").textContent = summary.total.toLocaleString("pt-BR");
  document.querySelector("#unmappedLogs").textContent = summary.unmapped_request.toLocaleString("pt-BR");
  document.querySelector("#taggedLogs").textContent = summary.tagged.toLocaleString("pt-BR");
  document.querySelector("#pendingLogs").textContent = (summary.by_status.pending || 0).toLocaleString("pt-BR");
  const counts = document.querySelector("#capabilityCounts");
  const entries = Object.entries(summary.by_capability).sort((a, b) => b[1] - a[1]);
  counts.replaceChildren(...(entries.length ? entries.map(([name, count]) => {
    const item = document.createElement("span");
    item.className = "capability-chip";
    item.textContent = `${name}: ${count}`;
    return item;
  }) : [emptyMessage("Ainda não há solicitações.")]));
}

function renderLogs(logs) {
  const grouped = { pending: [], in_progress: [], resolved: [] };
  logs.forEach((log) => grouped[log.status].push(log));
  Object.entries(grouped).forEach(([status, items]) => {
    document.querySelector(`#count-${status}`).textContent = items.length;
    const lane = document.querySelector(`#lane-${status}`);
    lane.replaceChildren(...(items.length ? items.map(renderLogCard) : [emptyMessage("Nenhum log nesta coluna.")]));
  });
}

function renderLogCard(log) {
  const card = document.createElement("article");
  card.className = "log-card";
  card.draggable = true;
  card.dataset.requestId = log.request_id;
  card.addEventListener("dragstart", (event) => {
    event.dataTransfer.setData("text/plain", log.request_id);
    event.dataTransfer.effectAllowed = "move";
  });

  const cardTop = document.createElement("div");
  cardTop.className = "log-card-top";
  const capability = document.createElement("span");
  capability.className = "capability-chip";
  capability.textContent = log.requested_capability;
  const age = document.createElement("span");
  age.className = "log-age";
  age.textContent = log.days_ago === 0 ? "Hoje" : `Há ${log.days_ago} ${log.days_ago === 1 ? "dia" : "dias"}`;
  cardTop.append(capability, age);

  const source = document.createElement("p");
  source.className = "log-source";
  source.textContent = `Tipo original: ${log.category}`;
  const message = document.createElement("p");
  message.className = "log-message";
  message.textContent = log.message;

  const controls = document.createElement("div");
  controls.className = "log-card-controls";
  const statusSelect = document.createElement("select");
  statusSelect.setAttribute("aria-label", "Estado da solicitação");
  Object.entries(statusLabels).forEach(([value, label]) => {
    statusSelect.add(new Option(label, value));
  });
  statusSelect.value = log.status;
  statusSelect.addEventListener("change", async () => {
    await updateLogStatus(log.request_id, statusSelect.value);
  });

  const categorySelect = document.createElement("select");
  categorySelect.setAttribute("aria-label", "Tag da solicitação");
  categorySelect.append(new Option("Sem tag", ""));
  categories.forEach((category) => categorySelect.add(new Option(category.name, category.id)));
  categorySelect.value = categories.find((category) => category.name === log.tag)?.id || "";
  categorySelect.addEventListener("change", async () => {
    try {
      await api(`/api/admin/logs/${encodeURIComponent(log.request_id)}/tag`, {
        method: "PATCH",
        body: JSON.stringify({ category_id: categorySelect.value ? Number(categorySelect.value) : null }),
      });
      showFeedback("Tag atualizada.");
      await loadAdmin();
    } catch (error) {
      showFeedback(error.message, true);
    }
  });

  const details = document.createElement("button");
  details.className = "secondary-button";
  details.type = "button";
  details.textContent = "Ver JSON";
  details.addEventListener("click", () => {
    document.querySelector("#logJson").textContent = JSON.stringify(log.json, null, 2);
    document.querySelector("#logDetails").showModal();
  });
  controls.append(statusSelect, categorySelect, details);

  card.append(cardTop, source, message, controls);
  return card;
}

function renderCategories() {
  const list = document.querySelector("#categoryList");
  list.replaceChildren(...(categories.length ? categories.map((category) => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = category.name;
    const actions = document.createElement("div");
    actions.className = "category-actions";
    const rename = document.createElement("button");
    rename.type = "button";
    rename.className = "text-button";
    rename.textContent = "Renomear";
    rename.addEventListener("click", async () => {
      const nameInput = window.prompt("Novo nome da categoria", category.name);
      if (nameInput === null) return;
      try {
        await api(`/api/admin/categories/${category.id}`, {
          method: "PATCH",
          body: JSON.stringify({ name: nameInput }),
        });
        await loadAdmin();
      } catch (error) {
        showFeedback(error.message, true);
      }
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "text-button danger-text";
    remove.textContent = "Excluir";
    remove.addEventListener("click", async () => {
      if (!window.confirm(`Excluir a categoria "${category.name}"?`)) return;
      try {
        await api(`/api/admin/categories/${category.id}`, { method: "DELETE" });
        await loadAdmin();
      } catch (error) {
        showFeedback(error.message, true);
      }
    });
    actions.append(rename, remove);
    item.append(name, actions);
    return item;
  }) : [emptyMessage("Nenhuma categoria cadastrada.")]));
}

function renderUsers(users) {
  const rows = document.querySelector("#userRows");
  rows.replaceChildren(...users.map((user) => {
    const row = document.createElement("tr");
    const username = document.createElement("td");
    username.textContent = user.username;
    const roleCell = document.createElement("td");
    const roleSelect = document.createElement("select");
    roleSelect.setAttribute("aria-label", `Papel de ${user.username}`);
    roleSelect.add(new Option("Usuário", "user"));
    roleSelect.add(new Option("Admin", "admin"));
    roleSelect.value = user.role;
    roleSelect.addEventListener("change", async () => {
      await updateUser(user.id, "role", { role: roleSelect.value });
    });
    roleCell.append(roleSelect);
    const state = document.createElement("td");
    const active = document.createElement("span");
    active.className = user.is_active ? "status-pill active" : "status-pill inactive";
    active.textContent = user.is_active ? "Ativa" : "Desativada";
    state.append(active);
    const actions = document.createElement("td");
    actions.className = "user-actions";
    const password = document.createElement("button");
    password.className = "text-button";
    password.type = "button";
    password.textContent = "Senha";
    password.addEventListener("click", async () => {
      const newPassword = window.prompt("Nova senha (mínimo 12 caracteres)");
      if (newPassword === null) return;
      await updateUser(user.id, "password", { password: newPassword });
    });
    const toggle = document.createElement("button");
    toggle.className = "text-button";
    toggle.type = "button";
    toggle.textContent = user.is_active ? "Desativar" : "Reativar";
    toggle.addEventListener("click", async () => {
      await updateUser(user.id, "active", { is_active: !user.is_active });
    });
    actions.append(password, toggle);
    row.append(username, roleCell, state, actions);
    return row;
  }));
}

async function updateUser(userId, action, payload) {
  try {
    await api(`/api/admin/users/${userId}/${action}`, {
      method: action === "password" ? "POST" : "PATCH",
      body: JSON.stringify(payload),
    });
    const selfLosesAdminAccess = userId === currentUser.id && (
      (action === "role" && payload.role !== "admin")
      || (action === "active" && !payload.is_active)
      || action === "password"
    );
    if (selfLosesAdminAccess) {
      window.location.assign("/login");
      return;
    }
    showFeedback("Conta atualizada.");
    await loadAdmin();
  } catch (error) {
    await loadAdmin();
    showFeedback(error.message, true);
  }
}

async function updateLogStatus(requestId, status) {
  try {
    await api(`/api/admin/logs/${encodeURIComponent(requestId)}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await loadAdmin();
  } catch (error) {
    showFeedback(error.message, true);
  }
}

function emptyMessage(message) {
  const empty = document.createElement("p");
  empty.className = "empty-row";
  empty.textContent = message;
  return empty;
}

document.querySelectorAll(".kanban-column").forEach((column) => {
  column.addEventListener("dragover", (event) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  });
  column.addEventListener("drop", async (event) => {
    event.preventDefault();
    const requestId = event.dataTransfer.getData("text/plain");
    await updateLogStatus(requestId, column.dataset.status);
  });
});

document.querySelector("#categoryForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#categoryName");
  try {
    await api("/api/admin/categories", {
      method: "POST",
      body: JSON.stringify({ name: input.value }),
    });
    input.value = "";
    showFeedback("Categoria criada.");
    await loadAdmin();
  } catch (error) {
    showFeedback(error.message, true);
  }
});

document.querySelector("#userForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  try {
    await api("/api/admin/users", {
      method: "POST",
      body: JSON.stringify({
        username: data.get("username"),
        password: data.get("password"),
        role: data.get("role"),
      }),
    });
    form.reset();
    showFeedback("Conta criada.");
    await loadAdmin();
  } catch (error) {
    showFeedback(error.message, true);
  }
});

document.querySelector("#adminRefresh").addEventListener("click", loadAdmin);
document.querySelector("#closeDetails").addEventListener("click", () => {
  document.querySelector("#logDetails").close();
});
document.querySelector("#logDetails").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) event.currentTarget.close();
});
document.querySelector("#logoutButton").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST" });
    window.location.assign("/login");
  } catch (error) {
    showFeedback(error.message, true);
  }
});

initializeAdmin();
