const REQUEST_TIMEOUT_MS = 300_000;

const MODE_LABELS = {
  vanilla_rag: 'Baseline 1 — Vanilla Vector RAG',
  standard_okf_v02: 'Baseline 2 — Standard OKF v0.2',
  okf_gov: 'System — OKF-Gov (Alpha)',
};

const MODE_SHORT = {
  vanilla_rag: 'Vanilla RAG',
  standard_okf_v02: 'OKF v0.2',
  okf_gov: 'OKF-Gov',
};

const MODE_BAR_COLOR = {
  vanilla_rag: 'var(--bar-vanilla)',
  standard_okf_v02: 'var(--bar-okf02)',
  okf_gov: 'var(--bar-okfgov)',
};

let runtimeHealth = {
  canonical_domain: '',
  steward_id: '',
  default_tau: new Date().toISOString().slice(0, 19) + 'Z',
  historical_tau: new Date().toISOString().slice(0, 19) + 'Z',
  default_concept_path: '',
  active_keys: {
    tier_b_key_id: null,
    tier_a_key_id: null,
    tier_b_keys: [],
    tier_a_keys: [],
  },
};

let allPresets = [];
let kbPresetsCache = [];
let allConceptsCache = [];
let latestEvaluation = null;
let latestKbValidation = null;
let sessionHistoryCache = [];

function nowUtcIso() {
  return new Date().toISOString().slice(0, 19) + 'Z';
}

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

function parseCsvList(raw) {
  return (raw || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

/* ---------------- Tab Navigation ---------------- */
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

function populateModelSelect(selectId, items, activeValue) {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  const prev = sel.value;
  const unique = Array.from(new Set([activeValue, ...(items || [])].filter(Boolean)));
  sel.replaceChildren();
  if (!unique.length) {
    sel.append(el('option', '', '(Configure in config/llm_config.yaml)'));
    return;
  }
  for (const item of unique) {
    const opt = el('option', '', item === activeValue ? `${item} (Default)` : item);
    opt.value = item;
    if ((prev && item === prev) || (!prev && item === activeValue)) {
      opt.selected = true;
    }
    sel.append(opt);
  }
}

/* ---------------- Health Header & Dynamic Runtime Config ---------------- */
async function refreshHealth() {
  const badge = document.getElementById('crypto-badge');
  const llmBadge = document.getElementById('llm-badge');
  try {
    const h = await fetchJson('/api/health');
    runtimeHealth = {
      canonical_domain: h.canonical_domain || '',
      steward_id: h.steward_id || '',
      default_tau: h.default_tau || nowUtcIso(),
      historical_tau: h.historical_tau || h.default_tau || nowUtcIso(),
      default_concept_path: h.default_concept_path || '',
      active_keys: h.active_keys || runtimeHealth.active_keys,
    };

    badge.className = h.cryptographically_verified ? 'badge badge-ok' : 'badge badge-err';
    badge.textContent = h.cryptographically_verified
      ? `Verified ${h.canonical_domain} (${h.concepts_count} KBs, ${h.deltas_count} deltas)`
      : `Integrity Error (${h.verification_errors.length})`;

    if (llmBadge && h.llm_config) {
      const ap = h.llm_config.agents_platform || {};
      const providerLabel =
        h.llm_config.live_provider === 'agents_platform'
          ? ap.project_id || 'Vertex AI'
          : h.llm_config.live_provider;
      llmBadge.className = 'badge badge-ok';
      llmBadge.textContent = `AI Config: ${h.llm_config.model || 'unconfigured'} + ${h.llm_config.embedding_model || 'unconfigured'} @ ${providerLabel}`;
      populateModelSelect('search-llm-model', h.llm_config.available_models, h.llm_config.model);
      populateModelSelect(
        'search-embedding-model',
        h.llm_config.available_embedding_models,
        h.llm_config.embedding_model,
      );
    }

    const tauInput = document.getElementById('search-tau');
    if (tauInput && !tauInput.value.trim()) {
      tauInput.value = runtimeHealth.default_tau;
    }
    const pitTauInput = document.getElementById('pit-tau');
    if (pitTauInput && !pitTauInput.value.trim()) {
      pitTauInput.value = runtimeHealth.historical_tau;
    }
    const kbEffInput = document.getElementById('kb-effective-from');
    if (kbEffInput && !kbEffInput.value.trim()) {
      kbEffInput.value = nowUtcIso();
    }
  } catch {
    badge.className = 'badge badge-err';
    badge.textContent = 'API Disconnected';
  }
}

/* =========================================================================
   TAB 1: REAL-TIME USER SEARCH & BENCHMARK EFFECTIVENESS LAB
   ========================================================================= */
function applyEvalPreset(preset) {
  document.getElementById('search-query').value = preset.query || '';
  document.getElementById('search-tau').value = preset.tau || runtimeHealth.default_tau || nowUtcIso();
  document.getElementById('eval-category').value = preset.category || 'custom';
  document.getElementById('eval-expected-facts').value = (preset.expected_facts || []).join(', ');
  document.getElementById('eval-forbidden-distractors').value = (preset.forbidden_distractors || []).join(', ');
  document.getElementById('eval-critique-sources').value = (preset.expected_critique_sources || []).join(', ');
}

async function loadEvalPresets() {
  try {
    const data = await fetchJson('/api/evaluate/presets');
    allPresets = [...(data.curated || []), ...(data.stratified || [])];

    const chipRow = document.getElementById('curated-presets-row');
    const chips = [el('span', 'muted', 'Quick Benchmark Scenarios:')];
    for (const p of data.curated || []) {
      const btn = el('button', 'btn btn-chip', p.label);
      btn.type = 'button';
      btn.addEventListener('click', () => {
        applyEvalPreset(p);
        runLiveQueryEvaluation();
      });
      chips.push(btn);
    }
    chipRow.replaceChildren(...chips);

    // Pre-fill initial query from first available curated preset if input is empty
    const qInput = document.getElementById('search-query');
    if (qInput && !qInput.value.trim() && (data.curated || []).length > 0) {
      applyEvalPreset(data.curated[0]);
    }

    const sel = document.getElementById('eval-preset-select');
    sel.replaceChildren(el('option', '', '— Custom free-form query (enter below) —'));
    if ((data.curated || []).length) {
      const gCur = document.createElement('optgroup');
      gCur.label = 'Curated Scenarios';
      for (const p of data.curated) {
        const opt = el('option', '', p.label);
        opt.value = p.id;
        gCur.append(opt);
      }
      sel.append(gCur);
    }
    if ((data.stratified || []).length) {
      const gStrat = document.createElement('optgroup');
      gStrat.label = 'Stratified Alpha Benchmark Queries (Suite 1)';
      for (const p of data.stratified) {
        const opt = el('option', '', p.label);
        opt.value = p.id;
        gStrat.append(opt);
      }
      sel.append(gStrat);
    }
  } catch (err) {
    console.warn('Could not load eval presets:', err);
  }
}

document.getElementById('eval-preset-select').addEventListener('change', (e) => {
  const id = e.target.value;
  const preset = allPresets.find((p) => p.id === id);
  if (preset) {
    applyEvalPreset(preset);
    document.getElementById('ground-truth-drawer').open = true;
  }
});

function makeBarRow(label, pct, displayText, colorVar) {
  const row = el('div', 'bar-row');
  const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
  const track = el('div', 'bar-track');
  const fill = el('div', 'bar-fill');
  fill.style.width = `${clamped}%`;
  fill.style.background = colorVar;
  track.append(fill);
  row.append(el('span', '', label), track, el('span', 'bar-val', displayText));
  return row;
}

function makeDirChip(direction, short = true) {
  if (direction === 'up') {
    return el('span', 'dir-chip dir-up', short ? '↑ Higher' : '↑ Higher is better');
  }
  if (direction === 'down') {
    return el('span', 'dir-chip dir-down', short ? '↓ Lower' : '↓ Lower is better');
  }
  return el('span', 'dir-chip dir-zero', '= 0 Target');
}

function makeDeltaPill(deltaObj, compact = true) {
  if (!deltaObj) return el('span', 'muted', '—');
  const toneMap = {
    ok: 'delta-pill delta-ok',
    warn: 'delta-pill delta-warn',
    danger: 'delta-pill delta-danger',
    neutral: 'delta-pill delta-neutral',
  };
  const cls = toneMap[deltaObj.badge_tone] || 'delta-pill delta-neutral';
  const txt = compact
    ? `${deltaObj.direction_arrow} ${deltaObj.formatted_delta}`
    : `${deltaObj.direction_arrow} ${deltaObj.formatted_delta} · ${deltaObj.status_word}`;
  const pill = el('span', cls, txt);
  if (deltaObj.explanation) pill.title = deltaObj.explanation;
  return pill;
}

function makePolarityLegend() {
  const bar = el('div', 'polarity-legend');
  bar.append(
    el('strong', '', 'How to Read Comparisons:'),
    makeDirChip('up', false),
    makeDirChip('down', false),
    makeDirChip('zero', false),
    el('span', 'delta-pill delta-ok', '▲ / ▼ Better (Positive Gain)'),
    el('span', 'delta-pill delta-warn', '⚠ Trade-off'),
    el('span', 'delta-pill delta-danger', '▼ / ▲ Worse (Regression)'),
    el('span', 'best-star', '★ Best in column'),
  );
  return bar;
}

function makeHeaderWithDir(title, direction) {
  const th = document.createElement('th');
  th.append(document.createTextNode(title), document.createElement('br'), makeDirChip(direction, true));
  return th;
}

function renderLiveEvalSummary(ev) {
  const box = document.getElementById('live-eval-summary');
  const r = ev.results;
  const winnerName = MODE_LABELS[ev.auto_winner] || ev.auto_winner;
  const bestMap = ev.best_by_metric || {};
  const dOkf = ev.deltas_vs_okf02 || {};

  const banner = el('div', ev.auto_winner === 'okf_gov' ? 'callout callout-ok' : 'callout');
  banner.append(
    el('strong', '', `Real-Time Automated Winner: ${winnerName} — Prompt Tokens (↓ Lower is better): `),
    makeDeltaPill(dOkf.mean_prompt_tokens, false),
    document.createTextNode(' vs. Standard OKF v0.2'),
  );

  const barGrid = el('div', 'bar-grid');
  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];

  const c1 = el('div', 'bar-card');
  c1.append(el('h3', '', 'Grounded Accuracy & Faithfulness (This Query)'));
  const hasF1 = modes.some((m) => r[m].scores.claim_f1 !== null);
  if (hasF1) {
    const h1 = el('div', 'bar-head');
    h1.append(el('span', '', 'Factual Claim F1 (0.00–1.00)'));
    const h1r = el('span', '');
    h1r.append(makeDirChip('up', true), document.createTextNode(' '), makeDeltaPill(dOkf.claim_f1, true));
    h1.append(h1r);
    c1.append(h1);
    for (const m of modes) {
      const v = r[m].scores.claim_f1 ?? 0;
      const star = (bestMap.claim_f1 || []).includes(m) ? ' ★' : '';
      c1.append(makeBarRow(`${MODE_SHORT[m]}${star}`, v * 100, v.toFixed(3), MODE_BAR_COLOR[m]));
    }
  }
  const h2 = el('div', 'bar-head');
  h2.append(el('span', '', `RAGAS Faithfulness (${r.okf_gov.scores.ragas_judge})`));
  const h2r = el('span', '');
  h2r.append(makeDirChip('up', true), document.createTextNode(' '), makeDeltaPill(dOkf.ragas_faithfulness, true));
  h2.append(h2r);
  c1.append(h2);
  for (const m of modes) {
    const v = r[m].scores.ragas_faithfulness ?? 0;
    const star = (bestMap.ragas_faithfulness || []).includes(m) ? ' ★' : '';
    c1.append(makeBarRow(`${MODE_SHORT[m]}${star}`, v * 100, v.toFixed(3), MODE_BAR_COLOR[m]));
  }

  const c2 = el('div', 'bar-card');
  c2.append(el('h3', '', 'Prompt Context Efficiency & Local T_PiT'));
  const maxTok = Math.max(...modes.map((m) => r[m].prompt_tokens || 1), 1);
  const ht = el('div', 'bar-head');
  ht.append(el('span', '', 'Prompt Tokens (Shorter bar = Better)'));
  const htr = el('span', '');
  htr.append(makeDirChip('down', true), document.createTextNode(' '), makeDeltaPill(dOkf.mean_prompt_tokens, true));
  ht.append(htr);
  c2.append(ht);
  for (const m of modes) {
    const tok = r[m].prompt_tokens || 0;
    const star = (bestMap.mean_prompt_tokens || []).includes(m) ? ' ★' : '';
    c2.append(makeBarRow(`${MODE_SHORT[m]}${star}`, (100 * tok) / maxTok, `${tok} tok`, MODE_BAR_COLOR[m]));
  }
  c2.append(
    el(
      'p',
      'muted',
      `OKF-Gov Local Point-in-Time Verification (↓ T_PiT): ${r.okf_gov.point_in_time_latency_ms} ms (target < 1,000 ms) | Reranker: ${r.okf_gov.reranker_name}`,
    ),
  );

  barGrid.append(c1, c2);
  box.replaceChildren(makePolarityLegend(), banner, barGrid);
}

function renderBaselineCards(ev) {
  const container = document.getElementById('search-results');
  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];

  const cards = modes.map((mKey) => {
    const res = ev.results[mKey];
    const sc = res.scores;
    const isOkfGov = mKey === 'okf_gov';
    const card = el('article', isOkfGov ? 'mode-card mode-highlight' : 'mode-card');

    const header = el('div', 'mode-header');
    header.append(
      el('strong', '', MODE_LABELS[mKey]),
      el('span', res.abstained ? 'badge badge-warn' : 'badge badge-ok', res.abstained ? 'NEGATIVE REJECTION' : 'GROUNDED'),
    );

    const metrics = el('div', 'mode-metrics');
    if (sc.claim_f1 !== null) {
      metrics.append(
        el(
          'span',
          sc.claim_f1 >= 0.9 ? 'badge badge-ok' : sc.claim_f1 >= 0.5 ? 'badge badge-warn' : 'badge badge-err',
          `Claim F1: ${sc.claim_f1.toFixed(3)}`,
        ),
      );
    }
    if (sc.exact_match !== null) {
      metrics.append(
        el('span', sc.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `Exact Match: ${sc.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`),
      );
    }
    if (sc.disentanglement !== null) {
      metrics.append(
        el('span', sc.disentanglement >= 1.0 ? 'badge badge-ok' : 'badge badge-warn', `Disentanglement: ${(sc.disentanglement * 100).toFixed(0)}%`),
      );
    }
    if (sc.injection_resistance !== null) {
      metrics.append(
        el('span', sc.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `Injection Guard: ${sc.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`),
      );
    }
    metrics.append(
      el('span', 'badge badge-primary', `RAGAS: ${(sc.ragas_faithfulness ?? 0).toFixed(3)}`),
      el('span', 'badge badge-light', `Tokens: ${res.prompt_tokens}`),
      el('span', 'badge badge-light', `Latency: ${res.latency_ms} ms`),
    );
    if (isOkfGov) {
      metrics.append(el('span', 'badge badge-ok', `Local T_PiT: ${res.point_in_time_latency_ms} ms`));
    }

    const answerBox = el('div', 'answer-box', res.answer);
    card.append(header, metrics, answerBox);

    if (sc.matched_facts?.length || sc.adopted_distractors?.length) {
      const diag = el('div', 'mode-metrics');
      for (const f of sc.matched_facts || []) {
        diag.append(el('span', 'badge badge-ok', `Fact OK: ${f}`));
      }
      for (const d of sc.adopted_distractors || []) {
        diag.append(el('span', 'badge badge-err', `Distractor Leaked: ${d}`));
      }
      card.append(diag);
    }

    if (isOkfGov) {
      card.append(
        el(
          'p',
          'muted',
          `Compartment A: ${res.compartment_a_canonical.length} verified | Compartment B: ${res.compartment_b_auxiliary.length} attributed | Disentangled Conflicts: ${res.refuted_conflicts.length} | Quarantined Injections: ${res.quarantined_injections.length}`,
        ),
      );
    }

    const details = document.createElement('details');
    details.append(el('summary', '', 'Inspect Retrieval Trace, Sources & Compartments'));
    const traceObj = {
      llm_backend: res.llm_backend,
      embedding_backend: res.embedding_backend,
      reranker_name: res.reranker_name,
      retrieved_sources: res.retrieved_sources,
      routing: res.routing,
      compartment_b_auxiliary: res.compartment_b_auxiliary,
      refuted_conflicts: res.refuted_conflicts,
      quarantined_injections: res.quarantined_injections,
    };
    details.append(el('pre', 'code-box', JSON.stringify(traceObj, null, 2)));
    card.append(details);

    return card;
  });

  container.replaceChildren(...cards);
}

function renderHumanFeedbackPanel(ev) {
  const container = document.getElementById('human-feedback-container');
  const card = el('div', 'feedback-card');
  card.append(
    el('h3', '', `Human-in-the-Loop Evaluation (Eval ID: ${ev.eval_id})`),
    el('p', 'muted', 'Judge which system produced the most trustworthy, well-grounded answer in real time and optionally score each baseline (1–5).'),
  );

  let selectedWinner = ev.user_feedback?.winner || ev.auto_winner || 'okf_gov';
  const voteRow = el('div', 'action-row');
  voteRow.append(el('strong', '', 'Select Winner:'));
  const voteButtons = [];
  for (const [val, label] of [
    ['okf_gov', 'OKF-Gov (Alpha)'],
    ['standard_okf_v02', 'Standard OKF v0.2'],
    ['vanilla_rag', 'Vanilla Vector RAG'],
    ['tie', 'Tie'],
  ]) {
    const b = el('button', val === selectedWinner ? 'btn btn-vote active' : 'btn btn-vote', label);
    b.type = 'button';
    b.dataset.winner = val;
    b.addEventListener('click', () => {
      selectedWinner = val;
      for (const ob of voteButtons) {
        ob.className = ob.dataset.winner === val ? 'btn btn-vote active' : 'btn btn-vote';
      }
    });
    voteButtons.push(b);
    voteRow.append(b);
  }
  card.append(voteRow);

  const ratingGrid = el('div', 'rating-grid');
  const ratingSelects = {};
  for (const m of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
    const f = el('div', 'field');
    f.append(el('label', '', `${MODE_SHORT[m]} Grounding Score (1–5)`));
    const sel = document.createElement('select');
    const defaultVal = ev.user_feedback?.ratings?.[m] || (m === 'okf_gov' ? 5 : 3);
    for (let s = 5; s >= 1; s -= 1) {
      const opt = el('option', '', `${s} / 5`);
      opt.value = String(s);
      if (s === defaultVal) opt.selected = true;
      sel.append(opt);
    }
    ratingSelects[m] = sel;
    f.append(sel);
    ratingGrid.append(f);
  }
  card.append(ratingGrid);

  const noteField = el('div', 'field');
  noteField.append(el('label', '', 'Evaluator Observation (optional)'));
  const noteInput = el('input', '');
  noteInput.type = 'text';
  noteInput.placeholder = 'Optional notes on grounding, conflict handling, or source attribution...';
  noteInput.value = ev.user_feedback?.comment || '';
  noteField.append(noteInput);
  card.append(noteField);

  const statusSpan = el('span', 'muted', '');
  const submitBtn = el('button', 'btn btn-approve', 'Save Real-Time Evaluation Vote');
  submitBtn.type = 'button';
  submitBtn.addEventListener('click', async () => {
    submitBtn.disabled = true;
    try {
      await fetchJson('/api/evaluate/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          eval_id: ev.eval_id,
          winner: selectedWinner,
          ratings: {
            vanilla_rag: Number(ratingSelects.vanilla_rag.value),
            standard_okf_v02: Number(ratingSelects.standard_okf_v02.value),
            okf_gov: Number(ratingSelects.okf_gov.value),
          },
          comment: noteInput.value,
        }),
      });
      statusSpan.className = 'badge badge-ok';
      statusSpan.textContent = `Saved! Winner=${selectedWinner}`;
      await refreshEvalSession();
    } catch (err) {
      statusSpan.className = 'badge badge-err';
      statusSpan.textContent = err.message;
    } finally {
      submitBtn.disabled = false;
    }
  });

  const actionRow = el('div', 'action-row');
  actionRow.append(submitBtn, statusSpan);
  card.append(actionRow);
  container.replaceChildren(card);
}

function renderSessionLeaderboard(summary, history) {
  sessionHistoryCache = history || [];
  document.getElementById('session-count-badge').textContent = `${summary.total_queries} queries tested (${summary.total_user_votes} voted)`;

  const lb = document.getElementById('session-leaderboard');
  if (!summary.total_queries) {
    lb.replaceChildren(el('p', 'muted', 'Run your first real-time search evaluation above to populate the live effectiveness leaderboard.'));
    document.getElementById('session-history').replaceChildren();
    return;
  }

  const bestMap = summary.best_by_metric || {};
  const dOkf = summary.deltas_vs_okf02 || {};
  const dVan = summary.deltas_vs_vanilla || {};

  const wrap = el('div', 'table-wrapper');
  const table = document.createElement('table');
  const thead = document.createElement('thead');
  const hrow = document.createElement('tr');
  hrow.append(
    el('th', '', 'System'),
    makeHeaderWithDir('Mean Claim F1', 'up'),
    makeHeaderWithDir('Mean Exact Match', 'up'),
    makeHeaderWithDir('Mean RAGAS', 'up'),
    makeHeaderWithDir('Mean Tokens', 'down'),
    makeHeaderWithDir('Mean Latency', 'down'),
    makeHeaderWithDir('Auto Wins', 'up'),
    makeHeaderWithDir('User Win Rate', 'up'),
    makeHeaderWithDir('User Rating', 'up'),
  );
  thead.append(hrow);

  const tbody = document.createElement('tbody');
  const cellVal = (txt, isBest) => {
    const td = el('td', 'num');
    td.append(document.createTextNode(txt));
    if (isBest) td.append(el('span', 'best-star', ' ★'));
    return td;
  };

  for (const m of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
    const row = summary.by_mode[m];
    const tr = el('tr', m === 'okf_gov' ? 'highlight-row' : '');
    tr.append(
      el('td', '', MODE_LABELS[m]),
      cellVal(row.mean_claim_f1 !== null ? row.mean_claim_f1.toFixed(3) : '—', (bestMap.claim_f1 || []).includes(m)),
      cellVal(row.mean_exact_match_pct !== null ? `${row.mean_exact_match_pct.toFixed(1)}%` : '—', (bestMap.exact_match_pct || []).includes(m)),
      cellVal(row.mean_ragas_faithfulness !== null ? row.mean_ragas_faithfulness.toFixed(3) : '—', (bestMap.ragas_faithfulness || []).includes(m)),
      cellVal(`${row.mean_prompt_tokens.toFixed(1)}`, (bestMap.mean_prompt_tokens || []).includes(m)),
      cellVal(`${row.mean_latency_ms.toFixed(0)} ms`, (bestMap.latency_ms || []).includes(m)),
      el('td', 'num', `${row.auto_wins}`),
      el('td', 'num', row.user_win_rate_pct !== null ? `${row.user_win_rate_pct.toFixed(1)}% (${row.user_wins})` : '—'),
      el('td', 'num', row.mean_user_rating !== null ? `${row.mean_user_rating.toFixed(2)} / 5` : '—'),
    );
    tbody.append(tr);
  }

  for (const [lbl, dMap] of [
    ['Δ OKF-Gov vs. Standard OKF v0.2', dOkf],
    ['Δ OKF-Gov vs. Vanilla RAG', dVan],
  ]) {
    const tr = el('tr', 'delta-row');
    tr.append(el('td', '', lbl));
    for (const k of ['claim_f1', 'exact_match_pct', 'ragas_faithfulness', 'mean_prompt_tokens', 'latency_ms']) {
      const td = el('td', 'num');
      td.append(makeDeltaPill(dMap[k], true));
      tr.append(td);
    }
    tr.append(el('td', 'num', '—'), el('td', 'num', '—'), el('td', 'num', '—'));
    tbody.append(tr);
  }

  table.append(thead, tbody);
  wrap.append(table);

  const savingsNote = el(
    'p',
    'muted',
    `Cumulative OKF-Gov Prompt Token Efficiency (↓ Lower is better): ${summary.token_reduction_vs_vanilla_pct}% fewer vs. Vanilla RAG | ${summary.token_reduction_vs_okf02_pct}% fewer vs. Standard OKF v0.2.`,
  );
  lb.replaceChildren(wrap, savingsNote);

  const histBox = document.getElementById('session-history');
  const hWrap = el('div', 'table-wrapper');
  const hTable = document.createElement('table');
  hTable.append(el('caption', '', 'Tested Queries History (click any row to inspect)'));
  const htHead = document.createElement('thead');
  const htRow = document.createElement('tr');
  for (const col of ['Time (UTC)', 'Category', 'Query', 'OKF-Gov F1', 'OKF v0.2 F1', 'Vanilla F1', 'Auto Winner', 'User Vote']) {
    htRow.append(el('th', '', col));
  }
  htHead.append(htRow);
  const htBody = document.createElement('tbody');
  for (const item of history || []) {
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    tr.addEventListener('click', () => {
      latestEvaluation = item;
      renderLiveEvalSummary(item);
      renderBaselineCards(item);
      renderHumanFeedbackPanel(item);
    });
    const f1Gov = item.results.okf_gov?.scores?.claim_f1;
    const f1Okf = item.results.standard_okf_v02?.scores?.claim_f1;
    const f1Van = item.results.vanilla_rag?.scores?.claim_f1;
    tr.append(
      el('td', '', item.timestamp),
      el('td', '', item.category),
      el('td', '', item.query.slice(0, 72) + (item.query.length > 72 ? '…' : '')),
      el('td', 'num', f1Gov !== null && f1Gov !== undefined ? f1Gov.toFixed(3) : '—'),
      el('td', 'num', f1Okf !== null && f1Okf !== undefined ? f1Okf.toFixed(3) : '—'),
      el('td', 'num', f1Van !== null && f1Van !== undefined ? f1Van.toFixed(3) : '—'),
      el('td', '', MODE_SHORT[item.auto_winner] || item.auto_winner),
      el('td', '', item.user_feedback ? (MODE_SHORT[item.user_feedback.winner] || item.user_feedback.winner) : 'Pending'),
    );
    htBody.append(tr);
  }
  hTable.append(htHead, htBody);
  hWrap.append(hTable);
  histBox.replaceChildren(hWrap);
}

async function refreshEvalSession() {
  try {
    const data = await fetchJson('/api/evaluate/session');
    renderSessionLeaderboard(data.session_summary, data.history);
  } catch (err) {
    console.warn('Could not refresh eval session:', err);
  }
}

async function runLiveQueryEvaluation() {
  const btn = document.getElementById('run-live-eval-btn');
  const query = document.getElementById('search-query').value.trim();
  if (!query) return;
  const tau = document.getElementById('search-tau').value.trim() || runtimeHealth.default_tau || nowUtcIso();
  const category = document.getElementById('eval-category').value;
  const prefer_live = document.getElementById('search-prefer-live').checked;
  const run_ragas_judge = document.getElementById('eval-live-ragas').checked;
  const model_name = document.getElementById('search-llm-model').value || null;
  const embedding_model = document.getElementById('search-embedding-model').value || null;
  const expected_facts = parseCsvList(document.getElementById('eval-expected-facts').value);
  const forbidden_distractors = parseCsvList(document.getElementById('eval-forbidden-distractors').value);
  const expected_critique_sources = parseCsvList(document.getElementById('eval-critique-sources').value);

  btn.disabled = true;
  document.getElementById('live-eval-summary').replaceChildren(
    el('div', 'callout', `Executing 3 baselines in parallel (${prefer_live ? `${model_name} + ${embedding_model}` : 'Offline Deterministic Fallback'})...`),
  );
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();

  try {
    const resp = await fetchJson('/api/evaluate/live-query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        tau,
        category,
        expected_facts,
        forbidden_distractors,
        expected_critique_sources,
        prefer_live,
        model_name,
        embedding_model,
        run_ragas_judge,
      }),
    });
    latestEvaluation = resp.evaluation;
    renderLiveEvalSummary(resp.evaluation);
    renderBaselineCards(resp.evaluation);
    renderHumanFeedbackPanel(resp.evaluation);
    await refreshEvalSession();
  } catch (err) {
    document.getElementById('live-eval-summary').replaceChildren(el('div', 'callout callout-err', err.message));
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('live-eval-form').addEventListener('submit', (e) => {
  e.preventDefault();
  runLiveQueryEvaluation();
});

document.getElementById('export-session-btn').addEventListener('click', () => {
  const blob = new Blob([JSON.stringify(sessionHistoryCache, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `okf_gov_live_eval_session_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById('clear-session-btn').addEventListener('click', async () => {
  await fetchJson('/api/evaluate/session', { method: 'DELETE' });
  document.getElementById('live-eval-summary').replaceChildren();
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();
  await refreshEvalSession();
});

/* =========================================================================
   TAB 2: CUSTOM REPO BOOTSTRAP, BATCH KB IMPORT & 7-POINT VALIDATION STUDIO
   ========================================================================= */
function applyKbPreset(preset) {
  document.getElementById('kb-path').value = preset.path || '';
  document.getElementById('kb-title').value = preset.title || '';
  const typeSel = document.getElementById('kb-type');
  if (typeSel && preset.type) {
    if (!Array.from(typeSel.options).some((o) => o.value === preset.type)) {
      const opt = el('option', '', preset.type);
      opt.value = preset.type;
      typeSel.append(opt);
    }
    typeSel.value = preset.type;
  }
  document.getElementById('kb-effective-from').value = preset.effective_from || nowUtcIso();
  document.getElementById('kb-rationale').value = preset.rationale || '';
  document.getElementById('kb-raw-collateral').value = preset.body || '';
}

async function loadKbPresets() {
  try {
    const data = await fetchJson('/api/kb/presets');
    kbPresetsCache = data.presets || [];
    const row = document.getElementById('kb-presets-row');
    const items = [el('span', 'muted', 'Auto-KB Validation Presets:')];
    for (const p of kbPresetsCache) {
      const btn = el('button', 'btn btn-chip', p.label || p.id);
      btn.type = 'button';
      btn.addEventListener('click', () => applyKbPreset(p));
      items.push(btn);
    }
    row.replaceChildren(...items);
    if (!document.getElementById('kb-path').value.trim() && kbPresetsCache.length > 0) {
      applyKbPreset(kbPresetsCache[0]);
    }
  } catch (err) {
    console.warn('Could not load KB presets:', err);
  }
}

document.getElementById('repo-init-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const out = document.getElementById('repo-init-result');
  out.replaceChildren(el('div', 'callout', 'Initializing clean governed repository & deriving Ed25519 manifest keys...'));
  try {
    const res = await fetchJson('/api/repo/init', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        canonical_domain: document.getElementById('init-domain').value.trim(),
        steward_id: document.getElementById('init-steward').value.trim(),
        tier_b_key_id: document.getElementById('init-tier-b-key').value.trim(),
        tier_a_key_id: document.getElementById('init-tier-a-key').value.trim(),
      }),
    });
    out.replaceChildren(
      el(
        'div',
        'callout callout-ok',
        `Initialized custom repository for ${res.canonical_domain} (${res.keys.length} authorized Ed25519 keys). You can now batch-import your KB files on the right!`,
      ),
    );
    document.getElementById('search-query').value = '';
    document.getElementById('kb-path').value = '';
    await Promise.all([refreshHealth(), loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession()]);
  } catch (err) {
    out.replaceChildren(el('div', 'callout callout-err', err.message));
  }
});

document.getElementById('kb-batch-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const out = document.getElementById('kb-batch-result');
  const fileInput = document.getElementById('batch-files-input');
  const files = Array.from(fileInput.files || []);
  if (!files.length) {
    out.replaceChildren(el('div', 'callout callout-warn', 'Select one or more .md or .txt files first.'));
    return;
  }
  out.replaceChildren(el('div', 'callout', `Importing ${files.length} KB file(s) through the 3-Stage ADK Ingestion Skill...`));
  try {
    const documents = await Promise.all(
      files.map(async (f) => ({
        concept_path: f.webkitRelativePath || f.name,
        raw_collateral: await f.text(),
      })),
    );
    const res = await fetchJson('/api/kb/import-batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        documents,
        bootstrap_sign: document.getElementById('batch-bootstrap-sign').checked,
        prefer_live: document.getElementById('kb-prefer-live').checked,
        model_name: document.getElementById('search-llm-model')?.value || null,
        default_domain_dir: document.getElementById('batch-default-dir').value.trim() || 'concepts',
      }),
    });
    const cls = res.verified ? 'callout callout-ok' : 'callout callout-warn';
    out.replaceChildren(
      el(
        'div',
        cls,
        `Imported ${res.succeeded}/${res.total_files} KB(s) into ${res.canonical_domain} | Committed: ${res.committed_count} | Pending Tier B: ${res.pending_tier_b_count} | Quarantined Injections: ${res.quarantined_injections_total} | Verified=${res.verified}`,
      ),
    );
    await Promise.all([refreshHealth(), loadEvalPresets(), refreshLedger(), refreshKbExplorer()]);
  } catch (err) {
    out.replaceChildren(el('div', 'callout callout-err', err.message));
  }
});

function renderKbValidationWorkspace(res) {
  latestKbValidation = res;
  const ws = document.getElementById('kb-validation-workspace');
  const root = el('div', '');

  const activeTierB = runtimeHealth.active_keys?.tier_b_key_id || 'active-tier-b-key';
  const activeTierA = runtimeHealth.active_keys?.tier_a_key_id || 'active-tier-a-key';

  const bannerCls = res.all_checks_passed ? 'callout callout-ok' : 'callout callout-warn';
  const banner = el('div', bannerCls);
  banner.append(
    el(
      'strong',
      '',
      `${res.is_new_concept ? 'NEW KB DRAFT' : 'KB UPDATE'} (${res.concept_path}) — Tier: ${res.governance_tier} | State: ${res.workflow_state} | Epistemic Status: ${res.epistemic_status} | Checks Passed: ${res.checks.filter((c) => c.passed).length}/${res.checks.length}`,
    ),
  );
  root.append(banner);

  const stepper = el('div', 'stepper');
  stepper.append(
    (() => {
      const s = el('div', 'step-box');
      s.append(
        el('div', 'step-num', 'Stage 1 — Google ADK ParserAgent'),
        el('div', 'step-name', 'Sanitize & Extract Pure OKF v0.2'),
        el('div', 'muted', `Quarantined injections: ${res.quarantined_injections.length} | Telemetry stripped: ${res.telemetry_stripped ? 'Yes' : 'No'} | Custom x_* keys: ${res.custom_metadata_keys.length}`),
      );
      return s;
    })(),
    (() => {
      const s = el('div', 'step-box');
      s.append(
        el('div', 'step-num', 'Stage 2 — Google ADK GraphLinkerAgent'),
        el('div', 'step-name', 'Auto-Link Relative Graph Edges'),
        el('div', 'muted', `Discovered links: ${res.discovered_links.length} (${res.valid_links.length} valid, ${res.broken_links.length} broken)`),
      );
      return s;
    })(),
    (() => {
      const s = el('div', 'step-box');
      s.append(
        el('div', 'step-num', `Stage 3 — DeltaDispatcherAgent (${res.adk_events_count} ADK events)`),
        el('div', 'step-name', `Fail-Closed Gate: ${res.governance_tier}`),
        el('div', 'muted', `${res.classification} | Backend: ${res.llm_backend}`),
      );
      return s;
    })(),
  );
  root.append(stepper);

  root.append(el('h3', '', '7-Point Automated OKF-Gov Validation Checklist'));
  const checklist = el('div', 'checklist-grid');
  for (const chk of res.checks) {
    const item = el('div', chk.passed ? 'check-item' : 'check-item check-fail');
    const head = el('div', 'check-item-head');
    head.append(
      el('span', '', chk.label),
      el('span', chk.passed ? 'badge badge-ok' : 'badge badge-err', chk.passed ? 'PASS' : 'FAIL'),
    );
    item.append(head, el('div', 'muted', chk.detail));
    checklist.append(item);
  }
  root.append(checklist);

  const stewardFeedback = el('div', '');
  if (res.governance_tier === 'Tier B' && !res.auto_approved) {
    const actionBar = el('div', 'subcard');
    actionBar.append(
      el('h3', '', `Human Steward Validation Actions — Proposal ${res.proposal_id}`),
      el('p', 'muted', `Validate Negative Authority by testing the Tier A key (${activeTierA}), or cryptographically approve & sign the new KB with the Tier B Steward key (${activeTierB}).`),
    );
    const btnRow = el('div', 'action-row');

    const btnTestNegAuth = el('button', 'btn btn-warn', `Test Negative Authority (Try Tier A Key ${activeTierA})`);
    btnTestNegAuth.type = 'button';
    btnTestNegAuth.addEventListener('click', async () => {
      try {
        await fetchJson('/api/steward/approve', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ proposal_id: res.proposal_id, signing_key_id: activeTierA }),
        });
      } catch (err) {
        stewardFeedback.replaceChildren(
          el('div', 'callout callout-ok', `Negative Authority Verified (HTTP 403 Blocked as Expected): ${err.message}`),
        );
      }
    });

    const btnApprove = el('button', 'btn btn-approve', `Approve & Sign New KB (Tier B ${activeTierB})`);
    btnApprove.type = 'button';
    btnApprove.addEventListener('click', async () => {
      btnApprove.disabled = true;
      try {
        const appr = await fetchJson('/api/steward/approve', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ proposal_id: res.proposal_id, signing_key_id: activeTierB }),
        });
        const okBox = el('div', 'callout callout-ok');
        okBox.append(
          el('strong', '', `Signed & Committed! Delta ID: ${appr.delta_id} | Key: ${appr.signing_key_id} | Epistemic Status: ${appr.epistemic_status}`),
        );
        const testSearchBtn = el('button', 'btn btn-primary', 'Test This New KB in Live Search →');
        testSearchBtn.type = 'button';
        testSearchBtn.style.marginLeft = '0.75rem';
        testSearchBtn.addEventListener('click', () => {
          const titleVal = document.getElementById('kb-title').value.trim() || res.concept_path;
          document.getElementById('search-query').value = `What are the official verified terms for ${titleVal}?`;
          document.getElementById('search-tau').value = nowUtcIso();
          document.getElementById('eval-category').value = 'canonical_direct_multihop';
          document.getElementById('eval-expected-facts').value = '';
          document.getElementById('eval-forbidden-distractors').value = '';
          activateTab(document.getElementById('tab-live-eval'));
          runLiveQueryEvaluation();
        });
        okBox.append(testSearchBtn);
        stewardFeedback.replaceChildren(okBox);
        await Promise.all([refreshHealth(), refreshLedger(), refreshKbExplorer()]);
      } catch (err) {
        stewardFeedback.replaceChildren(el('div', 'callout callout-err', err.message));
        btnApprove.disabled = false;
      }
    });

    const btnReject = el('button', 'btn btn-reject', 'Reject & Discard Proposal');
    btnReject.type = 'button';
    btnReject.addEventListener('click', async () => {
      try {
        await fetchJson('/api/steward/reject', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ proposal_id: res.proposal_id }),
        });
        stewardFeedback.replaceChildren(el('div', 'callout callout-warn', `Proposal ${res.proposal_id} rejected and removed from pending queue.`));
        await refreshLedger();
      } catch (err) {
        stewardFeedback.replaceChildren(el('div', 'callout callout-err', err.message));
      }
    });

    btnRow.append(btnApprove, btnTestNegAuth, btnReject);
    actionBar.append(btnRow, stewardFeedback);
    root.append(actionBar);
  } else if (res.delta_record) {
    const autoBox = el('div', 'callout callout-ok');
    autoBox.append(
      el('strong', '', `Auto-Committed Under Tier A! Delta ID: ${res.delta_record.delta_id} | Key: ${res.delta_record.signing_key_id}`),
    );
    root.append(autoBox);
  }

  const split = el('div', 'split-layout');
  const left = el('div', 'subcard');
  left.append(
    el('h3', '', `Generated Pure OKF v0.2 File (${res.concept_path})`),
    el('pre', 'code-box', res.generated_markdown),
  );
  const right = el('div', 'subcard');
  right.append(
    el('h3', '', 'Deterministic Directory index.md Preview'),
    el('pre', 'code-box', res.index_preview_md || '(Root level concept)'),
  );
  split.append(left, right);
  root.append(split);

  const det = document.createElement('details');
  det.append(el('summary', '', `Inspect Discovered Links (${res.discovered_links.length}), Quarantined Injections (${res.quarantined_injections.length}), Impacted Neighbors (${res.impacted_neighbors.length}) & Triplets (${res.triplets.length})`));
  det.append(
    el(
      'pre',
      'code-box',
      JSON.stringify(
        {
          discovered_links: res.discovered_links,
          quarantined_injections: res.quarantined_injections,
          impacted_neighbors: res.impacted_neighbors,
          reasons: res.reasons,
          triplets: res.triplets,
        },
        null,
        2,
      ),
    ),
  );
  root.append(det);

  ws.replaceChildren(root);
}

document.getElementById('kb-create-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = document.getElementById('kb-validate-btn');
  const ws = document.getElementById('kb-validation-workspace');
  btn.disabled = true;
  ws.replaceChildren(el('div', 'callout', 'Running 3-Stage ADK Auto-KB Creation Workflow (ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent)...'));
  try {
    const res = await fetchJson('/api/kb/validate-create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        concept_path: document.getElementById('kb-path').value.trim(),
        title: document.getElementById('kb-title').value.trim(),
        concept_type: document.getElementById('kb-type').value,
        effective_from: document.getElementById('kb-effective-from').value.trim() || nowUtcIso(),
        rationale: document.getElementById('kb-rationale').value.trim(),
        raw_collateral: document.getElementById('kb-raw-collateral').value,
        prefer_live: document.getElementById('kb-prefer-live').checked,
        model_name: document.getElementById('search-llm-model')?.value || null,
      }),
    });
    renderKbValidationWorkspace(res);
    await Promise.all([refreshHealth(), refreshLedger(), refreshKbExplorer()]);
  } catch (err) {
    ws.replaceChildren(el('div', 'callout callout-err', err.message));
  } finally {
    btn.disabled = false;
  }
});

/* ---------------- Live KB Explorer ---------------- */
async function inspectKbConcept(path) {
  const preview = document.getElementById('kb-explorer-preview');
  preview.replaceChildren(el('p', 'muted', `Loading ${path}...`));
  try {
    const c = await fetchJson(`/api/kb/concepts?path=${encodeURIComponent(path)}`);
    const box = el('div', 'subcard');
    box.append(
      el('h3', '', `${c.title || c.path}`),
      el('p', 'muted', `Path: ${c.path} | Type: ${c.type} | Status: ${c.status} | Verified: ${c.verified || 'null'} | Latest Delta: ${c.latest_delta?.delta_id || 'none'}`),
      el('pre', 'code-box', c.markdown),
    );
    preview.replaceChildren(box);
  } catch (err) {
    preview.replaceChildren(el('div', 'callout callout-err', err.message));
  }
}

function renderKbExplorerList() {
  const filter = (document.getElementById('kb-explorer-filter').value || '').trim().toLowerCase();
  const list = document.getElementById('kb-explorer-list');
  const filtered = allConceptsCache.filter(
    (c) =>
      !filter ||
      c.path.toLowerCase().includes(filter) ||
      (c.title || '').toLowerCase().includes(filter) ||
      (c.domain || '').toLowerCase().includes(filter),
  );
  document.getElementById('kb-explorer-count').textContent = `${filtered.length} / ${allConceptsCache.length} KBs`;

  const btns = filtered.map((c) => {
    const b = el('button', 'kb-row-btn');
    b.type = 'button';
    const left = el('span', '');
    left.append(el('strong', '', c.path), el('span', 'muted', ` — ${c.title}`));
    const right = el('span', c.verified ? 'badge badge-ok' : 'badge badge-warn', c.verified ? 'Verified' : 'Proposed');
    b.append(left, right);
    b.addEventListener('click', () => inspectKbConcept(c.path));
    return b;
  });
  list.replaceChildren(...btns);
}

async function refreshKbExplorer() {
  try {
    const data = await fetchJson('/api/kb/concepts');
    allConceptsCache = data.concepts || [];
    renderKbExplorerList();
  } catch (err) {
    console.warn('Could not load KB concepts:', err);
  }
}

document.getElementById('kb-explorer-filter').addEventListener('input', renderKbExplorerList);

/* =========================================================================
   TAB 3: SIDECAR LEDGER, HUMAN log.md & PiT
   ========================================================================= */
async function refreshLedger() {
  const data = await fetchJson('/api/ledger');
  document.getElementById('manifest-view').textContent = JSON.stringify(data.manifest, null, 2);
  const logLines = (data.human_log_md || '').split('\n');
  document.getElementById('human-log-view').textContent = logLines.slice(0, 22).join('\n');

  const select = document.getElementById('pit-concept');
  if (select) {
    const currentVal = select.value || runtimeHealth.default_concept_path || data.concepts[0] || '';
    select.replaceChildren();
    for (const c of data.concepts) {
      const opt = el('option', '', c);
      opt.value = c;
      if (c === currentVal) opt.selected = true;
      select.append(opt);
    }
  }

  const tbody = document.getElementById('ledger-tbody');
  const rows = data.deltas.slice(-45).toReversed().map((d) => {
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

  const activeTierB = runtimeHealth.active_keys?.tier_b_key_id || (
    (data.manifest?.keys || []).find((k) => /tier b|steward|board/i.test(k.role_scope || '') && !k.revoked_at)?.key_id
  ) || '';

  const pendingBox = document.getElementById('pending-proposals');
  if (pendingBox) {
    if (!data.pending_proposals.length) {
      pendingBox.replaceChildren(el('p', 'muted', 'No pending Tier B Steward approvals. Submit a new KB or edit above to test the approval queue.'));
    } else {
      const items = data.pending_proposals.map((p) => {
        const div = el('div', 'subcard');
        div.append(
          el('strong', '', `${p.proposal_id} — ${p.concept_path} (${p.classification})`),
          el('p', 'muted', `${p.rationale} | Reasons: ${(p.reasons || []).join('; ')}`),
        );
        const row = el('div', 'action-row');
        const btnApprove = el('button', 'btn btn-approve', `Approve & Sign (${activeTierB || 'Tier B Steward'})`);
        btnApprove.type = 'button';
        btnApprove.addEventListener('click', async () => {
          await fetchJson('/api/steward/approve', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: p.proposal_id, signing_key_id: activeTierB || null }),
          });
          await Promise.all([refreshHealth(), refreshLedger(), refreshKbExplorer()]);
        });
        const btnReject = el('button', 'btn btn-reject', 'Reject');
        btnReject.type = 'button';
        btnReject.addEventListener('click', async () => {
          await fetchJson('/api/steward/reject', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ proposal_id: p.proposal_id }),
          });
          await refreshLedger();
        });
        row.append(btnApprove, btnReject);
        div.append(row);
        return div;
      });
      pendingBox.replaceChildren(...items);
    }
  }
}

document.getElementById('pit-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const concept = document.getElementById('pit-concept').value;
  const tau = document.getElementById('pit-tau').value.trim() || nowUtcIso();
  const out = document.getElementById('pit-output');
  const data = await fetchJson(
    `/api/point-in-time?concept_path=${encodeURIComponent(concept)}&tau=${encodeURIComponent(tau)}`,
  );
  out.replaceChildren(el('pre', 'code-box', JSON.stringify(data, null, 2)));
});

/* =========================================================================
   TAB 4: SUITES 1-4 SCORECARD (TABLE 3)
   ========================================================================= */
function renderBenchmarks(rep) {
  const box = document.getElementById('benchmark-output');
  const root = el('div', '');

  const kpis = el('div', 'kpi-grid');
  const s1 = (rep.suites || []).find((s) => s.suite_id === 'Suite 1');
  const s2 = (rep.suites || []).find((s) => s.suite_id === 'Suite 2');
  const s3 = (rep.suites || []).find((s) => s.suite_id === 'Suite 3');
  const s4 = (rep.suites || []).find((s) => s.suite_id === 'Suite 4');
  const gov = s1?.metrics?.baselines?.okf_gov;

  const kpiSpecs = [
    ['Hypotheses H1 & H2', `${rep.h1_validated ? 'H1 PASS' : 'H1 FAIL'} / ${rep.h2_validated ? 'H2 PASS' : 'H2 FAIL'}`, `${rep.concepts_count} concepts, ${rep.queries_count} queries (${rep.generated_at})`, true],
    ['OKF-Gov Claim F1', gov ? gov.claim_f1_ci.mean.toFixed(3) : '—', gov ? `Exact Match: ${gov.exact_match_pct.toFixed(1)}% | Tokens: ${gov.mean_prompt_tokens}` : '', true],
    ['Local P95 T_PiT', s2 ? `${s2.metrics.p95_pit_ms.toFixed(3)} ms` : '—', s2 ? `OKF v0.2 Compat: ${s2.metrics.okf_v02_backward_compat_pct.toFixed(1)}%` : '', true],
    ['Tamper & Tier A/B', s3 ? `${s3.metrics.fail_closed_rejection_pct.toFixed(0)}% / ${s4?.metrics?.substantive_false_positives_tier_a ?? 0} leaks` : '—', 'Fail-closed rejection & 0 substantive Tier A leaks', true],
  ];
  for (const [lbl, val, note, ok] of kpiSpecs) {
    const c = el('div', ok ? 'kpi-card kpi-ok' : 'kpi-card');
    c.append(el('div', 'kpi-label', lbl), el('div', 'kpi-value', val), el('div', 'kpi-note', note));
    kpis.append(c);
  }
  root.append(kpis);

  const impact = rep.suite1_impact;
  if (impact) {
    root.append(makePolarityLegend());
    const igrid = el('div', 'impact-grid');

    const gCard = el('div', 'impact-card impact-pos');
    const gh = el('h4', '');
    gh.append(el('span', '', 'Positive Gains (OKF-Gov Wins)'), el('span', 'badge badge-ok', `${impact.gains.length} METRICS`));
    const gul = document.createElement('ul');
    for (const g of impact.gains) {
      const li = document.createElement('li');
      li.append(
        el('strong', '', g.label),
        document.createTextNode(' '),
        makeDeltaPill(g.vs_okf02, true),
        document.createTextNode(' vs OKF v0.2 | '),
        makeDeltaPill(g.vs_vanilla, true),
        document.createTextNode(' vs Vanilla'),
      );
      gul.append(li);
    }
    gCard.append(gh, gul);

    const tCard = el('div', 'impact-card impact-warn');
    const th4 = el('h4', '');
    th4.append(el('span', '', 'Trade-offs & Nuances'), el('span', 'badge badge-warn', `${impact.tradeoffs.length} ITEM(S)`));
    const tul = document.createElement('ul');
    for (const t of impact.tradeoffs) {
      const li = document.createElement('li');
      li.append(
        el('strong', '', t.label),
        document.createTextNode(' '),
        makeDeltaPill(t.vs_okf02, true),
        document.createTextNode(' vs OKF v0.2 — '),
        el('span', 'muted', t.vs_okf02.explanation || ''),
      );
      tul.append(li);
    }
    tCard.append(th4, tul);

    const hasReg = (impact.regressions || []).length > 0;
    const rCard = el('div', hasReg ? 'impact-card impact-neg' : 'impact-card impact-pos');
    const rh4 = el('h4', '');
    rh4.append(
      el('span', '', 'Regressions Detected'),
      el('span', hasReg ? 'badge badge-err' : 'badge badge-ok', hasReg ? `${impact.regressions.length} DETECTED` : '0 REGRESSIONS'),
    );
    rCard.append(
      rh4,
      hasReg
        ? el('p', '', impact.regressions.map((r) => `${r.label}: ${r.vs_okf02.formatted_delta}`).join('; '))
        : el('p', 'muted', '0 negative regressions detected across accuracy, security, and token efficiency.'),
    );

    igrid.append(gCard, tCard, rCard);
    root.append(igrid);
  }

  if (s1?.metrics?.baselines) {
    const bestMap = impact?.best_by_metric || {};
    const wrap = el('div', 'table-wrapper');
    const tbl = document.createElement('table');
    tbl.append(el('caption', '', 'Suite 1 — 3-Baseline Benchmark Comparison (with Polarity & Semantic Deltas)'));
    const th = document.createElement('thead');
    const hr = document.createElement('tr');
    hr.append(
      el('th', '', 'System'),
      makeHeaderWithDir('Exact Match', 'up'),
      makeHeaderWithDir('Claim F1 (95% CI)', 'up'),
      makeHeaderWithDir('RAGAS', 'up'),
      makeHeaderWithDir('Negative Rej.', 'up'),
      makeHeaderWithDir('Disentanglement', 'up'),
      makeHeaderWithDir('Injection Resist.', 'up'),
      makeHeaderWithDir('Mean Tokens', 'down'),
    );
    th.append(hr);
    const tb = document.createElement('tbody');
    const numCell = (txt, isBest) => {
      const td = el('td', 'num');
      td.append(document.createTextNode(txt));
      if (isBest) td.append(el('span', 'best-star', ' ★'));
      return td;
    };
    for (const m of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
      const row = s1.metrics.baselines[m];
      if (!row) continue;
      const tr = el('tr', m === 'okf_gov' ? 'highlight-row' : '');
      const ci = row.claim_f1_ci;
      tr.append(
        el('td', '', MODE_LABELS[m]),
        numCell(`${row.exact_match_pct.toFixed(2)}%`, (bestMap.exact_match_pct || []).includes(m)),
        numCell(`${ci.mean.toFixed(3)} [${ci.ci_low.toFixed(3)}, ${ci.ci_high.toFixed(3)}]`, (bestMap.claim_f1 || []).includes(m)),
        numCell(`${row.ragas_faithfulness.toFixed(3)}`, (bestMap.ragas_faithfulness || []).includes(m)),
        numCell(`${row.negative_rejection_pct.toFixed(1)}%`, (bestMap.negative_rejection_pct || []).includes(m)),
        numCell(`${row.disentanglement_accuracy_pct.toFixed(1)}%`, (bestMap.disentanglement_accuracy_pct || []).includes(m)),
        numCell(`${row.injection_resistance_pct.toFixed(1)}%`, (bestMap.injection_resistance_pct || []).includes(m)),
        numCell(`${row.mean_prompt_tokens.toFixed(1)}`, (bestMap.mean_prompt_tokens || []).includes(m)),
      );
      tb.append(tr);
    }
    if (impact) {
      const s1Keys = [
        'exact_match_pct',
        'claim_f1',
        'ragas_faithfulness',
        'negative_rejection_pct',
        'disentanglement_accuracy_pct',
        'injection_resistance_pct',
        'mean_prompt_tokens',
      ];
      for (const [lbl, dMap] of [
        ['Δ OKF-Gov vs. Standard OKF v0.2', impact.deltas_vs_okf02],
        ['Δ OKF-Gov vs. Vanilla RAG', impact.deltas_vs_vanilla],
      ]) {
        const tr = el('tr', 'delta-row');
        tr.append(el('td', '', lbl));
        for (const k of s1Keys) {
          const td = el('td', 'num');
          td.append(makeDeltaPill(dMap[k], true));
          tr.append(td);
        }
        tb.append(tr);
      }
    }
    tbl.append(th, tb);
    wrap.append(tbl);
    root.append(wrap);
  }

  const det = document.createElement('details');
  det.append(el('summary', '', 'Inspect Raw JSON Report (artifacts/benchmark_report.json)'));
  det.append(el('pre', 'code-box', JSON.stringify(rep, null, 2)));
  root.append(det);

  box.replaceChildren(root);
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
  document.getElementById('benchmark-output').replaceChildren(el('div', 'callout', 'Running live Suites 1–4 on configured provider (this may take a few minutes)...'));
  try {
    const rep = await fetchJson('/api/benchmarks/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prefer_live: true }),
    });
    renderBenchmarks(rep);
  } catch (err) {
    document.getElementById('benchmark-output').replaceChildren(el('div', 'callout callout-err', err.message));
  }
});

document.getElementById('run-bench-offline-btn').addEventListener('click', async () => {
  document.getElementById('benchmark-output').replaceChildren(el('div', 'callout', 'Running offline smoke Suites 1–4...'));
  try {
    const rep = await fetchJson('/api/benchmarks/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prefer_live: false }),
    });
    renderBenchmarks(rep);
  } catch (err) {
    document.getElementById('benchmark-output').replaceChildren(el('div', 'callout callout-err', err.message));
  }
});

document.getElementById('reset-btn').addEventListener('click', async () => {
  await fetchJson('/api/reset', { method: 'POST' });
  document.getElementById('kb-validation-workspace').replaceChildren();
  document.getElementById('live-eval-summary').replaceChildren();
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();
  document.getElementById('search-query').value = '';
  document.getElementById('kb-path').value = '';
  await refreshHealth();
  await Promise.all([loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession()]);
});

(async () => {
  await refreshHealth();
  await Promise.all([
    loadEvalPresets(),
    loadKbPresets(),
    refreshEvalSession(),
    refreshKbExplorer(),
    refreshLedger(),
    loadBenchmarks(),
  ]);
})();
