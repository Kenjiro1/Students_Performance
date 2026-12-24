const API = "/api";
const COLORS = { blue: "#1C418A", yellow: "#F9EF5B", grid: "#EDF0F5" };
const labels = {
  Study_Hours_Per_Day: "Horas de estudo por dia",
  Attendance_Percentage: "Presença (%)",
  AI_Tools_Usage_Hours: "Horas de uso de IA",
  Sleep_Hours_Per_Night: "Horas de sono",
  Previous_GPA: "GPA anterior",
  Final_Exam_Score: "Nota final",
};
const purposeFilter = document.querySelector("#purposeFilter");
const scoreFilter = document.querySelector("#scoreFilter");
let csrfToken = "";

async function initializeSession() {
  const response = await fetch(`${API}/auth/me`);
  if (!response.ok) {
    window.location.replace("/login");
    return false;
  }
  const session = await response.json();
  csrfToken = session.csrf_token;
  document.querySelector("#currentUsername").textContent = session.user.username;
  document.querySelector("#currentRole").textContent = session.user.role === "admin" ? "Administrador" : "Usuário";
  const isAdmin = session.user.role === "admin";
  document.querySelector("#adminNav").hidden = !isAdmin;
  return true;
}

function queryString() {
  const params = new URLSearchParams();
  if (purposeFilter.value) params.set("purpose", purposeFilter.value);
  if (Number(scoreFilter.value) > 0) params.set("score_min", scoreFilter.value);
  return params.toString();
}

async function getData(path) {
  const query = queryString();
  const separator = path.includes("?") ? "&" : "?";
  const response = await fetch(`${API}/${path}${query ? `${separator}${query}` : ""}`);
  if (!response.ok) throw new Error(`Falha ao carregar dados (${response.status}).`);
  return response.json();
}

function plotLayout(extra = {}) {
  return {
    margin: { l: 43, r: 12, t: 10, b: 42 },
    font: { family: "DM Sans, sans-serif", size: 9, color: "#7D899C" },
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    xaxis: { gridcolor: COLORS.grid, zerolinecolor: COLORS.grid, linecolor: COLORS.grid, tickfont: { size: 8 }, automargin: true },
    yaxis: { gridcolor: COLORS.grid, zerolinecolor: COLORS.grid, linecolor: COLORS.grid, tickfont: { size: 8 }, automargin: true },
    showlegend: false,
    ...extra,
  };
}

function plotOptions() {
  return { displayModeBar: false, responsive: true };
}

function showChartError(error) {
  console.error(error);
  document.querySelectorAll(".chart").forEach((chart) => {
    if (!chart.data) chart.innerHTML = '<div class="empty-row">Não foi possível carregar esta visualização.</div>';
  });
}

async function loadDashboard() {
  try {
    const [summary, purposeScores, purposeCounts, scatter, histogram, tableData] = await Promise.all([
      getData("summary"),
      getData("purpose-scores"),
      getData("purpose-counts"),
      getData("scatter?x_column=Study_Hours_Per_Day&y_column=Final_Exam_Score"),
      getData("histogram?column=Final_Exam_Score"),
      getData("table?limit=12"),
    ]);
    document.querySelector("#studentsKpi").textContent = summary.students.toLocaleString("pt-BR");
    document.querySelector("#gpaKpi").textContent = summary.previous_gpa == null ? "—" : summary.previous_gpa.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    document.querySelector("#scoreKpi").textContent = summary.final_score == null ? "—" : `${summary.final_score.toLocaleString("pt-BR")}%`;
    document.querySelector("#attendanceKpi").textContent = summary.attendance == null ? "—" : `${summary.attendance.toLocaleString("pt-BR")}%`;
    document.querySelector("#studyKpi").textContent = summary.study_hours == null ? "—" : `${summary.study_hours.toLocaleString("pt-BR")} h`;
    document.querySelector("#lastUpdated").textContent = `Atualizado às ${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`;

    Plotly.react("studyScatter", [{
      x: scatter.x, y: scatter.y, text: scatter.ids, type: "scatter", mode: "markers",
      marker: { color: COLORS.blue, size: 6, opacity: .63, line: { color: "#fff", width: 1 } },
      hovertemplate: "%{text}<br>Estudo: %{x:.1f} h<br>Nota: %{y:.1f}<extra></extra>",
    }], plotLayout({
      xaxis: { title: { text: "Horas de estudo / dia", font: { size: 9 } }, gridcolor: COLORS.grid, zerolinecolor: COLORS.grid, tickfont: { size: 8 } },
      yaxis: { title: { text: "Nota final", font: { size: 9 } }, gridcolor: COLORS.grid, zerolinecolor: COLORS.grid, tickfont: { size: 8 } },
    }), plotOptions());
    Plotly.react("purposeBar", [{
      x: purposeScores.values, y: purposeScores.labels, type: "bar", orientation: "h",
      marker: { color: purposeScores.labels.map((_, i) => i === 0 ? COLORS.blue : "#9BACCE") },
      text: purposeScores.values.map((value) => value.toLocaleString("pt-BR", { maximumFractionDigits: 1 })),
      textposition: "outside", cliponaxis: false, hovertemplate: "%{y}<br>Média: %{x:.2f}<extra></extra>",
    }], plotLayout({
      margin: { l: 133, r: 27, t: 12, b: 30 },
      xaxis: { range: [0, 110], gridcolor: COLORS.grid, tickfont: { size: 8 }, title: { text: "Média da nota", font: { size: 9 } } },
      yaxis: { autorange: "reversed", gridcolor: "transparent", tickfont: { size: 8 } },
    }), plotOptions());
    Plotly.react("scoreHistogram", [{
      x: histogram.values, type: "histogram", nbinsx: 14,
      marker: { color: COLORS.blue, line: { color: "#fff", width: 1 } },
      hovertemplate: "Nota: %{x}<br>Estudantes: %{y}<extra></extra>",
    }], plotLayout({
      xaxis: { title: { text: "Nota final", font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
      yaxis: { title: { text: "Estudantes", font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
      bargap: .12,
    }), plotOptions());
    Plotly.react("purposeDonut", [{
      labels: purposeCounts.labels, values: purposeCounts.values, type: "pie", hole: .67,
      marker: { colors: [COLORS.blue, COLORS.yellow, "#91A7D0", "#D5DCE9", "#75BCA5"], line: { color: "#fff", width: 2 } },
      textinfo: "none", hovertemplate: "%{label}<br>%{value} estudantes (%{percent})<extra></extra>",
    }], plotLayout({
      margin: { l: 18, r: 18, t: 5, b: 5 },
      showlegend: true,
      legend: { orientation: "v", x: .53, y: .5, font: { size: 9 }, itemsizing: "constant" },
      annotations: [{ text: `${summary.students}<br><span style="font-size:9px;color:#8994a5">alunos</span>`, showarrow: false, font: { size: 18, color: "#25354E", family: "Manrope" } }],
    }), plotOptions());
    renderTable(tableData.rows);
  } catch (error) {
    showChartError(error);
    document.querySelectorAll(".kpi-value").forEach((node) => { if (node.textContent === "—") node.textContent = "!"; });
  }
}

function renderTable(rows) {
  const body = document.querySelector("#studentRows");
  document.querySelector("#tableCount").textContent = `${rows.length} registros`;
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.className = "empty-row";
    cell.colSpan = 6;
    cell.textContent = "Nenhum registro corresponde aos filtros.";
    row.append(cell);
    body.replaceChildren(row);
    return;
  }
  body.replaceChildren(...rows.map((student) => {
    const row = document.createElement("tr");
    const cells = [
      [student.Student_ID, "student-id"],
      [student.AI_Usage_Purpose || "Não informado", "purpose-cell"],
      [`${format(student.Study_Hours_Per_Day, 1)} h`, ""],
      [`${format(student.Attendance_Percentage, 1)}%`, ""],
      [format(student.Previous_GPA, 2), ""],
      [format(student.Final_Exam_Score, 1), "score-cell"],
    ];
    cells.forEach(([value, className], index) => {
      const cell = document.createElement("td");
      if (className === "purpose-cell") {
        const pill = document.createElement("span");
        pill.className = "purpose-pill";
        pill.textContent = value;
        cell.append(pill);
      } else {
        cell.textContent = value;
        if (className) cell.className = className;
      }
      row.append(cell);
    });
    return row;
  }));
}

async function applyChartIntent(intent) {
  const params = new URLSearchParams();
  if (purposeFilter.value) params.set("purpose", purposeFilter.value);
  if (Number(scoreFilter.value) > 0) params.set("score_min", scoreFilter.value);
  let chartId;
  let chartPath;
  if (intent.chart_type === "scatter") {
    chartId = "studyScatter";
    params.set("x_column", intent.x_column);
    params.set("y_column", intent.y_column);
    chartPath = "scatter";
  } else if (intent.chart_type === "histogram") {
    chartId = "scoreHistogram";
    params.set("column", intent.x_column);
    chartPath = "histogram";
  } else {
    chartId = intent.chart_type === "pie" ? "purposeDonut" : "purposeBar";
    chartPath = intent.y_column ? "purpose-scores" : "purpose-counts";
  }
  const response = await fetch(`${API}/${chartPath}?${params.toString()}`);
  if (!response.ok) throw new Error("Não foi possível gerar o gráfico solicitado.");
  const data = await response.json();
  const columnName = labels[intent.x_column] || "Propósito de uso de IA";
  const secondColumnName = labels[intent.y_column];
  if (intent.chart_type === "scatter") {
    Plotly.react(chartId, [{
      x: data.x, y: data.y, text: data.ids, type: "scatter", mode: "markers",
      marker: { color: COLORS.blue, size: 7, opacity: .7 },
      hovertemplate: "%{text}<br>%{x:.2f}<br>%{y:.2f}<extra></extra>",
    }], plotLayout({
      xaxis: { title: { text: columnName, font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
      yaxis: { title: { text: secondColumnName, font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
    }), plotOptions());
    const card = document.querySelector("#studyScatter").closest(".chart-card");
    card.querySelector("h2").textContent = "Gráfico solicitado pelo chat";
    card.querySelector(".card-heading p").textContent = `${columnName} × ${secondColumnName}`;
  } else if (intent.chart_type === "histogram") {
    Plotly.react(chartId, [{
      x: data.values, type: "histogram", nbinsx: 14,
      marker: { color: COLORS.blue, line: { color: "#fff", width: 1 } },
      hovertemplate: `${columnName}: %{x}<br>Registros: %{y}<extra></extra>`,
    }], plotLayout({
      xaxis: { title: { text: columnName, font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
      yaxis: { title: { text: "Registros", font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
    }), plotOptions());
    const card = document.querySelector("#scoreHistogram").closest(".chart-card");
    card.querySelector("h2").textContent = "Histograma solicitado pelo chat";
    card.querySelector(".card-heading p").textContent = columnName;
  } else if (intent.chart_type === "pie") {
    Plotly.react(chartId, [{
      labels: data.labels, values: data.values, type: "pie", hole: .62,
      marker: { colors: [COLORS.blue, COLORS.yellow, "#91A7D0", "#D5DCE9", "#75BCA5"], line: { color: "#fff", width: 2 } },
      hovertemplate: "%{label}<br>%{value} registros (%{percent})<extra></extra>",
    }], plotLayout({ margin: { l: 15, r: 15, t: 4, b: 4 }, showlegend: true, legend: { orientation: "v", x: .52, y: .5, font: { size: 9 } } }), plotOptions());
    const card = document.querySelector("#purposeDonut").closest(".chart-card");
    card.querySelector("h2").textContent = "Gráfico solicitado pelo chat";
    card.querySelector(".card-heading p").textContent = "Distribuição por propósito de uso de IA";
  } else {
    Plotly.react(chartId, [{
      x: data.values,
      y: data.labels, type: "bar", orientation: "h",
      marker: { color: COLORS.blue },
      hovertemplate: intent.y_column ? "%{y}<br>Média: %{x:.2f}<extra></extra>" : "%{y}<br>Estudantes: %{x}<extra></extra>",
    }], plotLayout({
      margin: { l: 133, r: 25, t: 12, b: 30 },
      xaxis: { title: { text: intent.y_column ? secondColumnName : "Estudantes", font: { size: 9 } }, gridcolor: COLORS.grid, tickfont: { size: 8 } },
      yaxis: { autorange: "reversed", gridcolor: "transparent", tickfont: { size: 8 } },
    }), plotOptions());
    const card = document.querySelector("#purposeBar").closest(".chart-card");
    card.querySelector("h2").textContent = "Gráfico solicitado pelo chat";
    card.querySelector(".card-heading p").textContent = intent.y_column ? `${secondColumnName} por ${columnName}` : `Registros por ${columnName}`;
  }
  return "Atualizei o painel com o gráfico solicitado.";
}

function format(value, digits) {
  return value == null ? "—" : Number(value).toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

async function loadMetadata() {
  const response = await fetch(`${API}/metadata`);
  if (!response.ok) throw new Error(`Falha ao carregar filtros (${response.status}).`);
  const metadata = await response.json();
  metadata.purposes.forEach((purpose) => purposeFilter.add(new Option(purpose, purpose)));
}

purposeFilter.addEventListener("change", loadDashboard);
scoreFilter.addEventListener("input", () => {
  document.querySelector("#scoreValue").textContent = scoreFilter.value;
  loadDashboard();
});
document.querySelector("#clearFilters").addEventListener("click", () => {
  purposeFilter.value = "";
  scoreFilter.value = "0";
  document.querySelector("#scoreValue").textContent = "0";
  loadDashboard();
});
document.querySelector("#refreshButton").addEventListener("click", loadDashboard);
document.querySelector("#logoutButton").addEventListener("click", async () => {
  try {
    const response = await fetch(`${API}/auth/logout`, {
      method: "POST",
      headers: { "X-CSRF-Token": csrfToken },
    });
    if (!response.ok) throw new Error("Não foi possível encerrar a sessão.");
    window.location.assign("/login");
  } catch (error) {
    addMessage(error.message, "assistant");
  }
});

const chatPanel = document.querySelector("#chatPanel");
const chatLauncher = document.querySelector("#chatLauncher");
function setChatOpen(open) {
  chatPanel.classList.toggle("open", open);
  document.body.classList.toggle("chat-open", open);
  chatPanel.setAttribute("aria-hidden", String(!open));
  if (open) {
    document.querySelector("#chatInput").focus();
    requestAnimationFrame(() => {
      document.querySelectorAll(".chart").forEach((chart) => {
        if (chart.data) Plotly.Plots.resize(chart);
      });
    });
  } else {
    chatLauncher.focus();
  }
}
chatLauncher.addEventListener("click", () => {
  setChatOpen(true);
});
document.querySelector("#chatClose").addEventListener("click", () => {
  setChatOpen(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && chatPanel.classList.contains("open")) {
    setChatOpen(false);
  }
});
document.querySelector("#chatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#chatInput");
  const message = input.value.trim();
  if (!message) return;
  addMessage(message, "user");
  input.value = "";
  const send = document.querySelector("#sendMessage");
  send.disabled = true;
  try {
    const response = await fetch(`${API}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify({
        message,
        purpose: purposeFilter.value || null,
        score_min: Number(scoreFilter.value) || null,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Não foi possível consultar o assistente.");
    addMessage(data.answer, "assistant");
    if (data.intent && data.intent.chart_type && !data.intent.needs_clarification) {
      addMessage(await applyChartIntent(data.intent), "assistant");
    }
  } catch (error) {
    addMessage(error.message, "assistant");
  } finally {
    send.disabled = false;
    document.querySelector("#chatMessages").scrollTop = document.querySelector("#chatMessages").scrollHeight;
  }
});

function addMessage(text, role) {
  const messages = document.querySelector("#chatMessages");
  const element = document.createElement("div");
  element.className = `message ${role === "user" ? "user-message" : "assistant-message"}`;
  const bubble = document.createElement("div");
  const paragraph = document.createElement("p");
  paragraph.textContent = text;
  bubble.append(paragraph);
  if (role !== "user") {
    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.textContent = "✳";
    element.append(avatar);
  }
  element.append(bubble);
  messages.append(element);
  messages.scrollTop = messages.scrollHeight;
}

(async () => {
  try {
    if (!await initializeSession()) return;
    await loadMetadata();
    await loadDashboard();
  } catch (error) {
    console.error(error);
    document.querySelector("#studentsKpi").textContent = "!";
  }
})();
