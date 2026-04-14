/* ═══════════════════════════════════════════════════════
   SCORPIO IA — Frontend Application v2
   ═══════════════════════════════════════════════════════ */

const API = "/api/v1";

const DEFAULT_CHIPS = [
  "Señales de desvío de pagos o cambio de cuenta de proveedor",
  "Mermas de inventario en almacén sin causa clara",
  "Qué hacer ante phishing a equipo de tesorería",
  "Checklist de continuidad si hay incendio o corte eléctrico",
];

/* ── DOM ── */
function $(id) { return document.getElementById(id); }

const input         = $("input");
const btnSend       = $("btnSend");
const messagesEl    = $("messages");
const welcomeEl     = $("welcome");
const chatScroll    = $("chatScroll");
const chipsEl       = $("chips");
const btnNewChat    = $("btnNewChat");
const llmPill       = $("llmPill");
const memoryPill    = $("memoryPill");
const drillOverlay  = $("drillOverlay");
const drillClose    = $("drillClose");
const sidebar       = $("sidebar");
const btnHamburger  = $("btnHamburger");
const convList      = $("convList");
const datasetList   = $("datasetList");
const fileInput     = $("fileInput");
const datasetOverlay   = $("datasetOverlay");
const statsOverlay     = $("statsOverlay");
const patternsOverlay  = $("patternsOverlay");
const auditOverlay     = $("auditOverlay");
const auditClose       = $("auditOverlayClose");
const btnScrollBottom  = $("btnScrollBottom");

/* ── State ── */
let conversationId = null;
let currentDatasetId = null;
let sidebarOpen = false;

/* ═══ Helpers ═══ */
function escapeHtml(s) {
  if (!s) return "";
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatMessage(text) {
  var html = escapeHtml(text);
  // Bold **text**
  html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  // Bullet points
  html = html.replace(/^• /gm, '<span style="color:var(--accent)">•</span> ');
  html = html.replace(/^- /gm, '<span style="color:var(--accent)">•</span> ');
  // Numbered lists
  html = html.replace(/^(\d+)\.\s/gm, '<span style="color:var(--accent);font-weight:600">$1.</span> ');
  // Block quotes
  html = html.replace(/^&gt;\s(.*)/gm, '<span style="border-left:2px solid var(--accent);padding-left:8px;color:var(--text-dim);display:inline-block">$1</span>');
  // Line breaks
  html = html.replace(/\n/g, "<br>");
  return html;
}

function toast(message, type) {
  type = type || "info";
  var container = document.querySelector(".toast-container");
  if (!container) {
    container = document.createElement("div");
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  var t = document.createElement("div");
  t.className = "toast toast--" + type;
  t.textContent = message;
  container.appendChild(t);
  setTimeout(function() {
    t.style.opacity = "0";
    setTimeout(function() { t.remove(); }, 300);
  }, 3500);
}

function timeAgo(dateStr) {
  if (!dateStr) return "";
  var d = new Date(dateStr);
  var now = new Date();
  var diff = (now - d) / 1000;
  if (diff < 60) return "ahora";
  if (diff < 3600) return Math.floor(diff / 60) + "m";
  if (diff < 86400) return Math.floor(diff / 3600) + "h";
  return Math.floor(diff / 86400) + "d";
}

/* ═══ Sidebar Tabs ═══ */
document.querySelectorAll(".sidebar-tab").forEach(function(tab) {
  tab.addEventListener("click", function() {
    document.querySelectorAll(".sidebar-tab").forEach(function(t) { t.classList.remove("active"); });
    document.querySelectorAll(".sidebar-panel").forEach(function(p) { p.classList.remove("active"); });
    tab.classList.add("active");
    var tabName = tab.dataset.tab;
    var panelId = "panel" + tabName.charAt(0).toUpperCase() + tabName.slice(1);
    var panel = $(panelId);
    if (panel) panel.classList.add("active");
  });
});

/* ── Mobile Sidebar ── */
var backdrop = null;

function toggleSidebar() {
  sidebarOpen = !sidebarOpen;
  sidebar.classList.toggle("open", sidebarOpen);
  if (!backdrop) {
    backdrop = document.createElement("div");
    backdrop.className = "sidebar-backdrop";
    document.body.appendChild(backdrop);
    backdrop.addEventListener("click", function() { toggleSidebar(); });
  }
  backdrop.classList.toggle("visible", sidebarOpen);
}

if (btnHamburger) btnHamburger.addEventListener("click", toggleSidebar);

/* ═══ Chips ═══ */
function renderChips() {
  chipsEl.innerHTML = "";
  DEFAULT_CHIPS.forEach(function(text) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = text;
    b.addEventListener("click", function() { input.value = text; send(); });
    chipsEl.appendChild(b);
  });
}

/* ═══ Messages ═══ */
function appendMessage(role, text, data) {
  data = data || {};
  welcomeEl.hidden = true;
  messagesEl.hidden = false;

  var wrap = document.createElement("div");
  wrap.className = "msg " + role;

  var bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = formatMessage(text);
  wrap.appendChild(bubble);

  // Meta row
  var meta = document.createElement("div");
  meta.className = "msg-meta";

  var sources = data.sources;
  var memUsed = data.memory_snippets_used || 0;
  var corrs = data.corrections_applied || 0;
  var confidence = data.confidence;

  if ((sources && sources.length) || memUsed > 0 || corrs > 0) {
    var src = document.createElement("span");
    src.className = "sources";
    var parts = [];
    if (sources && sources.length) {
      parts.push("📋 " + sources.map(function(s) { return s.title; }).join(" · "));
    }
    if (memUsed > 0) parts.push("🧠 " + memUsed + " recuerdo(s)");
    if (corrs > 0) parts.push("✅ " + corrs + " corrección(es)");
    src.textContent = parts.join("  ·  ");
    meta.appendChild(src);
  }

  // Confidence
  if (confidence != null && role === "assistant") {
    var badge = document.createElement("span");
    var level = "low";
    var label = "Baja";
    if (confidence >= 0.7) { level = "high"; label = "Alta"; }
    else if (confidence >= 0.4) { level = "medium"; label = "Media"; }
    badge.className = "confidence-badge confidence-" + level;
    badge.textContent = "🎯 Confianza: " + label;
    meta.appendChild(badge);
  }

  // Feedback buttons for assistant messages
  if (role === "assistant") {
    var feedRow = document.createElement("div");
    feedRow.className = "feedback-row";

    var btnGood = document.createElement("button");
    btnGood.className = "btn-feedback";
    btnGood.textContent = "👍";
    btnGood.title = "Buena respuesta";

    var btnBad = document.createElement("button");
    btnBad.className = "btn-feedback";
    btnBad.textContent = "👎";
    btnBad.title = "Mala respuesta";

    btnGood.onclick = function() {
      btnGood.classList.add("active-good");
      btnBad.classList.remove("active-bad");
      toast("¡Gracias por el feedback! 👍", "success");
    };
    btnBad.onclick = function() {
      btnBad.classList.add("active-bad");
      btnGood.classList.remove("active-good");
      toast("Anotado. SCORPIO mejorará 🧠", "info");
    };

    feedRow.appendChild(btnGood);
    feedRow.appendChild(btnBad);
    meta.appendChild(feedRow);
  }

  if (meta.children.length) wrap.appendChild(meta);
  messagesEl.appendChild(wrap);
  chatScroll.scrollTop = chatScroll.scrollHeight;
  return wrap;
}

function showTyping() {
  var wrap = document.createElement("div");
  wrap.className = "msg assistant";
  wrap.id = "typingRow";
  wrap.innerHTML = '<div class="bubble"><span class="typing"><span></span><span></span><span></span></span></div>';
  messagesEl.appendChild(wrap);
  chatScroll.scrollTop = chatScroll.scrollHeight;
}

function removeTyping() {
  var el = $("typingRow");
  if (el) el.remove();
}

/* ── Scroll Button Logic ── */
if (chatScroll && btnScrollBottom) {
  chatScroll.addEventListener("scroll", function() {
    // Show button if we are scrolled up more than 150px
    var isScrolledUp = (chatScroll.scrollHeight - chatScroll.scrollTop - chatScroll.clientHeight) > 150;
    btnScrollBottom.hidden = !isScrolledUp;
  });

  btnScrollBottom.addEventListener("click", function() {
    chatScroll.scrollTo({ top: chatScroll.scrollHeight, behavior: "smooth" });
  });
}

/* ═══ Chat ═══ */
function send() {
  var text = input.value.trim();
  if (!text) return;

  appendMessage("user", text);
  input.value = "";
  input.style.height = "auto";
  btnSend.disabled = true;
  showTyping();

  fetch(API + "/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text, conversation_id: conversationId }),
  })
  .then(function(res) {
    if (!res.ok) throw new Error("Error " + res.status);
    return res.json();
  })
  .then(function(data) {
    conversationId = data.conversation_id;
    removeTyping();
    appendMessage("assistant", data.reply, {
      sources: data.sources,
      memory_snippets_used: data.memory_snippets_used,
      corrections_applied: data.corrections_applied,
      confidence: data.confidence,
    });

    var base = data.used_llm ? "LLM activo" : "Base local";
    llmPill.textContent = (data.memory_snippets_used || 0) > 0
      ? base + " + " + data.memory_snippets_used + " recuerdos"
      : base;

    loadConversations();
  })
  .catch(function(e) {
    removeTyping();
    appendMessage("assistant", "❌ Error de conexión: " + e.message);
  })
  .finally(function() {
    btnSend.disabled = false;
    input.focus();
  });
}

/* ═══ New Chat ═══ */
function newChat() {
  conversationId = null;
  messagesEl.innerHTML = "";
  messagesEl.hidden = true;
  welcomeEl.hidden = false;
  llmPill.textContent = "Base + memoria";
  document.querySelectorAll(".conv-item").forEach(function(c) { c.classList.remove("active"); });
  if (sidebarOpen) toggleSidebar();
}

/* ═══ Conversations ═══ */
function loadConversations() {
  fetch(API + "/conversations?limit=30")
  .then(function(res) { return res.json(); })
  .then(function(convs) {
    convList.innerHTML = "";
    if (!convs || convs.length === 0) {
      convList.innerHTML = '<li class="conv-empty">Sin conversaciones aún</li>';
      return;
    }
    convs.forEach(function(c) {
      var li = document.createElement("li");
      li.className = "conv-item" + (c.id === conversationId ? " active" : "");

      var text = document.createElement("span");
      text.className = "conv-item-text";
      text.textContent = c.title || "Sin título";

      var meta = document.createElement("span");
      meta.className = "conv-item-meta";
      meta.textContent = c.total_messages + "💬";

      var del = document.createElement("button");
      del.className = "conv-item-delete";
      del.textContent = "🗑";
      del.title = "Eliminar";
      del.onclick = function(e) {
        e.stopPropagation();
        if (!confirm("¿Eliminar esta conversación?")) return;
        fetch(API + "/conversations/" + c.id, { method: "DELETE" })
        .then(function() {
          if (conversationId === c.id) newChat();
          loadConversations();
          toast("Conversación eliminada", "success");
        })
        .catch(function() { toast("Error al eliminar", "error"); });
      };

      li.appendChild(text);
      li.appendChild(meta);
      li.appendChild(del);
      li.onclick = function() { loadConversation(c.id); };
      convList.appendChild(li);
    });
  })
  .catch(function(e) { console.warn("Load conversations:", e); });
}

function loadConversation(id) {
  fetch(API + "/conversations/" + id)
  .then(function(res) {
    if (!res.ok) throw new Error("Not found");
    return res.json();
  })
  .then(function(conv) {
    conversationId = id;
    messagesEl.innerHTML = "";
    welcomeEl.hidden = true;
    messagesEl.hidden = false;

    conv.messages.forEach(function(m) {
      appendMessage(m.role, m.content);
    });

    loadConversations();
    if (sidebarOpen) toggleSidebar();
  })
  .catch(function(e) { toast("Error al cargar conversación", "error"); });
}

/* ═══ File Upload ═══ */
function uploadFile(file) {
  welcomeEl.hidden = true;
  messagesEl.hidden = false;

  var uploadWrap = document.createElement("div");
  uploadWrap.className = "msg assistant";
  uploadWrap.innerHTML =
    '<div class="upload-progress">' +
    '<span>📄 Analizando <strong>' + escapeHtml(file.name) + '</strong>...</span>' +
    '<div class="upload-bar"><div class="upload-bar-fill" style="width:60%"></div></div>' +
    '</div>';
  messagesEl.appendChild(uploadWrap);
  chatScroll.scrollTop = chatScroll.scrollHeight;

  var formData = new FormData();
  formData.append("file", file);

  fetch(API + "/datasets/upload", { method: "POST", body: formData })
  .then(function(res) {
    if (!res.ok) return res.json().then(function(e) { throw new Error(e.detail || "Error"); });
    return res.json();
  })
  .then(function(data) {
    currentDatasetId = data.id;
    uploadWrap.remove();

    var summary = '📊 **Análisis de "' + data.filename + '"**\n\n';
    summary += "📋 " + data.row_count.toLocaleString() + " filas × " + data.column_count + " columnas\n\n";

    if (data.insights && data.insights.length) {
      summary += "**Insights:**\n";
      data.insights.slice(0, 6).forEach(function(i) { summary += i + "\n"; });
      summary += "\n";
    }
    if (data.anomalies && data.anomalies.length) {
      summary += "**Anomalías detectadas:**\n";
      data.anomalies.slice(0, 5).forEach(function(a) { summary += a + "\n"; });
      summary += "\n";
    }
    if (data.suggested_queries && data.suggested_queries.length) {
      summary += "**Consultas sugeridas:**\n";
      data.suggested_queries.slice(0, 5).forEach(function(q) { summary += "• " + q + "\n"; });
    }

    appendMessage("assistant", summary);
    showDatasetAnalysis(data);
    loadDatasets();
    toast("✅ " + data.filename + " analizado", "success");
  })
  .catch(function(e) {
    uploadWrap.remove();
    appendMessage("assistant", "❌ Error al analizar: " + e.message);
    toast("Error al subir archivo", "error");
  });
}

if (fileInput) {
  fileInput.addEventListener("change", function(e) {
    if (e.target.files[0]) {
      uploadFile(e.target.files[0]);
      e.target.value = "";
    }
  });
}

var btnUploadTrigger = $("btnUploadTrigger");
if (btnUploadTrigger) {
  btnUploadTrigger.addEventListener("click", function() { fileInput.click(); });
}

/* ═══ Dataset Analysis Overlay ═══ */
function showDatasetAnalysis(data) {
  $("datasetTitle").textContent = "📊 " + data.filename;
  var content = $("datasetContent");
  var html = "";

  // Summary
  html += '<div class="analysis-section">';
  html += '<div class="analysis-section-title">Resumen</div>';
  html += '<p class="drill-p">' + escapeHtml(data.summary) + '</p>';
  html += '<p class="drill-p" style="margin-top:6px;color:var(--text-dim)">';
  html += data.row_count.toLocaleString() + " filas · " + data.column_count + " columnas · " + (data.file_type || "").toUpperCase();
  html += '</p></div>';

  // Columns
  if (data.columns && data.columns.length) {
    html += '<div class="analysis-section"><div class="analysis-section-title">Columnas</div>';
    html += '<div class="analysis-grid">';
    data.columns.forEach(function(col) {
      var details = [];
      if (col.null_count > 0) details.push("⚠ " + col.null_count + " nulos");
      if (col.unique_count) details.push(col.unique_count + " únicos");
      if (col.min_val) details.push("Min: " + col.min_val);
      if (col.max_val) details.push("Max: " + col.max_val);
      if (col.mean_val) details.push("Media: " + col.mean_val);
      html += '<div class="analysis-card">';
      html += '<div class="analysis-card-name">' + escapeHtml(col.name) + '</div>';
      html += '<span class="analysis-card-type">' + escapeHtml(col.dtype) + '</span>';
      html += '<div class="analysis-card-detail">' + (details.join(" · ") || "—") + '</div>';
      html += '</div>';
    });
    html += '</div></div>';
  }

  // Anomalies
  if (data.anomalies && data.anomalies.length) {
    html += '<div class="analysis-section"><div class="analysis-section-title">⚠️ Anomalías</div>';
    data.anomalies.forEach(function(a) {
      html += '<div class="anomaly-item">' + escapeHtml(a) + '</div>';
    });
    html += '</div>';
  }

  // Insights
  if (data.insights && data.insights.length) {
    html += '<div class="analysis-section"><div class="analysis-section-title">💡 Insights</div>';
    data.insights.forEach(function(i) {
      html += '<div class="insight-item">' + escapeHtml(i) + '</div>';
    });
    html += '</div>';
  }

  // Suggested queries
  if (data.suggested_queries && data.suggested_queries.length) {
    html += '<div class="analysis-section"><div class="analysis-section-title">🔍 Consultas sugeridas</div>';
    data.suggested_queries.forEach(function(q) {
      html += '<span class="suggested-query" data-query="' + escapeHtml(q) + '" data-ds="' + data.id + '">' + escapeHtml(q) + '</span>';
    });
    html += '</div>';
  }

  content.innerHTML = html;

  // Bind clicks
  content.querySelectorAll(".suggested-query").forEach(function(sq) {
    sq.addEventListener("click", function() {
      datasetOverlay.hidden = true;
      queryDataset(parseInt(sq.dataset.ds), sq.dataset.query);
    });
  });

  datasetOverlay.hidden = false;
}

function queryDataset(datasetId, question) {
  appendMessage("user", "📊 [Consulta datos] " + question);
  showTyping();

  fetch(API + "/datasets/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dataset_id: datasetId, question: question }),
  })
  .then(function(res) {
    if (!res.ok) return res.json().then(function(e) { throw new Error(e.detail || "Error"); });
    return res.json();
  })
  .then(function(data) {
    removeTyping();
    var reply = "📊 **Resultado**\n\n";
    reply += "**Consulta:** " + data.generated_query + "\n\n";
    reply += data.result_summary + "\n\n";
    if (data.explanation) reply += "💡 " + data.explanation + "\n\n";
    if (data.result_data && data.result_data.length > 0) {
      var cols = Object.keys(data.result_data[0]);
      reply += cols.join(" | ") + "\n";
      data.result_data.slice(0, 10).forEach(function(row) {
        reply += cols.map(function(c) { return row[c] || "—"; }).join(" | ") + "\n";
      });
    }
    appendMessage("assistant", reply);
  })
  .catch(function(e) {
    removeTyping();
    appendMessage("assistant", "❌ Error: " + e.message);
  });
}

function loadDatasets() {
  fetch(API + "/datasets?limit=20")
  .then(function(res) { return res.json(); })
  .then(function(datasets) {
    datasetList.innerHTML = "";
    if (!datasets || datasets.length === 0) {
      datasetList.innerHTML = '<li class="conv-empty">Sin datasets aún</li>';
      return;
    }
    datasets.forEach(function(ds) {
      var li = document.createElement("li");
      li.className = "ds-item";
      li.innerHTML =
        '<span class="ds-item-name">📄 ' + escapeHtml(ds.filename) + '</span>' +
        '<span class="ds-item-meta">' + ds.row_count.toLocaleString() + ' filas · ' + ds.column_count + ' cols</span>';
      li.onclick = function() {
        currentDatasetId = ds.id;
        showDatasetAnalysis(ds);
        if (sidebarOpen) toggleSidebar();
      };
      datasetList.appendChild(li);
    });
  })
  .catch(function(e) { console.warn("Load datasets:", e); });
}

/* ═══ Stats Overlay ═══ */
function showStats() {
  var content = $("statsContent");
  content.innerHTML = '<div style="text-align:center;padding:20px"><span class="loading-spinner"></span></div>';
  statsOverlay.hidden = false;

  Promise.all([
    fetch(API + "/feedback/stats").then(function(r) { return r.json(); }).catch(function() { return {}; }),
    fetch(API + "/learn/stats").then(function(r) { return r.json(); }).catch(function() { return {}; }),
  ])
  .then(function(results) {
    var feedback = results[0] || {};
    var learn = results[1] || {};

    content.innerHTML =
      '<div class="stats-grid">' +
      '<div class="stat-card"><div class="stat-value">' + (learn.memory_entries || 0) + '</div><div class="stat-label">Memorias</div></div>' +
      '<div class="stat-card"><div class="stat-value">' + (feedback.total_rated || 0) + '</div><div class="stat-label">Calificadas</div></div>' +
      '<div class="stat-card"><div class="stat-value">' + (feedback.positive_pct || 0) + '%</div><div class="stat-label">Positivas</div></div>' +
      '<div class="stat-card"><div class="stat-value">' + (feedback.avg_score != null ? feedback.avg_score.toFixed(2) : "0") + '</div><div class="stat-label">Score prom.</div></div>' +
      '</div>' +
      '<div class="drill-block drill-block--accent">' +
      '<h3 class="drill-h">Sobre SCORPIO</h3>' +
      '<p class="drill-p">Asistente IA de prevención de riesgos. Aprende de sus errores, ' +
      'mantiene contexto entre conversaciones y analiza datos automáticamente.</p>' +
      '</div>';

    if (memoryPill) memoryPill.textContent = "🧠 " + (learn.memory_entries || 0);
  });
}

var btnViewStats = $("btnViewStats");
if (btnViewStats) btnViewStats.addEventListener("click", showStats);

/* ═══ Patterns Overlay ═══ */
function showPatterns() {
  var content = $("patternsContent");
  content.innerHTML = '<div style="text-align:center;padding:20px"><span class="loading-spinner"></span></div>';
  patternsOverlay.hidden = false;

  fetch(API + "/risk/patterns?limit=50")
  .then(function(res) {
    if (!res.ok) throw new Error("Error " + res.status);
    return res.json();
  })
  .then(function(patterns) {
    content.innerHTML = "";
    if (!patterns || patterns.length === 0) {
      content.innerHTML = '<p class="drill-p">No hay patrones indexados.</p>';
      return;
    }
    patterns.forEach(function(p) {
      var cat = (p.category || "").toLowerCase();
      var badgeClass = "";
      if (cat.indexOf("fraude") >= 0) badgeClass = "pattern-badge--fraude";
      else if (cat.indexOf("ciber") >= 0) badgeClass = "pattern-badge--ciber";
      else if (cat.indexOf("almac") >= 0) badgeClass = "pattern-badge--almacen";
      else if (cat.indexOf("continu") >= 0) badgeClass = "pattern-badge--continuidad";

      var card = document.createElement("div");
      card.className = "pattern-card";
      card.innerHTML =
        '<div class="pattern-card-header">' +
        '<span class="pattern-badge ' + badgeClass + '">' + escapeHtml(p.category) + '</span>' +
        (p.company ? '<span style="font-size:0.72rem;color:var(--text-muted)">🏢 ' + escapeHtml(p.company) + '</span>' : '') +
        '</div>' +
        '<div class="pattern-title">' + escapeHtml(p.title) + '</div>';
      card.style.cursor = "pointer";
      card.onclick = function() {
        patternsOverlay.hidden = true;
        input.value = p.title;
        send();
      };
      content.appendChild(card);
    });
  })
  .catch(function(e) {
    content.innerHTML = '<p class="drill-p" style="color:var(--danger)">Error: ' + escapeHtml(e.message) + '</p>';
  });
}

var btnViewPatterns = $("btnViewPatterns");
if (btnViewPatterns) btnViewPatterns.addEventListener("click", showPatterns);

/* ═══ Deep Audit / Zero-Day (Enterprise) ═══ */
function showDeepAudit() {
  var content = $("auditContent");
  content.innerHTML = '<div style="text-align:center;padding:20px"><span class="loading-spinner"></span><br><br>Ejecutando agentes de auditoría...</div>';
  auditOverlay.hidden = false;

  fetch(API + "/drill/audit")
  .then(function(res) {
    if (!res.ok) throw new Error("Error " + res.status);
    return res.json();
  })
  .then(function(data) {
    content.innerHTML =
      '<div class="drill-block" style="border-left: 4px solid var(--danger); padding-left: 12px;">' +
      '<h3 class="drill-h" style="color:var(--danger)">Vulnerabilidades Críticas (Zero-Day)</h3>' +
      '<p class="drill-p">' + escapeHtml(data.critical_findings) + '</p>' +
      '</div>' +
      '<div class="drill-block" style="border-left: 4px solid var(--warning); padding-left: 12px; margin-top:16px;">' +
      '<h3 class="drill-h" style="color:var(--warning)">Tendencias de Riesgo Corporativo</h3>' +
      '<p class="drill-p">' + escapeHtml(data.risk_trends) + '</p>' +
      '</div>' +
      '<div class="drill-block drill-block--accent" style="margin-top:16px;">' +
      '<h3 class="drill-h">Sugerencia de Remediación Automática</h3>' +
      '<p class="drill-p">' + escapeHtml(data.remediation) + '</p>' +
      '</div>' + 
      '<div style="margin-top:20px;text-align:center;">' +
      '<button class="btn-new" onclick="$(\'auditOverlay\').hidden=true; input.value=\'Genera un plan de acción para las vulnerabilidades zero-day detectadas\'; send();" style="display:inline-block; max-width: 300px;">Generar Plan de Acción</button>' +
      '</div>';
  })
  .catch(function(e) {
    content.innerHTML = '<p class="drill-p" style="color:var(--danger)">La función de Auditoría Predictiva profunda requiere la API habilitada. Error: ' + escapeHtml(e.message) + '</p>';
  });
}

var btnDeepAudit = $("btnDeepAudit");
if (btnDeepAudit) btnDeepAudit.addEventListener("click", showDeepAudit);

/* ═══ Drill ═══ */
function closeDrill() { if (drillOverlay) drillOverlay.hidden = true; }

function fillDrillPanel(d) {
  $("drillTitle").textContent = d.title || "Simulacro";
  $("drillMeta").textContent = d.pattern_id != null ? "Patrón #" + d.pattern_id + " · " + d.category : (d.category || "");
  $("drillSetup").textContent = d.setup || "";

  var inj = $("drillInjects");
  inj.innerHTML = "";
  (d.injects || []).forEach(function(t) {
    var li = document.createElement("li");
    li.textContent = t;
    inj.appendChild(li);
  });

  var deb = $("drillDebrief");
  deb.innerHTML = "";
  (d.debrief || []).forEach(function(t) {
    var li = document.createElement("li");
    li.textContent = t;
    deb.appendChild(li);
  });

  $("drillPrev").textContent = d.prevention_reminder || "—";
}

function openDrill() {
  if (!drillOverlay) return;
  drillOverlay.hidden = false;
  $("drillTitle").textContent = "Generando escenario…";
  $("drillMeta").textContent = "";
  $("drillSetup").textContent = "";
  $("drillInjects").innerHTML = '<li><span class="loading-spinner"></span></li>';
  $("drillDebrief").innerHTML = "";
  $("drillPrev").textContent = "";

  fetch(API + "/drill/random")
  .then(function(res) {
    if (!res.ok) throw new Error("Error " + res.status);
    return res.json();
  })
  .then(function(d) { fillDrillPanel(d); })
  .catch(function(e) {
    $("drillTitle").textContent = "No se pudo generar";
    $("drillSetup").textContent = e.message || "Error de red";
    $("drillInjects").innerHTML = "";
  });
}

document.querySelectorAll("[data-drill]").forEach(function(btn) {
  btn.addEventListener("click", openDrill);
});
if (drillClose) drillClose.addEventListener("click", closeDrill);
if (drillOverlay) drillOverlay.addEventListener("click", function(e) { if (e.target === drillOverlay) closeDrill(); });

/* ── Generic overlay closers ── */
function setupOverlayClose(overlay, closeBtnId) {
  var closeBtn = $(closeBtnId);
  if (closeBtn) closeBtn.addEventListener("click", function() { overlay.hidden = true; });
  if (overlay) overlay.addEventListener("click", function(e) { if (e.target === overlay) overlay.hidden = true; });
}

setupOverlayClose(datasetOverlay, "datasetOverlayClose");
setupOverlayClose(statsOverlay, "statsOverlayClose");
setupOverlayClose(patternsOverlay, "patternsOverlayClose");
setupOverlayClose(auditOverlay, "auditOverlayClose");

document.addEventListener("keydown", function(e) {
  if (e.key === "Escape") {
    [drillOverlay, datasetOverlay, statsOverlay, patternsOverlay, auditOverlay].forEach(function(o) {
      if (o && !o.hidden) o.hidden = true;
    });
  }
});

/* ═══ Event Bindings ═══ */
btnSend.addEventListener("click", send);
btnNewChat.addEventListener("click", newChat);

input.addEventListener("keydown", function(e) {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
});

input.addEventListener("input", function() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
});

/* ── Drag and Drop ── */
var mainArea = document.querySelector(".main");
if (mainArea) {
  mainArea.addEventListener("dragover", function(e) {
    e.preventDefault();
    mainArea.style.outline = "2px dashed var(--accent)";
    mainArea.style.outlineOffset = "-4px";
  });
  mainArea.addEventListener("dragleave", function() {
    mainArea.style.outline = "";
    mainArea.style.outlineOffset = "";
  });
  mainArea.addEventListener("drop", function(e) {
    e.preventDefault();
    mainArea.style.outline = "";
    mainArea.style.outlineOffset = "";
    var file = e.dataTransfer.files[0];
    if (file) uploadFile(file);
  });
}

/* ═══ Init ═══ */
renderChips();
loadConversations();
loadDatasets();

fetch(API + "/learn/stats")
.then(function(r) { return r.json(); })
.then(function(d) {
  if (memoryPill) memoryPill.textContent = "🧠 " + (d.memory_entries || 0);
})
.catch(function() {});

console.log("✅ SCORPIO IA frontend loaded");
