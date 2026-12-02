"""Interfaz HTML de chat para RegulAI conectada a FastAPI (:8088)."""
import json

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>RegulAI</title>
  <style>
    :root {
      --bg: #0b1120;
      --surface: #111827;
      --card: #1e293b;
      --card-hover: #273549;
      --border: #293548;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #0ea5e9;
      --accent-soft: rgba(14, 165, 233, 0.14);
      --compare: #8b5cf6;
      --compare-soft: rgba(139, 92, 246, 0.15);
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      height: 100%;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    body {
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    /* Barra superior */
    header {
      flex: 0 0 auto;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 10px 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 700;
      font-size: 1.08rem;
      letter-spacing: -0.2px;
    }
    .logo-dot {
      width: 10px;
      height: 10px;
      border-radius: 3px;
      background: linear-gradient(135deg, var(--accent), var(--compare));
    }
    .nav-tabs {
      display: flex;
      background: var(--bg);
      padding: 4px;
      border-radius: 10px;
      border: 1px solid var(--border);
      gap: 4px;
    }
    .nav-tab {
      border: none;
      background: transparent;
      color: var(--muted);
      padding: 6px 16px;
      border-radius: 7px;
      font-size: 0.86rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .nav-tab:hover { color: var(--text); }
    .nav-tab.active-preguntar {
      background: var(--accent);
      color: #fff;
    }
    .nav-tab.active-comparar {
      background: var(--compare);
      color: #fff;
    }
    .header-right {
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 0.8rem;
    }
    .docs-link {
      color: var(--muted);
      text-decoration: none;
    }
    .docs-link:hover { color: var(--text); }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--muted);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--muted); }
    .dot.ok { background: var(--ok); }
    .dot.warn { background: var(--warn); }
    .dot.err { background: var(--err); }

    /* Contenedor central de chat */
    .workspace {
      flex: 1 1 auto;
      display: flex;
      flex-direction: column;
      min-height: 0;
      width: 100%;
      max-width: 920px;
      margin: 0 auto;
    }

    /* Subcabecera de sección para diferenciar Consultas vs Comparación */
    .section-banner {
      flex: 0 0 auto;
      margin: 12px 16px 0;
      padding: 8px 14px;
      border-radius: 10px;
      font-size: 0.82rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .section-banner.preguntar {
      background: var(--accent-soft);
      border: 1px solid rgba(14, 165, 233, 0.3);
      color: #bae6fd;
    }
    .section-banner.comparar {
      background: var(--compare-soft);
      border: 1px solid rgba(139, 92, 246, 0.35);
      color: #ddd6fe;
    }
    .clear-btn {
      background: transparent;
      border: 1px solid currentColor;
      color: inherit;
      opacity: 0.8;
      border-radius: 6px;
      padding: 3px 9px;
      font-size: 0.75rem;
      cursor: pointer;
    }
    .clear-btn:hover { opacity: 1; }

    /* Área de mensajes */
    .chat-scroll {
      flex: 1 1 auto;
      overflow-y: auto;
      padding: 18px 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .empty-state {
      margin: auto 0;
      text-align: center;
      padding: 28px 16px;
    }
    .empty-state h2 {
      margin: 0 0 6px;
      font-size: 1.25rem;
      font-weight: 600;
    }
    .empty-state p {
      margin: 0 0 18px;
      color: var(--muted);
      font-size: 0.9rem;
    }
    .examples-label {
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin-bottom: 10px;
    }
    .examples-grid {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 8px;
      max-width: 680px;
      margin: 0 auto;
    }
    .example-btn {
      background: var(--surface);
      border: 1px solid var(--border);
      color: var(--text);
      border-radius: 10px;
      padding: 9px 13px;
      font-size: 0.83rem;
      cursor: pointer;
      text-align: left;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .example-btn:hover {
      background: var(--card);
      border-color: var(--accent);
    }
    .example-btn.compare:hover {
      border-color: var(--compare);
    }
    .example-tag {
      display: block;
      font-size: 0.72rem;
      color: var(--muted);
      margin-bottom: 2px;
    }

    /* Burbujas */
    .bubble-row {
      display: flex;
      flex-direction: column;
    }
    .bubble-row.user { align-items: flex-end; }
    .bubble-row.bot { align-items: flex-start; }

    .bubble {
      max-width: 82%;
      border-radius: 16px;
      padding: 12px 15px;
      line-height: 1.55;
      font-size: 0.94rem;
    }
    .bubble-row.user .bubble {
      background: #0369a1;
      color: #fff;
      border-bottom-right-radius: 4px;
    }
    .bubble-row.user.compare-msg .bubble {
      background: #6d28d9;
    }
    .bubble-row.bot .bubble {
      background: var(--surface);
      border: 1px solid var(--border);
      border-bottom-left-radius: 4px;
      width: 100%;
      max-width: 88%;
    }
    .bubble-row.bot.err .bubble {
      border-color: rgba(239, 68, 68, 0.5);
      color: #fecaca;
    }
    .bubble-meta {
      font-size: 0.74rem;
      color: var(--muted);
      margin-bottom: 5px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .bubble-row.user .bubble-meta {
      color: rgba(255, 255, 255, 0.78);
    }
    .answer-text { white-space: pre-wrap; }
    .cite-badge {
      display: inline-block;
      background: rgba(14, 165, 233, 0.18);
      color: #7dd3fc;
      border: 1px solid rgba(14, 165, 233, 0.45);
      border-radius: 5px;
      padding: 0 5px;
      font-size: 0.8em;
      font-weight: 600;
    }

    /* Desplegables de citas y traza */
    details {
      margin-top: 10px;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 12px;
    }
    summary {
      cursor: pointer;
      font-size: 0.83rem;
      font-weight: 600;
      color: #7dd3fc;
      user-select: none;
    }
    .compare-mode summary { color: #c4b5fd; }
    .source-item {
      border-top: 1px solid var(--border);
      margin-top: 8px;
      padding-top: 8px;
      font-size: 0.83rem;
    }
    .source-item:first-of-type { border-top: none; }
    .source-head { font-weight: 600; margin-bottom: 3px; }
    .source-tags { color: var(--muted); font-size: 0.76rem; margin-bottom: 4px; }
    .source-tags a { color: #7dd3fc; }
    .fragment {
      background: var(--surface);
      border-left: 3px solid var(--accent);
      padding: 6px 10px;
      font-size: 0.81rem;
      white-space: pre-wrap;
      color: #cbd5e1;
      border-radius: 0 6px 6px 0;
    }
    .trace-step {
      border-top: 1px solid var(--border);
      margin-top: 6px;
      padding-top: 6px;
      font-size: 0.79rem;
      color: #cbd5e1;
    }
    .trace-step code {
      background: var(--surface);
      padding: 2px 5px;
      border-radius: 4px;
      font-size: 0.76rem;
    }

    /* Barra inferior fija de escritura */
    .composer-wrap {
      flex: 0 0 auto;
      padding: 10px 16px 16px;
      background: linear-gradient(to top, var(--bg) 80%, transparent);
    }
    .composer {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
    }
    .composer-filters {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .pill-select {
      font: inherit;
      font-size: 0.8rem;
      color: var(--text);
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 10px;
      cursor: pointer;
    }
    .vs-label {
      font-size: 0.78rem;
      color: var(--muted);
      font-weight: 600;
    }
    .composer-input-row {
      display: flex;
      align-items: flex-end;
      gap: 10px;
    }
    textarea {
      flex: 1;
      font: inherit;
      font-size: 0.94rem;
      color: var(--text);
      background: transparent;
      border: none;
      outline: none;
      resize: none;
      min-height: 24px;
      max-height: 150px;
      line-height: 1.45;
      padding: 4px 2px;
    }
    .send-btn {
      flex: 0 0 auto;
      border: none;
      border-radius: 10px;
      padding: 9px 16px;
      font: inherit;
      font-size: 0.86rem;
      font-weight: 600;
      color: #fff;
      background: var(--accent);
      cursor: pointer;
      transition: opacity 0.15s ease;
    }
    .send-btn.compare { background: var(--compare); }
    .send-btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .hint {
      font-size: 0.72rem;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      padding: 0 4px;
    }

    /* Animación escribiendo */
    .typing {
      display: inline-flex;
      gap: 4px;
      align-items: center;
      color: var(--muted);
      font-size: 0.86rem;
    }
    .typing span {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--muted);
      animation: bounce 1.2s infinite ease-in-out;
    }
    .typing span:nth-child(2) { animation-delay: 0.2s; }
    .typing span:nth-child(3) { animation-delay: 0.4s; }
    @keyframes bounce {
      0%, 80%, 100% { opacity: 0.3; transform: scale(0.85); }
      40% { opacity: 1; transform: scale(1); }
    }

    .hidden { display: none !important; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="logo-dot"></span>
      <span>RegulAI</span>
    </div>

    <div class="nav-tabs" role="tablist">
      <button type="button" class="nav-tab active-preguntar" id="tab-preguntar">Consultas</button>
      <button type="button" class="nav-tab" id="tab-comparar">Comparación</button>
    </div>

    <div class="header-right">
      <a class="docs-link" href="/docs" target="_blank">API Docs</a>
      <div class="status-pill" id="health-pill">
        <span class="dot" id="health-dot"></span>
        <span id="health-text">Conectando...</span>
      </div>
    </div>
  </header>

  <main class="workspace">
    <!-- Banner de sección activo -->
    <div class="section-banner preguntar" id="banner-preguntar">
      <span><strong>Consultas</strong> — Preguntas sobre ordenanzas, PGOU y normativa aplicable</span>
      <button type="button" class="clear-btn" id="clear-preguntar">Limpiar chat</button>
    </div>
    <div class="section-banner comparar hidden" id="banner-comparar">
      <span><strong>Comparación</strong> — Contrasta la normativa entre dos municipios</span>
      <button type="button" class="clear-btn" id="clear-comparar">Limpiar chat</button>
    </div>

    <!-- Hilo 1: Consultas -->
    <section class="chat-scroll" id="chat-preguntar">
      <div class="empty-state" id="empty-preguntar">
        <h2>¿Qué necesitas consultar?</h2>
        <p>Pregunta sobre requisitos, licencias, tasas o normativa municipal.</p>
        <div class="examples-label">Ejemplos de consulta</div>
        <div class="examples-grid">
          <button type="button" class="example-btn" data-mode="preguntar" data-m="bilbao" data-a="antenas" data-q="¿Qué regula la ordenanza de antenas de Bilbao?">
            <span class="example-tag">Ejemplo · Bilbao / Antenas</span>
            ¿Qué regula la ordenanza de antenas de Bilbao?
          </button>
          <button type="button" class="example-btn" data-mode="preguntar" data-m="muskiz" data-a="antenas" data-q="¿Qué normativa aplica para instalar una antena en Muskiz?">
            <span class="example-tag">Ejemplo · Muskiz / Escalado</span>
            ¿Qué normativa aplica para instalar una antena en Muskiz?
          </button>
          <button type="button" class="example-btn" data-mode="preguntar" data-m="bilbao" data-a="" data-q="¿Cuántas normas y fragmentos hay registrados para Bilbao?">
            <span class="example-tag">Ejemplo · Estadísticas</span>
            ¿Cuántas normas y fragmentos hay registrados para Bilbao?
          </button>
        </div>
      </div>
    </section>

    <!-- Hilo 2: Comparación (totalmente separado) -->
    <section class="chat-scroll compare-mode hidden" id="chat-comparar">
      <div class="empty-state" id="empty-comparar">
        <h2>Comparar dos municipios</h2>
        <p>Elige dos localidades abajo y escribe el tema que quieres contrastar.</p>
        <div class="examples-label">Ejemplos para comparar</div>
        <div class="examples-grid">
          <button type="button" class="example-btn compare" data-mode="comparar" data-ma="bilbao" data-mb="basauri" data-q="Instalación de terrazas de hostelería en vía pública">
            <span class="example-tag">Ejemplo · Bilbao vs Basauri</span>
            Instalación de terrazas de hostelería en vía pública
          </button>
          <button type="button" class="example-btn compare" data-mode="comparar" data-ma="bilbao" data-mb="muskiz" data-q="Instalación de antenas y estaciones base de telefonía">
            <span class="example-tag">Ejemplo · Bilbao vs Muskiz</span>
            Instalación de antenas y estaciones base de telefonía
          </button>
          <button type="button" class="example-btn compare" data-mode="comparar" data-ma="barakaldo" data-mb="muskiz" data-q="Impuesto sobre construcciones, instalaciones y obras (ICIO)">
            <span class="example-tag">Ejemplo · Barakaldo vs Muskiz</span>
            Impuesto sobre construcciones, instalaciones y obras (ICIO)
          </button>
        </div>
      </div>
    </section>

    <!-- Barra inferior de escritura -->
    <div class="composer-wrap">
      <div class="composer">
        <div class="composer-filters" id="filters-preguntar">
          <select class="pill-select" id="municipio" title="Municipio">
            <option value="">Municipio: Automático</option>
            <option value="bilbao">Bilbao</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="basauri">Basauri</option>
            <option value="portugalete">Portugalete</option>
            <option value="muskiz">Muskiz</option>
            <option value="general">Estatal / Autonómica</option>
          </select>
          <select class="pill-select" id="ambito" title="Ámbito">
            <option value="">Ámbito: Automático</option>
            <option value="construccion">Construcción</option>
            <option value="eventos_via_publica">Eventos y vía pública</option>
            <option value="antenas">Antenas</option>
            <option value="estetica">Estética y fachadas</option>
            <option value="fiscal">Fiscal / Tasas</option>
            <option value="general">General</option>
          </select>
        </div>

        <div class="composer-filters hidden" id="filters-comparar">
          <select class="pill-select" id="municipio_a" title="Municipio A">
            <option value="bilbao">Bilbao</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="basauri">Basauri</option>
            <option value="portugalete">Portugalete</option>
            <option value="muskiz">Muskiz</option>
          </select>
          <span class="vs-label">vs</span>
          <select class="pill-select" id="municipio_b" title="Municipio B">
            <option value="basauri">Basauri</option>
            <option value="muskiz">Muskiz</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="portugalete">Portugalete</option>
            <option value="bilbao">Bilbao</option>
          </select>
        </div>

        <div class="composer-input-row">
          <textarea id="prompt" rows="1" placeholder="Escribe tu consulta..."></textarea>
          <button type="button" class="send-btn" id="send-btn">Enviar</button>
        </div>

        <div class="hint">
          <span>Enter para enviar · Shift+Enter para salto de línea</span>
          <span id="sending-note"></span>
        </div>
      </div>
    </div>
  </main>

  <script>
    const API_BASE = __API_BASE__;
    const newUuid = () => (crypto.randomUUID ? crypto.randomUUID() : '00000000-0000-4000-8000-000000000001');
    const sessions = { preguntar: newUuid(), comparar: newUuid() };

    let mode = 'preguntar';
    const tabPreguntar = document.getElementById('tab-preguntar');
    const tabComparar = document.getElementById('tab-comparar');
    const bannerPreguntar = document.getElementById('banner-preguntar');
    const bannerComparar = document.getElementById('banner-comparar');
    const chatPreguntar = document.getElementById('chat-preguntar');
    const chatComparar = document.getElementById('chat-comparar');
    const filtersPreguntar = document.getElementById('filters-preguntar');
    const filtersComparar = document.getElementById('filters-comparar');
    const promptEl = document.getElementById('prompt');
    const sendBtn = document.getElementById('send-btn');

    function setMode(next) {
      mode = next;
      const isCompare = mode === 'comparar';
      tabPreguntar.className = 'nav-tab' + (isCompare ? '' : ' active-preguntar');
      tabComparar.className = 'nav-tab' + (isCompare ? ' active-comparar' : '');
      bannerPreguntar.classList.toggle('hidden', isCompare);
      bannerComparar.classList.toggle('hidden', !isCompare);
      chatPreguntar.classList.toggle('hidden', isCompare);
      chatComparar.classList.toggle('hidden', !isCompare);
      filtersPreguntar.classList.toggle('hidden', isCompare);
      filtersComparar.classList.toggle('hidden', !isCompare);
      sendBtn.classList.toggle('compare', isCompare);
      promptEl.placeholder = isCompare
        ? 'Escribe el tema que quieres comparar entre ambos municipios...'
        : 'Escribe tu consulta...';
      promptEl.focus();
    }

    tabPreguntar.onclick = () => setMode('preguntar');
    tabComparar.onclick = () => setMode('comparar');

    function clearChat(targetMode) {
      const container = targetMode === 'comparar' ? chatComparar : chatPreguntar;
      const emptyId = targetMode === 'comparar' ? 'empty-comparar' : 'empty-preguntar';
      Array.from(container.children).forEach((el) => {
        if (el.id !== emptyId) el.remove();
      });
      document.getElementById(emptyId).classList.remove('hidden');
      sessions[targetMode] = newUuid();
    }
    document.getElementById('clear-preguntar').onclick = () => clearChat('preguntar');
    document.getElementById('clear-comparar').onclick = () => clearChat('comparar');

    document.querySelectorAll('.example-btn').forEach((btn) => {
      btn.onclick = () => {
        setMode(btn.dataset.mode);
        if (mode === 'preguntar') {
          document.getElementById('municipio').value = btn.dataset.m || '';
          document.getElementById('ambito').value = btn.dataset.a || '';
        } else {
          document.getElementById('municipio_a').value = btn.dataset.ma;
          document.getElementById('municipio_b').value = btn.dataset.mb;
        }
        promptEl.value = btn.dataset.q;
        autoResize();
        promptEl.focus();
      };
    });

    function autoResize() {
      promptEl.style.height = 'auto';
      promptEl.style.height = Math.min(promptEl.scrollHeight, 150) + 'px';
    }
    promptEl.addEventListener('input', autoResize);

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function formatAnswer(text) {
      return esc(text).replace(/\\[(F\\d+)\\]/g, '<span class="cite-badge">[$1]</span>');
    }

    async function checkHealth() {
      const dot = document.getElementById('health-dot');
      const txt = document.getElementById('health-text');
      try {
        const res = await fetch(`${API_BASE}/health`);
        const data = await res.json();
        const svcs = data.servicios || {};
        const down = Object.entries(svcs).filter(([, ok]) => !ok).map(([k]) => k);
        if (res.ok) {
          dot.className = 'dot ok';
          txt.textContent = 'En línea';
        } else {
          dot.className = 'dot warn';
          txt.textContent = 'Degradado: ' + (down.join(', ') || 'revisar');
        }
      } catch {
        dot.className = 'dot err';
        txt.textContent = 'Sin conexión';
      }
    }
    checkHealth();

    function getContainer(targetMode) {
      const container = targetMode === 'comparar' ? chatComparar : chatPreguntar;
      const empty = document.getElementById(targetMode === 'comparar' ? 'empty-comparar' : 'empty-preguntar');
      empty.classList.add('hidden');
      return container;
    }

    function appendUserBubble(targetMode, label, text) {
      const container = getContainer(targetMode);
      const row = document.createElement('div');
      row.className = 'bubble-row user' + (targetMode === 'comparar' ? ' compare-msg' : '');
      row.innerHTML = `<div class="bubble"><div class="bubble-meta">${esc(label)}</div><div class="answer-text">${esc(text)}</div></div>`;
      container.appendChild(row);
      container.scrollTop = container.scrollHeight;
    }

    function appendTypingBubble(targetMode) {
      const container = getContainer(targetMode);
      const row = document.createElement('div');
      row.className = 'bubble-row bot';
      row.innerHTML = `<div class="bubble"><div class="typing"><span></span><span></span><span></span> Buscando normativa...</div></div>`;
      container.appendChild(row);
      container.scrollTop = container.scrollHeight;
      return row;
    }

    function renderBotBubble(row, targetMode, data, isError = false) {
      if (isError) {
        row.className = 'bubble-row bot err';
        row.innerHTML = `<div class="bubble"><div class="bubble-meta">Error</div><div class="answer-text">${esc(data)}</div></div>`;
        return;
      }
      const traza = data.traza || {};
      const fuentes = data.fuentes || [];
      const meta = `${esc(traza.pasos ?? '-')} pasos · ${esc(traza.tiempo_ms ?? '-')} ms`;

      let fuentesHtml = '';
      if (fuentes.length) {
        const items = fuentes.map((f) => {
          const urlOk = f.fuente_url && /^https?:\\/\\//i.test(f.fuente_url);
          const urlHtml = urlOk ? ` · <a href="${esc(f.fuente_url)}" target="_blank" rel="noopener">Abrir fuente</a>` : '';
          const scoreTxt = f.score !== null && f.score !== undefined ? `score ${Number(f.score).toFixed(4)}` : 'consulta directa';
          return `
            <div class="source-item">
              <div class="source-head"><span class="cite-badge">[${esc(f.id)}]</span> ${esc(f.titulo_norma)}${f.articulo ? ' — ' + esc(f.articulo) : ''}</div>
              <div class="source-tags">
                ${esc(f.municipio || '-')} · ${esc(f.rango || '-')} · ${esc(f.vigencia || '-')} · ${esc(scoreTxt)}${f.boletin ? ' · ' + esc(f.boletin) : ''}${urlHtml}
              </div>
              <div class="fragment">${esc(f.fragmento)}${f.fragmento_recortado ? '…' : ''}</div>
            </div>`;
        }).join('');
        fuentesHtml = `<details><summary>Fuentes y citas verificadas (${fuentes.length})</summary>${items}</details>`;
      }

      const tools = traza.herramientas || [];
      let trazaHtml = '';
      if (tools.length) {
        const steps = tools.map((t) => {
          const intentos = (t.intentos || []).map((i) => `${i.rango || i.municipio || ''}:${i.hits ?? '-'}`).join(', ');
          return `
            <div class="trace-step">
              <strong>Paso ${esc(t.paso)}:</strong> <code>${esc(t.herramienta)}</code> (${esc(t.tiempo_ms)} ms)
              ${t.escalado ? ' · <span style="color:var(--warn);">escalado</span>' : ''}
              ${intentos ? ` · <code>${esc(intentos)}</code>` : ''}
              <div><code>${esc(JSON.stringify(t.argumentos))}</code></div>
            </div>`;
        }).join('');
        trazaHtml = `<details><summary>Traza del agente (${tools.length} pasos de herramienta)</summary>${steps}</details>`;
      }

      row.className = 'bubble-row bot';
      row.innerHTML = `
        <div class="bubble">
          <div class="bubble-meta">${meta}</div>
          <div class="answer-text">${formatAnswer(data.respuesta)}</div>
          ${fuentesHtml}
          ${trazaHtml}
        </div>`;
      const container = targetMode === 'comparar' ? chatComparar : chatPreguntar;
      container.scrollTop = container.scrollHeight;
    }

    async function send() {
      const text = promptEl.value.trim();
      if (!text) return;
      const currentMode = mode;
      sendBtn.disabled = true;

      let endpoint = '/preguntar';
      let payload = { pregunta: text, sesion_id: sessions[currentMode] };
      let label = 'Consulta';
      if (currentMode === 'preguntar') {
        const m = document.getElementById('municipio').value;
        const a = document.getElementById('ambito').value;
        if (m) payload.municipio = m;
        if (a) payload.ambito = a;
        if (m || a) label = [m, a].filter(Boolean).join(' · ');
      } else {
        endpoint = '/comparar';
        const ma = document.getElementById('municipio_a').value;
        const mb = document.getElementById('municipio_b').value;
        payload = { tema: text, municipio_a: ma, municipio_b: mb, sesion_id: sessions[currentMode] };
        label = `${ma} vs ${mb}`;
      }

      promptEl.value = '';
      autoResize();
      appendUserBubble(currentMode, label, text);
      const botRow = appendTypingBubble(currentMode);

      try {
        const res = await fetch(`${API_BASE}${endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const body = await res.json();
        if (!res.ok) {
          renderBotBubble(botRow, currentMode, `HTTP ${res.status}: ${JSON.stringify(body.detail || body)}`, true);
        } else {
          renderBotBubble(botRow, currentMode, body);
        }
      } catch (err) {
        renderBotBubble(botRow, currentMode, `Error de conexión: ${err.message}`, true);
      } finally {
        sendBtn.disabled = false;
        promptEl.focus();
      }
    }

    sendBtn.onclick = send;
    promptEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        send();
      }
    });
  </script>
</body>
</html>
"""


def render_chat_html(api_base: str = '') -> str:
    """Devuelve el HTML de la interfaz de chat apuntando a `api_base`."""
    return _HTML_TEMPLATE.replace('__API_BASE__', json.dumps(api_base))


def create_standalone_app(api_base: str = 'http://127.0.0.1:8089') -> FastAPI:
    """App independiente por si se ejecuta la UI en otro puerto."""
    ui = FastAPI(title='RegulAI UI', docs_url=None, redoc_url=None)

    @ui.get('/', response_class=HTMLResponse)
    def index():
        return HTMLResponse(render_chat_html(api_base=api_base))

    return ui


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(create_standalone_app(), host='127.0.0.1', port=8088)
