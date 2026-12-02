"""Interfaz HTML ligera para el asistente RegulAI conectada a FastAPI (:8088)."""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>RegulAI — Asistente Normativo Local</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #111827;
      --card: #1e293b;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-dark: #0284c7;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
      min-height: 100vh;
    }
    header {
      background: var(--panel);
      border-bottom: 1px solid var(--border);
      padding: 14px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand h1 { margin: 0; font-size: 1.15rem; letter-spacing: 0.2px; }
    .brand span { font-size: 0.8rem; color: var(--muted); }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 0.8rem;
      padding: 5px 12px;
      border-radius: 999px;
      background: var(--card);
      border: 1px solid var(--border);
    }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--muted); }
    .dot.ok { background: var(--ok); }
    .dot.warn { background: var(--warn); }
    .dot.err { background: var(--err); }
    main {
      width: 100%;
      max-width: 980px;
      margin: 0 auto;
      padding: 18px 16px 28px;
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .controls {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }
    .tabs { display: flex; gap: 6px; }
    .tab {
      background: var(--card);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 12px;
      cursor: pointer;
      font-size: 0.85rem;
    }
    .tab.active {
      background: var(--accent-dark);
      color: #fff;
      border-color: var(--accent);
    }
    select, textarea, button {
      font: inherit;
      color: var(--text);
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
    }
    textarea {
      width: 100%;
      min-height: 70px;
      resize: vertical;
      line-height: 1.4;
    }
    button.primary {
      background: var(--accent-dark);
      border-color: var(--accent);
      color: #fff;
      font-weight: 600;
      cursor: pointer;
      padding: 9px 18px;
    }
    button.primary:disabled { opacity: 0.55; cursor: not-allowed; }
    .examples { display: flex; flex-wrap: wrap; gap: 6px; }
    .chip {
      font-size: 0.78rem;
      padding: 4px 9px;
      border-radius: 999px;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--muted);
      cursor: pointer;
    }
    .chip:hover { color: var(--text); border-color: var(--accent); }
    #chat {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .msg {
      border-radius: 12px;
      padding: 14px;
      border: 1px solid var(--border);
      background: var(--panel);
    }
    .msg.user {
      background: #172554;
      border-color: #1d4ed8;
      align-self: flex-end;
      max-width: 85%;
    }
    .msg-meta {
      font-size: 0.75rem;
      color: var(--muted);
      margin-bottom: 6px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .answer-text {
      white-space: pre-wrap;
      line-height: 1.55;
      font-size: 0.95rem;
    }
    .cite-badge {
      display: inline-block;
      background: #0c4a6e;
      color: #7dd3fc;
      border: 1px solid #0284c7;
      border-radius: 4px;
      padding: 0 4px;
      font-size: 0.8em;
      font-weight: 600;
    }
    details {
      margin-top: 10px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
    }
    summary {
      cursor: pointer;
      font-weight: 600;
      font-size: 0.86rem;
      color: var(--accent);
    }
    .source-item {
      border-top: 1px solid var(--border);
      margin-top: 8px;
      padding-top: 8px;
      font-size: 0.84rem;
    }
    .source-item:first-of-type { border-top: none; }
    .source-head { font-weight: 600; margin-bottom: 3px; }
    .source-tags { color: var(--muted); font-size: 0.78rem; margin-bottom: 4px; }
    .fragment {
      background: var(--bg);
      border-left: 3px solid var(--accent);
      padding: 6px 10px;
      font-size: 0.82rem;
      white-space: pre-wrap;
      color: #cbd5e1;
      margin-top: 4px;
    }
    .trace-step {
      border-top: 1px solid var(--border);
      margin-top: 6px;
      padding-top: 6px;
      font-size: 0.8rem;
      color: #cbd5e1;
    }
    .trace-step code {
      background: var(--bg);
      padding: 2px 5px;
      border-radius: 4px;
      font-size: 0.78rem;
    }
    a { color: var(--accent); }
    .hidden { display: none; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>RegulAI</h1>
      <span>Asistente Normativo Local · ES + PostgreSQL + vLLM</span>
    </div>
    <div style="display:flex; gap:10px; align-items:center;">
      <a href="/docs" target="_blank" style="font-size:0.82rem;">Swagger /docs</a>
      <div class="status-pill" id="health-pill" title="Estado de servicios">
        <span class="dot" id="health-dot"></span>
        <span id="health-text">Comprobando servicios...</span>
      </div>
    </div>
  </header>

  <main>
    <section class="controls">
      <div class="row" style="justify-content:space-between;">
        <div class="tabs">
          <button type="button" class="tab active" id="tab-preguntar">Consulta (/preguntar)</button>
          <button type="button" class="tab" id="tab-comparar">Comparar (/comparar)</button>
        </div>
        <span style="font-size:0.78rem; color:var(--muted);">Sesión: <code id="session-label"></code></span>
      </div>

      <div class="row" id="filters-preguntar">
        <label style="font-size:0.82rem;">Municipio:
          <select id="municipio">
            <option value="">(Automático / todos)</option>
            <option value="bilbao">Bilbao</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="basauri">Basauri</option>
            <option value="portugalete">Portugalete</option>
            <option value="muskiz">Muskiz</option>
            <option value="general">General (Estatal/Autonómica)</option>
          </select>
        </label>
        <label style="font-size:0.82rem;">Ámbito:
          <select id="ambito">
            <option value="">(Automático)</option>
            <option value="construccion">Construcción</option>
            <option value="eventos_via_publica">Eventos y vía pública</option>
            <option value="antenas">Antenas</option>
            <option value="estetica">Estética y fachadas</option>
            <option value="fiscal">Fiscal / Tasas</option>
            <option value="general">General</option>
          </select>
        </label>
      </div>

      <div class="row hidden" id="filters-comparar">
        <label style="font-size:0.82rem;">Municipio A:
          <select id="municipio_a">
            <option value="bilbao">Bilbao</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="basauri">Basauri</option>
            <option value="portugalete">Portugalete</option>
            <option value="muskiz">Muskiz</option>
          </select>
        </label>
        <label style="font-size:0.82rem;">Municipio B:
          <select id="municipio_b">
            <option value="muskiz">Muskiz</option>
            <option value="basauri">Basauri</option>
            <option value="barakaldo">Barakaldo</option>
            <option value="portugalete">Portugalete</option>
            <option value="bilbao">Bilbao</option>
          </select>
        </label>
      </div>

      <textarea id="prompt" placeholder="Escribe tu consulta normativa (ej. ¿Qué requisitos exige Bilbao para instalar antenas en fachada?)"></textarea>

      <div class="row" style="justify-content:space-between;">
        <div class="examples">
          <button type="button" class="chip" data-mode="preguntar" data-m="bilbao" data-a="antenas" data-q="¿Qué regula la ordenanza de antenas de Bilbao?">Antenas Bilbao</button>
          <button type="button" class="chip" data-mode="preguntar" data-m="muskiz" data-a="antenas" data-q="¿Qué normativa aplica para instalar una antena en Muskiz?">Escalado Muskiz</button>
          <button type="button" class="chip" data-mode="comparar" data-ma="bilbao" data-mb="basauri" data-q="Instalación de terrazas de hostelería en vía pública">Comparar terrazas</button>
          <button type="button" class="chip" data-mode="preguntar" data-m="bilbao" data-a="" data-q="¿Cuántas normas y fragmentos hay registrados para Bilbao?">Estadísticas Bilbao</button>
        </div>
        <button type="button" class="primary" id="send-btn">Enviar</button>
      </div>
    </section>

    <section id="chat"></section>
  </main>

  <script>
    const API_BASE = __API_BASE__;
    const sessionId = (crypto.randomUUID ? crypto.randomUUID() : '00000000-0000-4000-8000-000000000001');
    document.getElementById('session-label').textContent = sessionId.slice(0, 8);

    let mode = 'preguntar';
    const tabPreguntar = document.getElementById('tab-preguntar');
    const tabComparar = document.getElementById('tab-comparar');
    const fPreguntar = document.getElementById('filters-preguntar');
    const fComparar = document.getElementById('filters-comparar');
    const promptEl = document.getElementById('prompt');
    const sendBtn = document.getElementById('send-btn');
    const chatEl = document.getElementById('chat');

    function setMode(next) {
      mode = next;
      tabPreguntar.classList.toggle('active', mode === 'preguntar');
      tabComparar.classList.toggle('active', mode === 'comparar');
      fPreguntar.classList.toggle('hidden', mode !== 'preguntar');
      fComparar.classList.toggle('hidden', mode !== 'comparar');
    }
    tabPreguntar.onclick = () => setMode('preguntar');
    tabComparar.onclick = () => setMode('comparar');

    document.querySelectorAll('.chip').forEach((btn) => {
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
      };
    });

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function formatAnswer(text) {
      return esc(text).replace(/\[(F\d+)\]/g, '<span class="cite-badge">[$1]</span>');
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
          txt.textContent = 'Servicios OK';
        } else {
          dot.className = 'dot warn';
          txt.textContent = 'Degradado: ' + (down.join(', ') || 'revisar');
        }
      } catch {
        dot.className = 'dot err';
        txt.textContent = 'API desconectada';
      }
    }
    checkHealth();

    function appendUserMsg(label, text) {
      const div = document.createElement('div');
      div.className = 'msg user';
      div.innerHTML = `<div class="msg-meta">${esc(label)}</div><div class="answer-text">${esc(text)}</div>`;
      chatEl.prepend(div);
    }

    function appendBotMsg(data, isError = false) {
      const div = document.createElement('div');
      div.className = 'msg';
      if (isError) {
        div.innerHTML = `<div class="msg-meta" style="color:var(--err);">Error</div><div class="answer-text">${esc(data)}</div>`;
        chatEl.prepend(div);
        return;
      }
      const traza = data.traza || {};
      const fuentes = data.fuentes || [];
      const meta = [
        `Estado: ${esc(traza.motivo_fin || 'ok')}`,
        `Pasos: ${esc(traza.pasos ?? '-')}`,
        `Tiempo: ${esc(traza.tiempo_ms ?? '-')} ms`,
        `Historial ES: ${data.historial_guardado ? 'guardado' : 'no'}`,
        `ID: ${esc((data.consulta_id || '').slice(0, 8))}`
      ].join(' · ');

      let fuentesHtml = '';
      if (fuentes.length) {
        const items = fuentes.map((f) => {
          const urlOk = f.fuente_url && /^https?:\/\//i.test(f.fuente_url);
          const urlHtml = urlOk ? ` · <a href="${esc(f.fuente_url)}" target="_blank" rel="noopener">Fuente oficial</a>` : '';
          const scoreTxt = f.score !== null && f.score !== undefined ? `score RRF: ${Number(f.score).toFixed(4)}` : 'consulta directa';
          return `
            <div class="source-item">
              <div class="source-head"><span class="cite-badge">[${esc(f.id)}]</span> ${esc(f.titulo_norma)} ${f.articulo ? '— ' + esc(f.articulo) : ''}</div>
              <div class="source-tags">
                Origen: ${esc(f.origen)} · Municipio: ${esc(f.municipio || '-')} · Rango: ${esc(f.rango || '-')} · Vigencia: ${esc(f.vigencia || '-')} · ${esc(scoreTxt)}
                ${f.boletin ? ' · Boletín: ' + esc(f.boletin) : ''}${urlHtml}
              </div>
              <div class="fragment">${esc(f.fragmento)}${f.fragmento_recortado ? '… [recortado]' : ''}</div>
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
              <strong>Paso ${esc(t.paso)}:</strong> <code>${esc(t.herramienta)}</code> (${esc(t.estado)}, ${esc(t.tiempo_ms)} ms)
              ${t.escalado ? ' · <span style="color:var(--warn);">escalado jerárquico</span>' : ''}
              ${intentos ? ` · Intentos: <code>${esc(intentos)}</code>` : ''}
              <div>Args: <code>${esc(JSON.stringify(t.argumentos))}</code></div>
              ${t.fuentes && t.fuentes.length ? `<div>Citas recuperadas: ${esc(t.fuentes.join(', '))}</div>` : ''}
            </div>`;
        }).join('');
        trazaHtml = `<details><summary>Traza del agente (${tools.length} llamadas a herramientas)</summary>${steps}</details>`;
      }

      div.innerHTML = `
        <div class="msg-meta">${meta}</div>
        <div class="answer-text">${formatAnswer(data.respuesta)}</div>
        ${fuentesHtml}
        ${trazaHtml}`;
      chatEl.prepend(div);
    }

    async function send() {
      const text = promptEl.value.trim();
      if (!text) return;
      sendBtn.disabled = true;
      let endpoint = '/preguntar';
      let payload = { pregunta: text, sesion_id: sessionId };
      let label = 'Consulta';
      if (mode === 'preguntar') {
        const m = document.getElementById('municipio').value;
        const a = document.getElementById('ambito').value;
        if (m) payload.municipio = m;
        if (a) payload.ambito = a;
        label = `Consulta (${m || 'auto'} / ${a || 'auto'})`;
      } else {
        endpoint = '/comparar';
        const ma = document.getElementById('municipio_a').value;
        const mb = document.getElementById('municipio_b').value;
        payload = { tema: text, municipio_a: ma, municipio_b: mb, sesion_id: sessionId };
        label = `Comparativa (${ma} vs ${mb})`;
      }
      appendUserMsg(label, text);
      try {
        const res = await fetch(`${API_BASE}${endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const body = await res.json();
        if (!res.ok) {
          appendBotMsg(`HTTP ${res.status}: ${JSON.stringify(body.detail || body)}`, true);
        } else {
          appendBotMsg(body);
        }
      } catch (err) {
        appendBotMsg(`Error de conexión con la API: ${err.message}`, true);
      } finally {
        sendBtn.disabled = false;
      }
    }

    sendBtn.onclick = send;
    promptEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) send();
    });
  </script>
</body>
</html>
"""


def render_chat_html(api_base: str = '') -> str:
    """Devuelve el HTML de la interfaz de chat apuntando a `api_base`."""
    import json
    return _HTML_TEMPLATE.replace('__API_BASE__', json.dumps(api_base))


def create_standalone_app(api_base: str = 'http://127.0.0.1:8088') -> FastAPI:
    """App independiente por si se ejecuta la UI en otro puerto."""
    ui = FastAPI(title='RegulAI UI', docs_url=None, redoc_url=None)

    @ui.get('/', response_class=HTMLResponse)
    def index():
        return HTMLResponse(render_chat_html(api_base=api_base))

    return ui


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(create_standalone_app(), host='127.0.0.1', port=8089)
