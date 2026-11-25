const REQUEST_TIMEOUT_MS = 300_000;

async function fetchJson(url, options = {}) {
  const signal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  const response = await fetch(url, { ...options, signal });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `HTTP ${response.status} from ${url}`);
  }
  return data;
}

function el(tag, className, textContent) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (textContent !== undefined) node.textContent = textContent;
  return node;
}

const tablist = document.getElementById('main-tablist');
const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

function activateTab(selectedTab) {
  for (const tab of tabs) {
    const active = tab === selectedTab;
    tab.ariaSelected = String(active);
    tab.tabIndex = active ? 0 : -1;
  }
  for (const panel of panels) {
    const isTarget = panel.getAttribute('aria-labelledby') === selectedTab.id;
    panel.hidden = !isTarget;
  }
}

tablist.addEventListener('click', (e) => {
  const btn = e.target.closest('[role="tab"]');
  if (btn) activateTab(btn);
});

async function refreshHealth() {
  const badge = document.getElementById('crypto-badge');
  const llmBadge = document.getElementById('llm-badge');
  try {
    const h = await fetchJson('/api/health');
    badge.className = h.cryptographically_verified ? 'badge badge-ok' : 'badge badge-err';
    badge.textContent = h.cryptographically_verified
      ? `Verified OKF-Gov ${h.version} (${h.concepts_count} concepts, ${h.deltas_count} deltas)`
      : `Integrity Error (${h.verification_errors.length})`;
    if (llmBadge && h.llm_config) {
      const ap = h.llm_config.agents_platform || {};
      llmBadge.className = 'badge badge-ok';
      llmBadge.textContent = `Cloud AI: ${h.llm_config.model} + ${h.llm_config.embedding_model} @ ${ap.project_id || 'Vertex AI'}`;
    }
  } catch {
    badge.className = 'badge badge-err';
    badge.textContent = 'API Disconnected';
  }
}

async function runAllBaselines() {
  const query = document.getElementById('search-query').value.trim();
  const tau = document.getElementById('search-tau').value;
  const prefer_live = document.getElementById('search-prefer-live')?.checked ?? true;
  const model_name = document.getElementById('search-llm-model')?.value || null;
  const embedding_model = document.getElementById('search-embedding-model')?.value || null;
  const container = document.getElementById('search-results');

  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];
  container.replaceChildren(
    el('p', 'muted', `Running 3 baselines (${prefer_live ? `${model_name} + ${embedding_model}` : 'Offline Fallback'})...`),
  );

  try {
    const results = await Promise.all(
      modes.map((mode) =>
        fetchJson('/api/search', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query, mode, tau, prefer_live, model_name, embedding_model }),
        }),
      ),
    );

    const labels = {
      vanilla_rag: 'Baseline 1 — Vanilla Vector RAG',
      standard_okf_v02: 'Baseline 2 — Standard OKF v0.2 (Ungoverned)',
      okf_gov: 'System — OKF-Gov (3-Stage + Disentanglement)',
    };

    const cards = results.map((res) => {
      const isOkfGov = res.mode === 'okf_gov';
      const card = el('article', isOkfGov ? 'mode-card mode-highlight' : 'mode-card');
      const header = el('div', 'mode-header');
      header.append(
        el('strong', '', labels[res.mode] || res.mode),
        el('span', res.abstained ? 'badge badge-warn' : 'badge badge-ok', res.abstained ? 'NEGATIVE REJECTION' : 'GROUNDED'),
      );

      const metrics = el('div', 'mode-metrics');
      metrics.append(
        el('span', 'badge badge-neutral', `Tokens: ${res.prompt_tokens}`),
        el('span', 'badge badge-neutral', `Total: ${res.latency_ms} ms`),
      );
      if (isOkfGov) {
        metrics.append(
          el('span', 'badge badge-ok', `Local T_PiT: ${res.point_in_time_latency_ms} ms`),
          el('span', 'badge badge-neutral', `Reranker: ${res.reranker_name}`),
        );
      }

      const pre = el('pre', 'code-box', res.answer);
      card.replaceChildren(header, metrics, pre);

      if (isOkfGov) {
        card.append(
          el(
            'p',
            'muted',
            `Compartment A: ${res.compartment_a_canonical.length} verified | Compartment B: ${res.compartment_b_auxiliary.length} attributed | Conflicts disentangled: ${res.refuted_conflicts.length} | Injections quarantined: ${res.quarantined_injections.length}`,
          ),
        );
      }
      return card;
    });
    container.replaceChildren(...cards);
  } catch (err) {
    container.replaceChildren(el('p', 'badge badge-err', err.message));
  }
}

document.getElementById('search-form').addEventListener('submit', (e) => {
  e.preventDefault();
  runAllBaselines();
});

for (const chip of document.querySelectorAll('[data-query]')) {
  chip.addEventListener('click', () => {
    document.getElementById('search-query').value = chip.dataset.query;
    document.getElementById('search-tau').value = chip.dataset.tau;
    runAllBaselines();
  });
}

async function refreshLedger() {
  const data = await fetchJson('/api/ledger');
  document.getElementById('manifest-view').textContent = JSON.stringify(data.manifest, null, 2);
  const logLines = (data.human_log_md || '').split('\n');
  document.getElementById('human-log-view').textContent = logLines.slice(0, 20).join('\n');

  const select = document.getElementById('pit-concept');
  if (select && select.options.length === 0) {
    for (const c of data.concepts) {
      const opt = document.createElement('option');
      opt.value = c;
      opt.textContent = c;
      if (c === 'policies/credit_tier_platinum.md') opt.selected = true;
      select.append(opt);
    }
  }

  const tbody = document.getElementById('ledger-tbody');
  const rows = data.deltas.slice(-40).toReversed().map((d) => {
    const tr = document.createElement('tr');
    tr.replaceChildren(
      el('th', '', d.delta_id),
      el('td', '', d.delta_type),
      el('td', '', d.concept_path),
      el('td', '', d.effective_from),
      el('td', '', d.recorded_at),
      el('td', '', d.governance_tier),
      el('td', '', d.signing_key_id),
      el('td', '', d.rationale),
    );
    return tr;
  });
  tbody.replaceChildren(...rows);

  const pendingBox = document.getElementById('pending-proposals');
  if (pendingBox) {
    if (!data.pending_proposals.length) {
      pendingBox.replaceChildren(el('p', 'muted', 'No pending Tier B Steward approvals.'));
    } else {
      const items = data.pending_proposals.map((p) => {
        const div = el('div', 'subcard');
        div.append(
          el('strong', '', `${p.proposal_id} — ${p.concept_path} (${p.classification})`),
          el('p', 'muted', `${p.rationale} | Reasons: ${(p.reasons || []).join('; ')}`),
        );
        const btnApprove = el('button', 'btn btn-primary', 'Approve & Sign (k2026-risk-board)');
        btnApprove.type = 'button';
        btnApprove.addEventListener('click', async () => {
          await fetchJson('/api/steward/approve', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: p.proposal_id, signing_key_id: 'k2026-risk-board' }),
          });
          await Promise.all([refreshHealth(), refreshLedger()]);
        });
        div.append(btnApprove);
        return div;
      });
      pendingBox.replaceChildren(...items);
    }
  }
}

document.getElementById('pit-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const concept = document.getElementById('pit-concept').value;
  const tau = document.getElementById('pit-tau').value.trim();
  const out = document.getElementById('pit-output');
  const data = await fetchJson(
    `/api/point-in-time?concept_path=${encodeURIComponent(concept)}&tau=${encodeURIComponent(tau)}`,
  );
  out.replaceChildren(
    el('pre', 'code-box', JSON.stringify(data, null, 2)),
  );
});

document.getElementById('ingest-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const out = document.getElementById('ingest-result');
  out.textContent = 'Running ADK Ingestion Workflow (Parser -> GraphLinker -> DeltaDispatcher)...';
  try {
    const res = await fetchJson('/api/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        concept_path: document.getElementById('ingest-path').value.trim(),
        rationale: document.getElementById('ingest-rationale').value.trim(),
        raw_collateral: document.getElementById('ingest-body').value,
        prefer_live: document.getElementById('search-prefer-live')?.checked ?? true,
      }),
    });
    out.replaceChildren(el('pre', 'code-box', JSON.stringify(res, null, 2)));
    await Promise.all([refreshHealth(), refreshLedger()]);
  } catch (err) {
    out.replaceChildren(el('p', 'badge badge-err', err.message));
  }
});

function renderBenchmarks(rep) {
  const box = document.getElementById('benchmark-output');
  const summary = el(
    'p',
    '',
    `Version: ${rep.version} | Concepts: ${rep.concepts_count} | Queries: ${rep.queries_count} | H1: ${rep.h1_validated ? 'VALIDATED' : 'FAILED'} | H2: ${rep.h2_validated ? 'VALIDATED' : 'FAILED'}`,
  );
  const pre = el('pre', 'code-box', JSON.stringify(rep, null, 2));
  box.replaceChildren(summary, pre);
}

async function loadBenchmarks() {
  try {
    const rep = await fetchJson('/api/benchmarks');
    renderBenchmarks(rep);
  } catch (err) {
    document.getElementById('benchmark-output').textContent = err.message;
  }
}

document.getElementById('run-bench-live-btn').addEventListener('click', async () => {
  document.getElementById('benchmark-output').textContent = 'Running live Suites 1-4 on Agents Platform...';
  const rep = await fetchJson('/api/benchmarks/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prefer_live: true }),
  });
  renderBenchmarks(rep);
});

document.getElementById('run-bench-offline-btn').addEventListener('click', async () => {
  document.getElementById('benchmark-output').textContent = 'Running offline smoke Suites 1-4...';
  const rep = await fetchJson('/api/benchmarks/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prefer_live: false }),
  });
  renderBenchmarks(rep);
});

document.getElementById('reset-btn').addEventListener('click', async () => {
  await fetchJson('/api/reset', { method: 'POST' });
  await Promise.all([refreshHealth(), refreshLedger()]);
});

Promise.all([refreshHealth(), refreshLedger(), loadBenchmarks()]);
