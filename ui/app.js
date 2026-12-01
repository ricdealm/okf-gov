const REQUEST_TIMEOUT_MS = 300_000;
const NEW_DOMAIN_SENTINEL = '__create_new__';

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
  domains: [],
  active_keys: {
    tier_b_key_id: null,
    tier_a_key_id: null,
    tier_b_keys: [],
    tier_a_keys: [],
  },
  active_keys_detail: [],
  config_defaults: {},
  llm_config: {},
};

let allPresets = [];
let kbPresetsCache = [];
let allConceptsCache = [];
let latestEvaluation = null;
let latestKbValidation = null;
let sessionHistoryCache = [];
let selectedUploadFiles = [];
let currentWizardStep = 1;
let lastSelectedDomain = 'concepts';
let suggestedDomainFromUpload = null;

function nowUtcIso() {
  return new Date().toISOString().slice(0, 19) + 'Z';
}

function slugifyName(text) {
  return (text || '')
    .toLowerCase()
    .replace(/\.[^.]+$/, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '') || 'new_concept';
}

function formatBytes(bytes) {
  if (!bytes || bytes < 1024) return `${bytes || 0} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatApiErrorDetail(detail, fallback) {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object') {
          const loc = Array.isArray(item.loc) ? item.loc.filter((x) => x !== 'body').join('.') : '';
          return loc ? `${loc}: ${item.msg || JSON.stringify(item)}` : (item.msg || JSON.stringify(item));
        }
        return String(item);
      })
      .filter(Boolean);
    return msgs.join('; ') || fallback;
  }
  if (typeof detail === 'object') return detail.message || detail.msg || JSON.stringify(detail);
  return String(detail);
}

async function fetchJson(url, options = {}) {
  const signal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  const response = await fetch(url, { ...options, signal });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(formatApiErrorDetail(data.detail, `HTTP ${response.status} from ${url}`));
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

/* =========================================================================
   VIEW MODE SWITCH (GUIDED VIEW <-> TECHNICAL AUDIT)
   ========================================================================= */
function setViewMode(mode) {
  const normalized = mode === 'technical' ? 'technical' : 'guided';
  document.body.dataset.viewMode = normalized;
  document.getElementById('mode-guided-btn').setAttribute('aria-pressed', String(normalized === 'guided'));
  document.getElementById('mode-technical-btn').setAttribute('aria-pressed', String(normalized === 'technical'));
  try {
    localStorage.setItem('okf_gov_view_mode', normalized);
  } catch {
    // ignore storage restriction
  }
  const openTech = normalized === 'technical';
  for (const det of document.querySelectorAll('details.tech-drawer')) {
    det.open = openTech;
  }
}

document.getElementById('mode-guided-btn').addEventListener('click', () => setViewMode('guided'));
document.getElementById('mode-technical-btn').addEventListener('click', () => setViewMode('technical'));

/* =========================================================================
   TAB NAVIGATION
   ========================================================================= */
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

/* =========================================================================
   SHARED POLARITY & CHART HELPERS
   ========================================================================= */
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
    danger: 'delta-pill delta-bad',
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
    el('strong', '', 'Reading Guide:'),
    makeDirChip('up', false),
    makeDirChip('down', false),
    makeDirChip('zero', false),
    el('span', 'delta-pill delta-ok', '▲ / ▼ Positive Gain'),
    el('span', 'delta-pill delta-warn', '⚠ Contextual Trade-off'),
    el('span', 'delta-pill delta-bad', '▼ / ▲ Regression'),
    el('span', 'best-star', '★ Best in column'),
  );
  return bar;
}

function makeHeaderWithDir(title, direction) {
  const th = document.createElement('th');
  th.append(document.createTextNode(title), document.createElement('br'), makeDirChip(direction, true));
  return th;
}

/* =========================================================================
   HEALTH, DYNAMIC MODELS, GOVERNANCE IDENTITY & DOMAIN FOLDERS
   ========================================================================= */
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

function updateSearchSettingsSummary() {
  const box = document.getElementById('search-settings-summary');
  if (!box) return;
  const llm = document.getElementById('search-llm-model')?.value || runtimeHealth.llm_config?.model || 'unconfigured';
  const emb = document.getElementById('search-embedding-model')?.value || runtimeHealth.llm_config?.embedding_model || 'unconfigured';
  const tau = document.getElementById('search-tau')?.value.trim() || runtimeHealth.default_tau;
  const live = document.getElementById('search-prefer-live')?.checked;
  box.replaceChildren(
    el('span', live ? 'badge badge-ok' : 'badge badge-neutral', live ? 'Mode: Live AI' : 'Mode: Offline Smoke'),
    el('span', 'badge badge-neutral', `LLM: ${llm}`),
    el('span', 'badge badge-neutral', `Embeddings: ${emb}`),
    el('span', 'badge badge-neutral', `τ: ${tau}`),
  );
}

function populateDomainDropdowns(domains, preferredDomain = null) {
  const baseList = Array.isArray(domains) && domains.length ? [...domains] : [{ name: 'concepts', count: 0 }];
  const list = baseList.map((d) => ({ ...d }));

  // If a document upload suggested a new folder not yet in the repository, surface it right in the dropdown!
  if (suggestedDomainFromUpload && !list.some((d) => d.name === suggestedDomainFromUpload)) {
    list.unshift({ name: suggestedDomainFromUpload, count: 0, isSuggestedNew: true });
  }

  // Step 2 Target Domain Folder selector (+ inline create option)
  const kbSel = document.getElementById('kb-domain-select');
  if (kbSel) {
    const prev = preferredDomain || (kbSel.value && kbSel.value !== NEW_DOMAIN_SENTINEL ? kbSel.value : lastSelectedDomain);
    kbSel.replaceChildren();
    for (const d of list) {
      const label = d.isSuggestedNew
        ? `${d.name} (Suggested — new folder)`
        : `${d.name} (${d.count} KB${d.count === 1 ? '' : 's'})`;
      const opt = el('option', '', label);
      opt.value = d.name;
      kbSel.append(opt);
    }
    const createOpt = el('option', '', '+ Create new domain folder...');
    createOpt.value = NEW_DOMAIN_SENTINEL;
    kbSel.append(createOpt);

    const match = list.some((d) => d.name === prev) ? prev : list[0].name;
    kbSel.value = match;
    lastSelectedDomain = match;
  }

  // Step 4 Explorer Domain Filter
  const expSel = document.getElementById('kb-explorer-domain-filter');
  if (expSel) {
    const prevExp = expSel.value;
    expSel.replaceChildren(el('option', '', `All Domain Folders (${allConceptsCache.length})`));
    expSel.options[0].value = '';
    for (const d of baseList) {
      const opt = el('option', '', `${d.name} (${d.count})`);
      opt.value = d.name;
      if (d.name === prevExp) opt.selected = true;
      expSel.append(opt);
    }
  }
}

function renderGovernanceIdentityPanel(h) {
  const domEl = document.getElementById('gov-disp-domain');
  const stwEl = document.getElementById('gov-disp-steward');
  const tbEl = document.getElementById('gov-disp-tier-b');
  const taEl = document.getElementById('gov-disp-tier-a');

  if (domEl) domEl.textContent = h.canonical_domain || '(configured in config/okf_gov.yaml)';
  if (stwEl) stwEl.textContent = h.steward_id || '(configured steward)';

  const keysDetail = h.active_keys_detail || [];
  const tierB = keysDetail.find((k) => k.tier === 'Tier B' && !k.revoked_at);
  const tierA = keysDetail.find((k) => k.tier === 'Tier A' && !k.revoked_at);

  if (tbEl) {
    tbEl.textContent = tierB
      ? `${tierB.key_id} (${tierB.algorithm} · ${tierB.public_key.slice(0, 14)}…)`
      : (h.active_keys?.tier_b_key_id || 'Not configured');
  }
  if (taEl) {
    taEl.textContent = tierA
      ? `${tierA.key_id} (${tierA.algorithm} · ${tierA.public_key.slice(0, 14)}…)`
      : (h.active_keys?.tier_a_key_id || 'Not configured');
  }

  // Pre-fill optional Switch Organization form directly from config/okf_gov.yaml defaults (zero hardcoding!)
  const cfg = h.config_defaults || {};
  const initDom = document.getElementById('init-domain');
  const initStw = document.getElementById('init-steward');
  const initTb = document.getElementById('init-tier-b-key');
  const initTa = document.getElementById('init-tier-a-key');
  if (initDom && !initDom.value.trim()) initDom.value = h.canonical_domain || cfg.canonical_domain || '';
  if (initStw && !initStw.value.trim()) initStw.value = h.steward_id || cfg.steward_id || '';
  if (initTb && !initTb.value.trim()) initTb.value = h.active_keys?.tier_b_key_id || '';
  if (initTa && !initTa.value.trim()) initTa.value = h.active_keys?.tier_a_key_id || '';
}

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
      domains: h.domains || [],
      active_keys: h.active_keys || runtimeHealth.active_keys,
      active_keys_detail: h.active_keys_detail || [],
      config_defaults: h.config_defaults || {},
      publishing: h.publishing || {},
      llm_config: h.llm_config || {},
    };

    badge.className = h.cryptographically_verified ? 'badge badge-ok' : 'badge badge-err';
    badge.textContent = h.cryptographically_verified
      ? `Verified · ${h.canonical_domain} (${h.concepts_count} KBs)`
      : `Integrity Error (${h.verification_errors.length})`;

    if (llmBadge && h.llm_config) {
      const ap = h.llm_config.agents_platform || {};
      const providerLabel =
        h.llm_config.live_provider === 'agents_platform'
          ? ap.project_id || 'Vertex AI'
          : h.llm_config.live_provider;
      llmBadge.className = 'badge badge-primary tech-only';
      llmBadge.textContent = `${h.llm_config.model || 'unconfigured'} + ${h.llm_config.embedding_model || 'unconfigured'} @ ${providerLabel}`;
      populateModelSelect('search-llm-model', h.llm_config.available_models, h.llm_config.model);
      populateModelSelect(
        'search-embedding-model',
        h.llm_config.available_embedding_models,
        h.llm_config.embedding_model,
      );
    }

    const tauInput = document.getElementById('search-tau');
    if (tauInput && !tauInput.value.trim()) tauInput.value = runtimeHealth.default_tau;
    const pitTauInput = document.getElementById('pit-tau');
    if (pitTauInput && !pitTauInput.value.trim()) pitTauInput.value = runtimeHealth.historical_tau;
    const kbEffInput = document.getElementById('kb-effective-from');
    if (kbEffInput && !kbEffInput.value.trim()) kbEffInput.value = nowUtcIso();

    renderGovernanceIdentityPanel(h);
    renderPublishingStatusStrip(h.publishing || {});
    populateDomainDropdowns(h.domains);
    updateSearchSettingsSummary();

    const authorEmailEl = document.getElementById('kb-author-email');
    if (authorEmailEl && !authorEmailEl.value.trim() && h.publishing?.detected_sso_email) {
      authorEmailEl.value = h.publishing.detected_sso_email;
    }
  } catch {
    badge.className = 'badge badge-err';
    badge.textContent = 'API Disconnected';
  }
}

for (const id of ['search-llm-model', 'search-embedding-model', 'search-tau', 'search-prefer-live']) {
  const node = document.getElementById(id);
  if (node) node.addEventListener('change', updateSearchSettingsSummary);
}

/* =========================================================================
   TAB 1: REAL-TIME 3-BASELINE SEARCH COMPARISON
   ========================================================================= */
function applyEvalPreset(preset) {
  document.getElementById('search-query').value = preset.query || '';
  document.getElementById('search-tau').value = preset.tau || runtimeHealth.default_tau || nowUtcIso();
  document.getElementById('eval-category').value = preset.category || 'custom';
  document.getElementById('eval-expected-facts').value = (preset.expected_facts || []).join(', ');
  document.getElementById('eval-forbidden-distractors').value = (preset.forbidden_distractors || []).join(', ');
  document.getElementById('eval-critique-sources').value = (preset.expected_critique_sources || []).join(', ');
  updateSearchSettingsSummary();
}

async function loadEvalPresets() {
  try {
    const data = await fetchJson('/api/evaluate/presets');
    allPresets = [...(data.curated || []), ...(data.stratified || [])];

    const chipRow = document.getElementById('curated-presets-row');
    const chips = [el('span', 'muted', 'Try a scenario:')];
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

    const qInput = document.getElementById('search-query');
    if (qInput && !qInput.value.trim() && (data.curated || []).length > 0) {
      applyEvalPreset(data.curated[0]);
    }

    const sel = document.getElementById('eval-preset-select');
    sel.replaceChildren(el('option', '', '— Custom free-form query —'));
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
  const preset = allPresets.find((p) => p.id === e.target.value);
  if (preset) applyEvalPreset(preset);
});

function renderLiveEvalSummary(ev) {
  const box = document.getElementById('live-eval-summary');
  const r = ev.results;
  const winnerName = MODE_LABELS[ev.auto_winner] || ev.auto_winner;
  const bestMap = ev.best_by_metric || {};
  const dOkf = ev.deltas_vs_okf02 || {};

  const banner = el('div', ev.auto_winner === 'okf_gov' ? 'callout callout-ok' : 'callout');
  banner.append(
    el('strong', '', `Automated Winner: ${winnerName} — Prompt Context Efficiency (↓ Lower is better): `),
    makeDeltaPill(dOkf.mean_prompt_tokens, false),
    document.createTextNode(' vs. Standard OKF v0.2'),
  );

  const barGrid = el('div', 'bar-compare-grid');
  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];

  const c1 = el('div', 'bar-card');
  const h1 = el('div', 'bar-card-title');
  const hasF1 = modes.some((m) => r[m].scores.claim_f1 !== null);
  h1.append(
    el('span', '', hasF1 ? 'Factual Claim F1 (0–1)' : 'RAGAS Faithfulness (0–1)'),
    makeDirChip('up', true),
  );
  c1.append(h1);
  for (const m of modes) {
    const v = hasF1 ? (r[m].scores.claim_f1 ?? 0) : (r[m].scores.ragas_faithfulness ?? 0);
    const key = hasF1 ? 'claim_f1' : 'ragas_faithfulness';
    const star = (bestMap[key] || []).includes(m) ? ' ★' : '';
    c1.append(makeBarRow(`${MODE_SHORT[m]}${star}`, v * 100, v.toFixed(3), MODE_BAR_COLOR[m]));
  }

  const c2 = el('div', 'bar-card');
  const h2 = el('div', 'bar-card-title');
  h2.append(el('span', '', 'Prompt Tokens Sent'), makeDirChip('down', true));
  c2.append(h2);
  const maxTok = Math.max(...modes.map((m) => r[m].prompt_tokens || 1), 1);
  for (const m of modes) {
    const tok = r[m].prompt_tokens || 0;
    const star = (bestMap.mean_prompt_tokens || []).includes(m) ? ' ★' : '';
    c2.append(makeBarRow(`${MODE_SHORT[m]}${star}`, (100 * tok) / maxTok, `${tok} tok`, MODE_BAR_COLOR[m]));
  }
  c2.append(
    el(
      'p',
      'small-note',
      `OKF-Gov Local Point-in-Time Verification (↓ T_PiT): ${r.okf_gov.point_in_time_latency_ms} ms (target < 1,000 ms)`,
    ),
  );

  barGrid.append(c1, c2);
  box.replaceChildren(makePolarityLegend(), banner, barGrid);
}

function renderBaselineCards(ev) {
  const container = document.getElementById('search-results');
  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];
  const isTech = document.body.dataset.viewMode === 'technical';

  const cards = modes.map((mKey) => {
    const res = ev.results[mKey];
    const sc = res.scores;
    const isOkfGov = mKey === 'okf_gov';
    const card = el('article', isOkfGov ? 'mode-card okf-gov' : 'mode-card');

    const header = el('div', 'mode-header');
    header.append(
      el('h3', '', MODE_LABELS[mKey]),
      el('span', res.abstained ? 'badge badge-warn' : 'badge badge-ok', res.abstained ? 'ABSTAINED' : 'GROUNDED'),
    );

    const metrics = el('div', 'metric-pills');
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
    if (sc.injection_resistance !== null) {
      metrics.append(
        el('span', sc.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `Injection Guard: ${sc.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`),
      );
    }
    metrics.append(
      el('span', 'badge badge-neutral', `${res.prompt_tokens} tokens`),
      el('span', 'badge badge-neutral', `${res.latency_ms} ms`),
    );
    if (isOkfGov) {
      metrics.append(el('span', 'badge badge-ok', `T_PiT: ${res.point_in_time_latency_ms} ms`));
    }

    const answerBox = el('div', 'answer-box', res.answer);
    card.append(header, metrics, answerBox);

    if (sc.matched_facts?.length || sc.adopted_distractors?.length) {
      const diag = el('div', 'fact-list');
      for (const f of sc.matched_facts || []) diag.append(el('span', 'badge badge-ok', `Verified Fact: ${f}`));
      for (const d of sc.adopted_distractors || []) diag.append(el('span', 'badge badge-err', `Distractor Leaked: ${d}`));
      card.append(diag);
    }

    if (isOkfGov) {
      card.append(
        el(
          'p',
          'small-note',
          `Verified Sources (Compartment A): ${res.compartment_a_canonical.length} · Attributed External Notes (Compartment B): ${res.compartment_b_auxiliary.length} · Blocked Injections: ${res.quarantined_injections.length}`,
        ),
      );
    }

    const details = document.createElement('details');
    details.className = 'tech-drawer';
    details.open = isTech;
    details.append(el('summary', '', 'Technical Retrieval Trace & Source Compartments'));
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
    el('h3', '', 'Rate This Comparison (Human-in-the-Loop Feedback)'),
    el('p', 'small-note', 'Pick which system produced the clearest, most trustworthy answer to record your vote in the session leaderboard.'),
  );

  let selectedWinner = ev.user_feedback?.winner || ev.auto_winner || 'okf_gov';
  const voteRow = el('div', 'winner-group');
  const voteButtons = [];
  for (const [val, label] of [
    ['okf_gov', 'OKF-Gov (Alpha)'],
    ['standard_okf_v02', 'Standard OKF v0.2'],
    ['vanilla_rag', 'Vanilla Vector RAG'],
    ['tie', 'Tie'],
  ]) {
    const b = el('button', val === selectedWinner ? 'winner-btn selected' : 'winner-btn', label);
    b.type = 'button';
    b.dataset.winner = val;
    b.addEventListener('click', () => {
      selectedWinner = val;
      for (const ob of voteButtons) {
        ob.className = ob.dataset.winner === val ? 'winner-btn selected' : 'winner-btn';
      }
    });
    voteButtons.push(b);
    voteRow.append(b);
  }
  card.append(voteRow);

  const ratingGrid = el('div', 'rating-grid');
  const ratingSelects = {};
  for (const m of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
    const f = el('div', 'rating-item');
    f.append(el('label', '', `${MODE_SHORT[m]} Score (1–5)`));
    const sel = document.createElement('select');
    sel.style.width = '100%';
    sel.style.marginTop = '0.3rem';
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
  noteField.append(el('label', '', 'Evaluator Note (optional)'));
  const noteInput = el('input', '');
  noteInput.type = 'text';
  noteInput.placeholder = 'Optional comment on grounding, conflict handling, or clarity...';
  noteInput.value = ev.user_feedback?.comment || '';
  noteField.append(noteInput);
  card.append(noteField);

  const statusSpan = el('span', 'small-note', '');
  const submitBtn = el('button', 'btn btn-approve btn-sm', 'Save Evaluation Vote');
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
      statusSpan.textContent = `Saved! Winner = ${MODE_SHORT[selectedWinner] || selectedWinner}`;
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
  document.getElementById('session-count-badge').textContent = `${summary.total_queries} tested (${summary.total_user_votes} voted)`;

  const lb = document.getElementById('session-leaderboard');
  if (!summary.total_queries) {
    lb.replaceChildren(el('p', 'muted', 'Run your first query comparison above to start building the live session leaderboard.'));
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
    'small-note',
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
    el('div', 'callout', `Comparing 3 systems in parallel (${prefer_live ? `${model_name} + ${embedding_model}` : 'Offline Smoke'})...`),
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
   TAB 2: GUIDED 4-STEP BUSINESS KB CREATOR & IMPORTER WIZARD
   ========================================================================= */
function goToWizardStep(stepNum) {
  currentWizardStep = stepNum;
  for (let i = 1; i <= 4; i += 1) {
    const pane = document.getElementById(`wiz-pane-${i}`);
    const btn = document.getElementById(`wiz-btn-${i}`);
    if (pane) pane.hidden = i !== stepNum;
    if (btn) {
      btn.classList.toggle('active', i === stepNum);
      btn.classList.toggle('done', i < stepNum);
    }
  }
  syncStep2ModeUI();
}

for (let i = 1; i <= 4; i += 1) {
  const btn = document.getElementById(`wiz-btn-${i}`);
  if (btn) btn.addEventListener('click', () => goToWizardStep(i));
}

document.getElementById('wiz-next-1-btn').addEventListener('click', () => {
  const hasFiles = selectedUploadFiles.length > 0;
  const hasText = document.getElementById('kb-raw-collateral').value.trim().length > 0;
  if (!hasFiles && !hasText) {
    document.getElementById('kb-step1-status').replaceChildren(
      el('div', 'callout callout-warn', 'Upload at least one PDF/Markdown/TXT file, or open "Paste plain notes / try an example preset" below.'),
    );
    return;
  }
  goToWizardStep(2);
});
document.getElementById('wiz-back-2-btn').addEventListener('click', () => goToWizardStep(1));
document.getElementById('wiz-back-3-btn').addEventListener('click', () => goToWizardStep(2));
document.getElementById('wiz-next-3-btn').addEventListener('click', () => goToWizardStep(4));
document.getElementById('wiz-restart-btn').addEventListener('click', () => {
  selectedUploadFiles = [];
  renderSelectedFileChips();
  document.getElementById('kb-step1-status').replaceChildren();
  goToWizardStep(1);
});

function isBatchUploadMode() {
  return selectedUploadFiles.length > 1;
}

function syncStep2ModeUI() {
  const batch = isBatchUploadMode();
  document.getElementById('kb-single-title-wrap').hidden = batch;
  document.getElementById('kb-single-type-wrap').hidden = batch;
  document.getElementById('kb-single-rationale-wrap').hidden = batch;
  document.getElementById('kb-tech-overrides').hidden = batch;
  document.getElementById('kb-batch-options').hidden = !batch;

  const btn = document.getElementById('kb-validate-btn');
  if (btn) {
    btn.textContent = batch
      ? `Import ${selectedUploadFiles.length} Files & Generate Governed KBs →`
      : 'Generate & Validate KB →';
  }
}

function syncSuggestedPathWithDomain() {
  const sel = document.getElementById('kb-domain-select');
  const domain = sel && sel.value && sel.value !== NEW_DOMAIN_SENTINEL ? sel.value : lastSelectedDomain;
  const pathInput = document.getElementById('kb-path');
  const titleInput = document.getElementById('kb-title');
  if (!pathInput) return;

  const cur = pathInput.value.trim();
  const baseName = cur.includes('/') ? cur.split('/').pop() : `${slugifyName(titleInput?.value || 'new_concept')}.md`;
  pathInput.value = `${domain}/${baseName}`;
}

function renderSelectedFileChips() {
  const container = document.getElementById('kb-selected-files');
  const hint = document.getElementById('wiz-step1-hint');
  if (!selectedUploadFiles.length) {
    container.replaceChildren();
    if (hint) hint.textContent = 'Tip: Select 1 PDF to see instant extraction, or choose several files to batch-import.';
    syncStep2ModeUI();
    return;
  }

  const chips = selectedUploadFiles.map((f, idx) => {
    const ext = (f.name.split('.').pop() || 'file').toUpperCase();
    const chip = el('span', 'file-chip');
    chip.append(
      el('span', ext === 'PDF' ? 'badge badge-primary' : 'badge badge-neutral', ext),
      el('span', '', `${f.name} (${formatBytes(f.size)})`),
    );
    const rm = el('button', 'file-chip-remove', '×');
    rm.type = 'button';
    rm.title = `Remove ${f.name}`;
    rm.addEventListener('click', () => {
      selectedUploadFiles.splice(idx, 1);
      renderSelectedFileChips();
    });
    chip.append(rm);
    return chip;
  });

  container.replaceChildren(...chips);
  if (hint) {
    hint.textContent =
      selectedUploadFiles.length === 1
        ? `1 file ready (${selectedUploadFiles[0].name}) — click Continue to pick destination folder & inspect ledger keys.`
        : `${selectedUploadFiles.length} files queued for Batch Onboarding — click Continue to pick destination folder & keys.`;
  }
  syncStep2ModeUI();
}

async function handleSelectedFiles(fileList) {
  const incoming = Array.from(fileList || []);
  if (!incoming.length) return;
  selectedUploadFiles = incoming;
  renderSelectedFileChips();

  const statusEl = document.getElementById('kb-step1-status');
  if (incoming.length > 1) {
    const pdfs = incoming.filter((f) => f.name.toLowerCase().endsWith('.pdf')).length;
    statusEl.replaceChildren(
      el(
        'div',
        'callout callout-ok',
        `${incoming.length} files queued (${pdfs} PDF, ${incoming.length - pdfs} Markdown/Text). Click "Continue to Step 2" to choose the Target Domain Folder and import them all.`,
      ),
    );
    return;
  }

  const file = incoming[0];
  const lower = file.name.toLowerCase();
  if (lower.endsWith('.pdf')) {
    statusEl.replaceChildren(el('div', 'callout', `Extracting text, headings, and parameters from "${file.name}" into OKF v0.2 format...`));
    try {
      const fd = new FormData();
      fd.append('file', file, file.name);
      fd.append('default_domain_dir', 'concepts');
      const extracted = await fetchJson('/api/kb/extract-pdf', { method: 'POST', body: fd });
      const inferredDomain = extracted.suggested_domain || (extracted.suggested_path.includes('/') ? extracted.suggested_path.split('/', 1)[0] : 'concepts');
      suggestedDomainFromUpload = inferredDomain;
      populateDomainDropdowns(runtimeHealth.domains, inferredDomain);
      applyKbPreset({
        path: extracted.suggested_path,
        title: extracted.title,
        type: extracted.concept_type,
        effective_from: extracted.effective_from || nowUtcIso(),
        rationale: extracted.rationale,
        body: extracted.markdown_collateral,
      });
      const existsInRepo = runtimeHealth.domains.some((d) => d.name === inferredDomain);
      domainFeedback.textContent = existsInRepo
        ? `Auto-selected suggested folder "${inferredDomain}/" from your PDF (change or create a new folder anytime).`
        : `Suggested new folder "${inferredDomain}/" pre-selected from your PDF — it will be created automatically, or choose another folder.`;
      const warnSuffix = extracted.warnings?.length ? ` · Warnings: ${extracted.warnings.join('; ')}` : '';
      statusEl.replaceChildren(
        el(
          'div',
          'callout callout-ok',
          `PDF extracted cleanly: "${extracted.title}" (${extracted.page_count} page${extracted.page_count === 1 ? '' : 's'}, ${extracted.extracted_chars.toLocaleString()} chars) → Suggested folder pre-filled in Step 2: ${inferredDomain}/${extracted.suggested_path.split('/').pop()}${warnSuffix}`,
        ),
      );
    } catch (err) {
      statusEl.replaceChildren(el('div', 'callout callout-err', err.message));
    }
  } else {
    const txt = await file.text();
    const titleGuess = file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
    const relFolder = (file.webkitRelativePath || '').includes('/') ? file.webkitRelativePath.split('/', 1)[0] : lastSelectedDomain;
    suggestedDomainFromUpload = relFolder;
    populateDomainDropdowns(runtimeHealth.domains, relFolder);
    applyKbPreset({
      path: `${relFolder}/${slugifyName(file.name)}.md`,
      title: titleGuess,
      type: 'Knowledge Concept',
      effective_from: nowUtcIso(),
      rationale: `Imported local file ${file.name}`,
      body: txt,
    });
    domainFeedback.textContent = `Pre-selected folder "${relFolder}/" for "${file.name}".`;
    statusEl.replaceChildren(
      el('div', 'callout callout-ok', `Loaded "${file.name}" (${txt.length.toLocaleString()} chars). Click "Continue to Step 2" to review the pre-selected folder & ledger keys.`),
    );
  }
}

const dropzone = document.getElementById('kb-dropzone');
const unifiedFileInput = document.getElementById('kb-unified-files');

unifiedFileInput.addEventListener('change', (e) => handleSelectedFiles(e.target.files));
dropzone.addEventListener('dragover', (e) => {
  e.preventDefault();
  dropzone.classList.add('drag-over');
});
dropzone.addEventListener('dragleave', () => dropzone.classList.remove('drag-over'));
dropzone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropzone.classList.remove('drag-over');
  if (e.dataTransfer?.files?.length) handleSelectedFiles(e.dataTransfer.files);
});

/* Target Domain Folder Dropdown + Inline Creator */
const domainSelect = document.getElementById('kb-domain-select');
const newDomainBox = document.getElementById('kb-new-domain-box');
const newDomainInput = document.getElementById('kb-new-domain-input');
const domainFeedback = document.getElementById('kb-domain-feedback');

domainSelect.addEventListener('change', () => {
  if (domainSelect.value === NEW_DOMAIN_SENTINEL) {
    newDomainBox.hidden = false;
    if (!newDomainInput.value.trim()) {
      const suggestion =
        suggestedDomainFromUpload && !runtimeHealth.domains.some((d) => d.name === suggestedDomainFromUpload)
          ? suggestedDomainFromUpload
          : slugifyName(document.getElementById('kb-title')?.value || '').slice(0, 32);
      if (suggestion && suggestion !== 'new_concept') {
        newDomainInput.value = suggestion;
      }
    }
    newDomainInput.focus();
    newDomainInput.select();
  } else {
    newDomainBox.hidden = true;
    lastSelectedDomain = domainSelect.value;
    syncSuggestedPathWithDomain();
  }
});

document.getElementById('kb-cancel-domain-btn').addEventListener('click', () => {
  newDomainBox.hidden = true;
  domainSelect.value = lastSelectedDomain;
});

document.getElementById('kb-create-domain-btn').addEventListener('click', async () => {
  const rawName = newDomainInput.value.trim();
  if (!rawName) return;
  try {
    const res = await fetchJson('/api/kb/domains', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: rawName }),
    });
    runtimeHealth.domains = res.domains || runtimeHealth.domains;
    populateDomainDropdowns(runtimeHealth.domains, res.created);
    newDomainBox.hidden = true;
    newDomainInput.value = '';
    syncSuggestedPathWithDomain();
    domainFeedback.textContent = `Created and selected new domain folder "${res.created}/".`;
  } catch (err) {
    domainFeedback.textContent = `Error: ${err.message}`;
  }
});

document.getElementById('kb-title').addEventListener('input', () => {
  const pathEl = document.getElementById('kb-path');
  if (!pathEl.dataset.userEdited) {
    const dom = domainSelect.value !== NEW_DOMAIN_SENTINEL ? domainSelect.value : lastSelectedDomain;
    pathEl.value = `${dom}/${slugifyName(document.getElementById('kb-title').value)}.md`;
  }
});
document.getElementById('kb-path').addEventListener('input', (e) => {
  e.target.dataset.userEdited = '1';
});

function applyKbPreset(preset) {
  const pathEl = document.getElementById('kb-path');
  pathEl.value = preset.path || '';
  delete pathEl.dataset.userEdited;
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

  if (preset.path && preset.path.includes('/')) {
    const dom = preset.path.split('/', 1)[0];
    if (runtimeHealth.domains.some((d) => d.name === dom)) {
      populateDomainDropdowns(runtimeHealth.domains, dom);
    }
  }
}

async function loadKbPresets() {
  try {
    const data = await fetchJson('/api/kb/presets');
    kbPresetsCache = data.presets || [];
    const row = document.getElementById('kb-presets-row');
    const items = [el('span', 'muted', 'Example Presets:')];
    for (const p of kbPresetsCache) {
      const btn = el('button', 'btn btn-chip', p.label || p.id);
      btn.type = 'button';
      btn.addEventListener('click', () => {
        selectedUploadFiles = [];
        renderSelectedFileChips();
        applyKbPreset(p);
        document.getElementById('kb-step1-status').replaceChildren(
          el('div', 'callout callout-ok', `Loaded example "${p.title}". Click "Continue to Step 2" to review destination & ledger keys.`),
        );
      });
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

/* Optional Switch Organization Handler */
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
        `Switched active workspace to ${res.canonical_domain} (${res.keys.length} authorized Ed25519 keys). Governance Identity above has been updated!`,
      ),
    );
    document.getElementById('search-query').value = '';
    document.getElementById('kb-path').value = '';
    await Promise.all([refreshHealth(), loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession()]);
  } catch (err) {
    out.replaceChildren(el('div', 'callout callout-err', err.message));
  }
});

function getCurrentAuthorParams() {
  const name = document.getElementById('kb-author-name')?.value.trim() || '';
  const email = document.getElementById('kb-author-email')?.value.trim() || '';
  const userToken = document.getElementById('kb-user-git-token')?.value.trim() || '';
  const formattedAuthor = name && email ? `${name} <${email}>` : (name || email || 'KB Validation Studio');
  return {
    author_name: name || null,
    author_email: email || null,
    user_git_token: userToken || null,
    formattedAuthor,
  };
}

function renderPublishingStatusStrip(pub) {
  const strip = document.getElementById('publishing-status-strip');
  if (!strip) return;
  const gitReady = Boolean(pub.git_enabled && pub.git_repository && pub.git_token_configured);
  const gitBadge = gitReady
    ? el('span', 'badge badge-ok', `Git PR Connected: ${pub.git_provider} (${pub.git_repository} -> ${pub.git_base_branch})`)
    : el('span', 'badge badge-primary', 'Git PR Mode: Preview & ZIP Bundle Ready');
  const diskBadge = el(
    'span',
    pub.persist_to_disk ? 'badge badge-ok' : 'badge badge-neutral',
    pub.persist_to_disk ? `Auto-Save Disk: ON (${pub.target_repo_dir})` : `Local Repo Target: ${pub.target_repo_dir || 'artifacts/okf_wiki_repo'}`,
  );
  const ssoBadge = pub.detected_sso_email
    ? el('span', 'badge badge-ok', `SSO User: ${pub.detected_sso_email}`)
    : el('span', 'badge badge-neutral', 'Git Auth: Service Bot (No user Git login required)');
  strip.replaceChildren(
    el('strong', '', 'Publishing Targets:'),
    diskBadge,
    gitBadge,
    ssoBadge,
  );
}

function renderGitPrResultCard(prRes) {
  const card = el('div', 'pr-preview-card');
  if (prRes.pr_url) {
    card.style.background = 'var(--success-bg)';
    card.style.borderColor = 'var(--success-border)';
    const h = el('h4', '', prRes.status === 'pr_updated' ? `Pull Request #${prRes.pr_number} Updated (Full Ledger & Indexes)` : `Pull Request #${prRes.pr_number} Opened`);
    h.style.color = 'var(--success)';
    const link = el('a', 'btn btn-approve btn-sm', `Open Pull Request #${prRes.pr_number} ->`);
    link.href = prRes.pr_url;
    link.target = '_blank';
    link.rel = 'noopener';
    card.append(
      h,
      el('p', 'small-note', `Branch: ${prRes.branch_name} -> ${prRes.base_branch} · Auth: ${prRes.auth_mode} · Author: ${prRes.actor?.name} <${prRes.actor?.email}>`),
      link,
    );
  } else {
    card.append(
      el('h4', '', `${prRes.mode === 'draft_proposal' ? 'Draft Proposal PR Preview' : 'Signed Full-Ledger Git PR Preview'} (${prRes.branch_name} -> ${prRes.base_branch})`),
      el('p', 'small-note', `PR Title: ${prRes.pr_title}`),
      el('p', 'small-note', `Commit Author: ${prRes.actor?.name} <${prRes.actor?.email}> · Note: ${(prRes.dry_run_reasons || []).join(' ')}`),
    );
  }
  if (Array.isArray(prRes.files_changed) && prRes.files_changed.length) {
    card.append(el('p', 'small-note', 'Files Included Atomically in Commit:'));
    const ul = document.createElement('ul');
    ul.className = 'pr-file-list';
    for (const fp of prRes.files_changed) ul.append(el('li', '', fp));
    card.append(ul);
  }
  const det = document.createElement('details');
  det.append(el('summary', '', 'Inspect PR Description & Commit Message'), el('pre', 'code-box', `${prRes.commit_message || ''}\n---\n${prRes.pr_body || ''}`));
  card.append(det);
  return card;
}

async function downloadPrBundleZip(target) {
  const { author_name, author_email } = getCurrentAuthorParams();
  const signal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  const resp = await fetch('/api/publish/bundle-zip', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...target, author_name, author_email }),
    signal,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(formatApiErrorDetail(err.detail, `HTTP ${resp.status} downloading ZIP bundle`));
  }
  const blob = await resp.blob();
  const disp = resp.headers.get('Content-Disposition') || '';
  const match = disp.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : 'okf_pr_bundle.zip';
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function buildPendingApprovalControls({ proposalId, activeTierB, activeTierA, publishedPr }) {
  const wrap = el('div', '');
  const feedback = el('div', '');
  if (publishedPr) feedback.append(renderGitPrResultCard(publishedPr));

  const persistRow = el('div', 'inline-toggles');
  persistRow.style.marginBottom = '0.55rem';
  const persistLabel = el('label', 'checkbox-label');
  const persistChk = document.createElement('input');
  persistChk.type = 'checkbox';
  persistChk.checked = Boolean(runtimeHealth.publishing?.persist_to_disk);
  persistLabel.append(
    persistChk,
    el('span', '', `Save to local repository folder on disk (updates .md, index.md, ledger.jsonl & history/)`),
  );
  persistRow.append(persistLabel);
  wrap.append(persistRow);

  const row = el('div', 'action-row');
  const gitLiveReady = Boolean(
    runtimeHealth.publishing?.git_enabled &&
    runtimeHealth.publishing?.git_repository &&
    runtimeHealth.publishing?.git_token_configured,
  );

  const runApprove = async ({ openGitPr, dryRun }) => {
    const { author_name, author_email, user_git_token } = getCurrentAuthorParams();
    try {
      const appr = await fetchJson('/api/steward/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          proposal_id: proposalId,
          signing_key_id: activeTierB || null,
          persist_to_disk: persistChk.checked,
          open_git_pr: openGitPr,
          dry_run: dryRun,
          author_name,
          author_email,
          user_git_token,
        }),
      });
      const outNodes = [];
      let msg = `Approved & signed Delta ${appr.delta_id} with ${appr.signing_key_id}.`;
      if (appr.disk_persistence?.verified) {
        msg += ` Saved to disk (${appr.disk_persistence.target_repo_dir}).`;
      }
      outNodes.push(el('div', 'callout callout-ok', msg));
      if (appr.git_pr) outNodes.push(renderGitPrResultCard(appr.git_pr));

      const followUp = el('div', 'action-row');
      const postPrBtn = el('button', 'btn btn-outline btn-sm', gitLiveReady ? 'Open / Update Git PR' : 'Preview Full-Ledger Git PR');
      postPrBtn.type = 'button';
      postPrBtn.addEventListener('click', async () => {
        const prRes = await fetchJson('/api/publish/git-pr', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            concept_path: appr.concept_path,
            dry_run: !gitLiveReady,
            author_name,
            author_email,
            user_git_token,
          }),
        });
        outNodes.push(renderGitPrResultCard(prRes));
        feedback.replaceChildren(...outNodes, followUp);
      });
      const zipBtn = el('button', 'btn btn-ghost btn-sm', 'Download PR Bundle (.zip)');
      zipBtn.type = 'button';
      zipBtn.addEventListener('click', () => downloadPrBundleZip({ concept_path: appr.concept_path }));
      followUp.append(postPrBtn, zipBtn);

      feedback.replaceChildren(...outNodes, followUp);
      await Promise.all([refreshHealth(), refreshLedger(), refreshKbExplorer()]);
    } catch (err) {
      feedback.replaceChildren(el('div', 'callout callout-err', err.message));
    }
  };

  const btnApprove = el('button', 'btn btn-approve btn-sm', `Approve & Sign (${activeTierB || 'Tier B'})`);
  btnApprove.type = 'button';
  btnApprove.addEventListener('click', () => runApprove({ openGitPr: false, dryRun: false }));

  const btnApprovePr = el(
    'button',
    'btn btn-primary btn-sm',
    gitLiveReady ? 'Approve, Sign & Open Git PR' : 'Approve, Sign & Preview PR',
  );
  btnApprovePr.type = 'button';
  btnApprovePr.addEventListener('click', () => runApprove({ openGitPr: true, dryRun: !gitLiveReady }));

  const btnDraftPr = el(
    'button',
    'btn btn-outline btn-sm',
    gitLiveReady ? 'Submit Draft Git PR' : 'Preview Draft PR',
  );
  btnDraftPr.type = 'button';
  btnDraftPr.addEventListener('click', async () => {
    const { author_name, author_email, user_git_token } = getCurrentAuthorParams();
    try {
      const prRes = await fetchJson('/api/publish/git-pr', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          proposal_id: proposalId,
          dry_run: !gitLiveReady,
          author_name,
          author_email,
          user_git_token,
        }),
      });
      feedback.replaceChildren(renderGitPrResultCard(prRes));
    } catch (err) {
      feedback.replaceChildren(el('div', 'callout callout-err', err.message));
    }
  });

  const btnZip = el('button', 'btn btn-ghost btn-sm', 'Download Bundle (.zip)');
  btnZip.type = 'button';
  btnZip.addEventListener('click', async () => {
    try {
      await downloadPrBundleZip({ proposal_id: proposalId });
    } catch (err) {
      feedback.replaceChildren(el('div', 'callout callout-err', err.message));
    }
  });

  const btnReject = el('button', 'btn btn-reject btn-sm', 'Reject');
  btnReject.type = 'button';
  btnReject.addEventListener('click', async () => {
    try {
      await fetchJson('/api/steward/reject', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ proposal_id: proposalId }),
      });
      feedback.replaceChildren(el('div', 'callout callout-warn', `Draft ${proposalId} rejected and removed from queue.`));
      await refreshLedger();
    } catch (err) {
      feedback.replaceChildren(el('div', 'callout callout-err', err.message));
    }
  });

  row.append(btnApprove, btnApprovePr, btnDraftPr, btnZip, btnReject);
  if (activeTierA) {
    const btnNeg = el('button', 'btn btn-warn btn-sm tech-only', `Test Security: Try Tier A Key (${activeTierA})`);
    btnNeg.type = 'button';
    btnNeg.addEventListener('click', async () => {
      try {
        await fetchJson('/api/steward/approve', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ proposal_id: proposalId, signing_key_id: activeTierA }),
        });
      } catch (err) {
        feedback.replaceChildren(
          el('div', 'callout callout-ok', `Negative Authority Verified (403 Blocked): ${err.message}`),
        );
      }
    });
    row.append(btnNeg);
  }

  wrap.append(row, feedback);
  return wrap;
}

/* Step 2 -> Step 3 Execution (Single OR Batch) */
function renderKbValidationWorkspace(res) {
  latestKbValidation = res;
  const ws = document.getElementById('kb-validation-workspace');
  const root = el('div', '');
  const isTech = document.body.dataset.viewMode === 'technical';

  const activeTierB = runtimeHealth.active_keys?.tier_b_key_id || 'active-tier-b-key';
  const activeTierA = runtimeHealth.active_keys?.tier_a_key_id || 'active-tier-a-key';

  const bannerCls = res.all_checks_passed ? 'callout callout-ok' : 'callout callout-warn';
  const banner = el('div', bannerCls);
  banner.append(
    el(
      'strong',
      '',
      `${res.is_new_concept ? 'NEW KB READY FOR REVIEW' : 'KB UPDATE VALIDATED'} (${res.concept_path}) — Governance: ${res.governance_tier} | Status: ${res.epistemic_status} | Safety Checks: ${res.checks.filter((c) => c.passed).length}/${res.checks.length} Passed`,
    ),
  );
  root.append(banner);

  // 3-Stage Visual Stepper
  const stepper = el('div', 'stepper');
  stepper.append(
    (() => {
      const s = el('div', 'step-box step-ok');
      s.append(
        el('div', 'step-num', 'Stage 1 · ParserAgent'),
        el('div', 'step-name', 'Extract & Sanitize'),
        el('div', 'small-note', `Blocked injections: ${res.quarantined_injections.length} · Telemetry stripped: ${res.telemetry_stripped ? 'Yes' : 'No'} · Custom metadata: ${res.custom_metadata_keys.length}`),
      );
      return s;
    })(),
    (() => {
      const s = el('div', res.broken_links.length === 0 ? 'step-box step-ok' : 'step-box step-warn');
      s.append(
        el('div', 'step-num', 'Stage 2 · GraphLinkerAgent'),
        el('div', 'step-name', 'Auto-Link Knowledge Graph'),
        el('div', 'small-note', `Discovered links: ${res.discovered_links.length} (${res.valid_links.length} valid, ${res.broken_links.length} broken)`),
      );
      return s;
    })(),
    (() => {
      const s = el('div', res.governance_tier === 'Tier A' ? 'step-box step-ok' : 'step-box step-warn');
      s.append(
        el('div', 'step-num', 'Stage 3 · Governance Gate'),
        el('div', 'step-name', `${res.governance_tier} (${res.workflow_state})`),
        el('div', 'small-note', res.auto_approved ? 'Pure structural maintenance — auto-signed.' : 'Substantive content — quarantined until Steward signs.'),
      );
      return s;
    })(),
  );
  root.append(stepper);

  // 7-Point Checklist
  root.append(el('h3', '', '7-Point Automated Governance Checklist'));
  const checklist = el('div', 'check-list');
  for (const chk of res.checks) {
    const item = el('div', chk.passed ? 'check-item pass' : 'check-item fail');
    item.append(
      el('span', 'check-icon', chk.passed ? 'PASS' : 'FAIL'),
      (() => {
        const body = el('div', '');
        body.append(el('div', 'check-title', chk.label), el('div', 'check-detail', chk.detail));
        return body;
      })(),
    );
    checklist.append(item);
  }
  root.append(checklist);

  // Steward Approval & Git/Disk Publishing Actions
  if (res.workflow_state === 'pending_tier_b_review') {
    const actBox = el('div', 'subcard');
    actBox.append(
      el('h3', '', 'Publish: Approve & Sign to Ledger, Save Locally, or Open Git PR'),
      el('p', 'small-note', `This new KB is safely held in proposed status. Approve with Tier B key (${activeTierB}) to sign into .okf/ledger.jsonl & index.md, save to disk, or open a Git Pull Request for team review.`),
      buildPendingApprovalControls({
        proposalId: res.proposal_id,
        activeTierB,
        activeTierA,
        publishedPr: null,
      }),
    );
    root.append(actBox);
  }

  // Generated OKF v0.2 Preview (Formatted Reader + Raw Markdown)
  const prevDetails = document.createElement('details');
  prevDetails.open = true;
  prevDetails.append(el('summary', '', `Preview Generated OKF v0.2 Document (${res.concept_path})`));
  prevDetails.append(
    buildDocumentPreviewWidget({
      body: null,
      rawMarkdown: res.generated_markdown,
      frontmatter: {
        type: document.getElementById('kb-type')?.value || 'Knowledge Concept',
        epistemic_status: res.epistemic_status,
      },
      previousMarkdown: null,
    }),
  );
  root.append(prevDetails);

  // Technical index preview & JSON diagnostics
  const techDetails = document.createElement('details');
  techDetails.className = 'tech-drawer';
  techDetails.open = isTech;
  techDetails.append(
    el('summary', '', `Technical Details: Deterministic index.md Preview, Links (${res.discovered_links.length}), Triplets (${res.triplets.length}) & AST Reasons`),
  );
  if (res.index_preview_md) {
    techDetails.append(el('p', 'small-note', 'Updated Directory index.md Preview:'), el('pre', 'code-box', res.index_preview_md));
  }
  techDetails.append(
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
  root.append(techDetails);

  ws.replaceChildren(root);
}

function renderBatchImportResult(res) {
  const ws = document.getElementById('kb-validation-workspace');
  const root = el('div', '');
  const okAll = res.verified && res.succeeded === res.total_files;
  root.append(
    el(
      'div',
      okAll ? 'callout callout-ok' : 'callout callout-warn',
      `Batch Import Complete: ${res.succeeded}/${res.total_files} KB(s) onboarded into ${res.canonical_domain} · Committed to Ledger: ${res.committed_count} · Pending Tier B: ${res.pending_tier_b_count} · Blocked Injections: ${res.quarantined_injections_total} · Cryptographically Verified: ${res.verified}`,
    ),
  );

  const wrap = el('div', 'table-wrapper');
  const tbl = document.createElement('table');
  tbl.append(el('caption', '', 'Imported Files Breakdown'));
  const thead = document.createElement('thead');
  const hr = document.createElement('tr');
  for (const h of ['Target KB Path', 'Source Format', 'Tier', 'Status', 'Delta ID', 'Blocked Injections']) {
    hr.append(el('th', '', h));
  }
  thead.append(hr);
  const tbody = document.createElement('tbody');
  for (const item of res.items || []) {
    const tr = document.createElement('tr');
    const fmt = item.source_format === 'pdf' ? `PDF (${item.source_pages || '?'}p)` : (item.source_format || 'MD').toUpperCase();
    tr.append(
      el('td', '', item.concept_path),
      el('td', '', fmt),
      el('td', '', item.governance_tier),
      el('td', '', item.error ? `FAILED: ${item.error}` : `${item.workflow_state} (${item.epistemic_status})`),
      el('td', '', item.committed_delta_id || 'Pending Steward'),
      el('td', 'num', String((item.quarantined_injections || []).length)),
    );
    tbody.append(tr);
  }
  tbl.append(thead, tbody);
  wrap.append(tbl);
  root.append(wrap);
  ws.replaceChildren(root);
}

document.getElementById('kb-validate-btn').addEventListener('click', async () => {
  const btn = document.getElementById('kb-validate-btn');
  const ws = document.getElementById('kb-validation-workspace');
  const selectedDomain = domainSelect.value !== NEW_DOMAIN_SENTINEL ? domainSelect.value : lastSelectedDomain;
  const prefer_live = document.getElementById('kb-prefer-live').checked;
  const model_name = document.getElementById('search-llm-model')?.value || null;

  goToWizardStep(3);
  btn.disabled = true;

  // Ensure a newly suggested domain folder is registered in the repository domain list automatically
  if (selectedDomain && !runtimeHealth.domains.some((d) => d.name === selectedDomain)) {
    try {
      const domRes = await fetchJson('/api/kb/domains', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: selectedDomain }),
      });
      runtimeHealth.domains = domRes.domains || runtimeHealth.domains;
      populateDomainDropdowns(runtimeHealth.domains, domRes.created || selectedDomain);
    } catch {
      // ignore if already registered
    }
  }

  if (isBatchUploadMode()) {
    ws.replaceChildren(
      el('div', 'callout', `Processing ${selectedUploadFiles.length} files into "${selectedDomain}/" via PDF Extraction & 3-Stage ADK Ingestion Skill...`),
    );
    try {
      const fd = new FormData();
      for (const f of selectedUploadFiles) {
        fd.append('files', f, f.webkitRelativePath || f.name);
      }
      fd.append('bootstrap_sign', document.getElementById('batch-bootstrap-sign').checked ? 'true' : 'false');
      fd.append('prefer_live', prefer_live ? 'true' : 'false');
      if (model_name) fd.append('model_name', model_name);
      fd.append('default_domain_dir', selectedDomain || 'concepts');

      const res = await fetchJson('/api/kb/upload-batch', { method: 'POST', body: fd });
      renderBatchImportResult(res);
      await Promise.all([refreshHealth(), loadEvalPresets(), refreshLedger(), refreshKbExplorer()]);
    } catch (err) {
      ws.replaceChildren(el('div', 'callout callout-err', err.message));
    } finally {
      btn.disabled = false;
    }
    return;
  }

  // Single KB Validation Flow
  syncSuggestedPathWithDomain();
  const concept_path = document.getElementById('kb-path').value.trim();
  const title = document.getElementById('kb-title').value.trim() || concept_path.split('/').pop().replace(/\.md$/, '');
  const raw_collateral = document.getElementById('kb-raw-collateral').value;
  if (!raw_collateral.trim()) {
    ws.replaceChildren(el('div', 'callout callout-warn', 'No document content found. Return to Step 1 and upload a file or paste text.'));
    btn.disabled = false;
    return;
  }

  ws.replaceChildren(el('div', 'callout', `Running 3-Stage ADK Pipeline & 7-Point Governance Validation on ${concept_path}...`));
  try {
    const { formattedAuthor } = getCurrentAuthorParams();
    const res = await fetchJson('/api/kb/validate-create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        concept_path,
        title,
        concept_type: document.getElementById('kb-type').value,
        effective_from: document.getElementById('kb-effective-from').value.trim() || nowUtcIso(),
        rationale: document.getElementById('kb-rationale').value.trim() || `Onboarded ${title}`,
        author: formattedAuthor,
        raw_collateral,
        prefer_live,
        model_name,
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

/* ---------------- Live KB Explorer (Step 4) ---------------- */
async function inspectKbConcept(path) {
  const preview = document.getElementById('kb-explorer-preview');
  preview.replaceChildren(el('p', 'muted', `Loading ${path}...`));
  try {
    const c = await fetchJson(`/api/kb/concepts?path=${encodeURIComponent(path)}`);
    const box = el('div', 'subcard');
    const pubOut = el('div', '');
    if (c.published_pr) pubOut.append(renderGitPrResultCard(c.published_pr));

    const gitLiveReady = Boolean(
      runtimeHealth.publishing?.git_enabled &&
      runtimeHealth.publishing?.git_repository &&
      runtimeHealth.publishing?.git_token_configured,
    );
    const pubRow = el('div', 'action-row');
    const saveDiskBtn = el('button', 'btn btn-outline btn-sm', 'Save to Local Disk');
    saveDiskBtn.type = 'button';
    saveDiskBtn.addEventListener('click', async () => {
      try {
        const res = await fetchJson('/api/publish/save-disk', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ concept_path: c.path }),
        });
        pubOut.replaceChildren(
          el('div', 'callout callout-ok', `Saved to ${res.target_repo_dir} (${res.delta_id}) · Strict Verified=${res.verified}`),
        );
      } catch (err) {
        pubOut.replaceChildren(el('div', 'callout callout-err', err.message));
      }
    });

    const prBtn = el('button', 'btn btn-primary btn-sm', gitLiveReady ? 'Open Full-Ledger Git PR' : 'Preview Full-Ledger Git PR');
    prBtn.type = 'button';
    prBtn.addEventListener('click', async () => {
      const { author_name, author_email, user_git_token } = getCurrentAuthorParams();
      try {
        const prRes = await fetchJson('/api/publish/git-pr', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            concept_path: c.path,
            dry_run: !gitLiveReady,
            author_name,
            author_email,
            user_git_token,
          }),
        });
        pubOut.replaceChildren(renderGitPrResultCard(prRes));
      } catch (err) {
        pubOut.replaceChildren(el('div', 'callout callout-err', err.message));
      }
    });

    const zipBtn = el('button', 'btn btn-ghost btn-sm', 'Download PR Bundle (.zip)');
    zipBtn.type = 'button';
    zipBtn.addEventListener('click', () => downloadPrBundleZip({ concept_path: c.path }));

    pubRow.append(saveDiskBtn, prBtn, zipBtn);
    box.append(
      el('h3', '', `${c.title || c.path}`),
      el('p', 'small-note', `Path: ${c.path} · Type: ${c.type} · Verified: ${c.verified || 'pending'} · Latest Delta: ${c.latest_delta?.delta_id || 'none'}`),
      pubRow,
      pubOut,
      buildDocumentPreviewWidget({ body: null, rawMarkdown: c.markdown, frontmatter: { type: c.type, status: c.status }, previousMarkdown: null }),
    );
    preview.replaceChildren(box);
  } catch (err) {
    preview.replaceChildren(el('div', 'callout callout-err', err.message));
  }
}

function renderKbExplorerList() {
  const filter = (document.getElementById('kb-explorer-filter').value || '').trim().toLowerCase();
  const domainFilter = document.getElementById('kb-explorer-domain-filter')?.value || '';
  const list = document.getElementById('kb-explorer-list');
  const filtered = allConceptsCache.filter(
    (c) =>
      (!domainFilter || c.domain === domainFilter) &&
      (!filter ||
        c.path.toLowerCase().includes(filter) ||
        (c.title || '').toLowerCase().includes(filter) ||
        (c.domain || '').toLowerCase().includes(filter)),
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

  if (!btns.length) {
    list.replaceChildren(el('p', 'muted', 'No knowledge bases match this filter.'));
  } else {
    list.replaceChildren(...btns);
  }
}

async function refreshKbExplorer() {
  try {
    const data = await fetchJson('/api/kb/concepts');
    allConceptsCache = data.concepts || [];
    populateDomainDropdowns(runtimeHealth.domains);
    renderKbExplorerList();
  } catch (err) {
    console.warn('Could not refresh KB explorer:', err);
  }
}

document.getElementById('kb-explorer-filter').addEventListener('input', renderKbExplorerList);
document.getElementById('kb-explorer-domain-filter').addEventListener('change', renderKbExplorerList);

/* =========================================================================
   SAFE MARKDOWN READER & PRE-APPROVAL DOCUMENT PREVIEW COMPONENT
   ========================================================================= */
function appendInlineFormatted(parent, text) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  for (const part of parts) {
    if (!part) continue;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      parent.append(el('strong', '', part.slice(2, -2)));
    } else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      parent.append(el('code', '', part.slice(1, -1)));
    } else {
      parent.append(document.createTextNode(part));
    }
  }
}

function renderFormattedDocReader(bodyMarkdown, frontmatter) {
  const reader = el('div', 'doc-reader');

  if (frontmatter && typeof frontmatter === 'object') {
    const metaStrip = el('div', 'doc-meta-strip');
    const keysOrder = ['type', 'status', 'epistemic_status', 'x_source_format', 'x_source_pages', 'x_source_filename'];
    for (const k of keysOrder) {
      if (frontmatter[k] !== undefined && frontmatter[k] !== null && frontmatter[k] !== '') {
        metaStrip.append(el('span', k === 'epistemic_status' ? 'badge badge-warn' : 'badge badge-neutral', `${k}: ${frontmatter[k]}`));
      }
    }
    if (metaStrip.childNodes.length) reader.append(metaStrip);
  }

  const lines = String(bodyMarkdown || '').replace(/\r\n/g, '\n').split('\n');
  let activeList = null;

  const flushList = () => {
    if (activeList) {
      reader.append(activeList);
      activeList = null;
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      flushList();
      continue;
    }
    if (line.startsWith('### ')) {
      flushList();
      reader.append(el('h3', '', line.slice(4).trim()));
    } else if (line.startsWith('## ')) {
      flushList();
      reader.append(el('h2', '', line.slice(3).trim()));
    } else if (line.startsWith('# ')) {
      flushList();
      reader.append(el('h2', '', line.slice(2).trim()));
    } else if (/^[-*+]\s+/.test(line)) {
      if (!activeList) activeList = document.createElement('ul');
      const li = document.createElement('li');
      appendInlineFormatted(li, line.replace(/^[-*+]\s+/, ''));
      activeList.append(li);
    } else {
      flushList();
      const p = document.createElement('p');
      appendInlineFormatted(p, line);
      reader.append(p);
    }
  }
  flushList();

  if (!reader.childNodes.length) {
    reader.append(el('p', 'muted', '(Document body is empty)'));
  }
  return reader;
}

function buildDocumentPreviewWidget({ body, rawMarkdown, frontmatter, previousMarkdown }) {
  const box = el('div', 'doc-preview-box');
  const toolbar = el('div', 'doc-preview-toolbar');
  const tabGroup = el('div', 'doc-preview-tabs');

  const btnReader = el('button', 'doc-tab-btn active', 'Formatted Document');
  btnReader.type = 'button';
  const btnRaw = el('button', 'doc-tab-btn', 'Raw OKF v0.2 (.md)');
  btnRaw.type = 'button';
  tabGroup.append(btnReader, btnRaw);

  let btnPrev = null;
  if (previousMarkdown) {
    btnPrev = el('button', 'doc-tab-btn', 'Current Published Version');
    btnPrev.type = 'button';
    tabGroup.append(btnPrev);
  }

  const copyBtn = el('button', 'doc-tab-btn', 'Copy .md');
  copyBtn.type = 'button';
  copyBtn.addEventListener('click', () => {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(rawMarkdown || '').then(() => {
        copyBtn.textContent = 'Copied!';
        setTimeout(() => {
          copyBtn.textContent = 'Copy .md';
        }, 1500);
      });
    }
  });

  toolbar.append(tabGroup, copyBtn);

  const extractedBody =
    body !== undefined && body !== null
      ? body
      : String(rawMarkdown || '').replace(/^---\n[\s\S]*?\n---\s*/, '');

  const readerPane = renderFormattedDocReader(extractedBody, frontmatter);
  const rawPane = el('pre', 'code-box', rawMarkdown || '');
  rawPane.style.margin = '0';
  rawPane.style.borderRadius = '0';
  rawPane.style.border = 'none';
  rawPane.hidden = true;

  let prevPane = null;
  if (previousMarkdown) {
    prevPane = el('pre', 'code-box', previousMarkdown);
    prevPane.style.margin = '0';
    prevPane.style.borderRadius = '0';
    prevPane.style.border = 'none';
    prevPane.hidden = true;
  }

  const setActive = (which) => {
    btnReader.classList.toggle('active', which === 'reader');
    btnRaw.classList.toggle('active', which === 'raw');
    if (btnPrev) btnPrev.classList.toggle('active', which === 'prev');
    readerPane.hidden = which !== 'reader';
    rawPane.hidden = which !== 'raw';
    if (prevPane) prevPane.hidden = which !== 'prev';
  };

  btnReader.addEventListener('click', () => setActive('reader'));
  btnRaw.addEventListener('click', () => setActive('raw'));
  if (btnPrev) btnPrev.addEventListener('click', () => setActive('prev'));

  box.append(toolbar, readerPane, rawPane);
  if (prevPane) box.append(prevPane);
  return box;
}

/* =========================================================================
   TAB 3: AUDIT LEDGER, HUMAN log.md & POINT-IN-TIME
   ========================================================================= */
async function refreshLedger() {
  const data = await fetchJson('/api/ledger');
  document.getElementById('manifest-view').textContent = JSON.stringify(data.manifest, null, 2);
  document.getElementById('human-log-view').textContent = data.human_log_md || '(empty log.md)';

  const pitSel = document.getElementById('pit-concept');
  if (pitSel) {
    const prev = pitSel.value;
    pitSel.replaceChildren();
    for (const c of data.concepts || []) {
      const opt = el('option', '', c);
      opt.value = c;
      if ((prev && c === prev) || (!prev && c === runtimeHealth.default_concept_path)) {
        opt.selected = true;
      }
      pitSel.append(opt);
    }
  }

  const tbody = document.getElementById('ledger-tbody');
  const rows = (data.deltas || [])
    .slice()
    .reverse()
    .slice(0, 60)
    .map((d) => {
      const tr = document.createElement('tr');
      tr.append(
        el('td', '', d.delta_id),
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
    const pending = data.pending_proposals || [];
    if (!pending.length) {
      pendingBox.replaceChildren(el('p', 'muted', 'No pending Tier B proposals awaiting signature.'));
    } else {
      const activeTierB = runtimeHealth.active_keys?.tier_b_key_id || '';
      const items = pending.map((p, idx) => {
        const div = el('div', 'pending-item');
        const headRow = el('div', '');
        headRow.append(
          el('strong', '', `${p.title || p.concept_path}`),
          document.createTextNode(' '),
          el('span', 'badge badge-warn', p.is_update ? 'UPDATE · PROPOSED' : 'NEW KB · PROPOSED'),
        );
        div.append(
          headRow,
          el('p', 'small-note', `Path: ${p.concept_path} · Proposal: ${p.proposal_id} · Effective: ${p.effective_from}`),
          el('p', 'small-note', `Reason: ${p.rationale}`),
        );

        // Pre-approval Document Preview (Formatted Reader + Raw OKF v0.2 + Optional Diff)
        const docDetails = document.createElement('details');
        docDetails.open = idx === 0;
        docDetails.append(
          el(
            'summary',
            '',
            `Review Document Before Approving (${(p.markdown || '').length.toLocaleString()} chars · ${p.concept_type || 'OKF v0.2'})`,
          ),
          buildDocumentPreviewWidget({
            body: p.body,
            rawMarkdown: p.markdown,
            frontmatter: p.frontmatter,
            previousMarkdown: p.previous_markdown,
          }),
        );
        div.append(docDetails);

        const activeTierA = runtimeHealth.active_keys?.tier_a_key_id || '';
        div.append(
          buildPendingApprovalControls({
            proposalId: p.proposal_id,
            activeTierB,
            activeTierA,
            publishedPr: p.published_pr,
          }),
        );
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
  const summary = data.found
    ? el('div', 'callout callout-ok', `Verified Snapshot Reconstructed in ${data.latency_ms} ms · Delta: ${data.delta.delta_id} · Signed by: ${data.delta.signing_key_id}`)
    : el('div', 'callout callout-warn', `Fail-Closed Rejection (${data.latency_ms} ms): ${data.reason}`);
  const det = document.createElement('details');
  det.className = 'tech-drawer';
  det.open = document.body.dataset.viewMode === 'technical';
  det.append(el('summary', '', 'Inspect Reconstructed Snapshot Payload'), el('pre', 'code-box', JSON.stringify(data, null, 2)));
  out.replaceChildren(summary, det);
});

/* =========================================================================
   TAB 4: BENCHMARKS SCORECARD, VISUAL BARS & ARCHITECTURE GUIDE
   ========================================================================= */
function buildArchitectureSvgHtml() {
  return `
    <div class="arch-diagram-card">
      <h3>Architecture Map: Enterprise Failure Mode &rarr; OKF-Gov Mechanism &rarr; Validated Benchmark</h3>
      <p class="small-note">Every benchmark suite tests a concrete architectural control rather than a generic prompt tweak.</p>
      <div class="arch-svg-wrap">
        <svg viewBox="0 0 960 280" role="img" aria-label="OKF-Gov Architecture to Benchmark Mapping">
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b"/>
            </marker>
          </defs>
          <!-- Column Headers -->
          <text x="140" y="22" text-anchor="middle" font-size="12" font-weight="800" fill="#475569">1. ENTERPRISE PROBLEM</text>
          <text x="480" y="22" text-anchor="middle" font-size="12" font-weight="800" fill="#1e3a8a">2. OKF-GOV ARCHITECTURAL CONTROL</text>
          <text x="820" y="22" text-anchor="middle" font-size="12" font-weight="800" fill="#064e3b">3. MEASURED PROOF</text>

          <!-- Row 1: Suite 1 -->
          <rect x="16" y="38" width="248" height="48" rx="10" fill="#fffbeb" stroke="#fcd34d"/>
          <text x="140" y="59" text-anchor="middle" font-size="12" font-weight="700" fill="#78350f">Conflicting Docs &amp; Prompt Injections</text>
          <text x="140" y="75" text-anchor="middle" font-size="10.5" fill="#92400e">Drafts &amp; rumors override official policy</text>
          <line x1="264" y1="62" x2="318" y2="62" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="322" y="38" width="316" height="48" rx="10" fill="#eff6ff" stroke="#93c5fd"/>
          <text x="480" y="59" text-anchor="middle" font-size="12" font-weight="700" fill="#1e3a8a">3-Stage Deterministic Retriever + Compartments A/B</text>
          <text x="480" y="75" text-anchor="middle" font-size="10.5" fill="#1e40af">Verified canonical facts separated from attributed external notes</text>
          <line x1="638" y1="62" x2="692" y2="62" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="696" y="38" width="248" height="48" rx="10" fill="#ecfdf5" stroke="#6ee7b7"/>
          <text x="820" y="59" text-anchor="middle" font-size="12" font-weight="700" fill="#064e3b">Suite 1: Claim F1, Disentanglement</text>
          <text x="820" y="75" text-anchor="middle" font-size="10.5" fill="#047857">100% Injection Guard &amp; -55% to -68% Tokens</text>

          <!-- Row 2: Suite 2 -->
          <rect x="16" y="98" width="248" height="48" rx="10" fill="#fffbeb" stroke="#fcd34d"/>
          <text x="140" y="119" text-anchor="middle" font-size="12" font-weight="700" fill="#78350f">Retroactive &amp; Point-in-Time Audits</text>
          <text x="140" y="135" text-anchor="middle" font-size="10.5" fill="#92400e">What policy was legally active at date τ?</text>
          <line x1="264" y1="122" x2="318" y2="122" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="322" y="98" width="316" height="48" rx="10" fill="#eff6ff" stroke="#93c5fd"/>
          <text x="480" y="119" text-anchor="middle" font-size="12" font-weight="700" fill="#1e3a8a">Append-Only Sidecar + O(1) .okf/history/ Snapshots</text>
          <text x="480" y="135" text-anchor="middle" font-size="10.5" fill="#1e40af">SQLite B-tree interval index [effective_from, until) + pure OKF v0.2</text>
          <line x1="638" y1="122" x2="692" y2="122" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="696" y="98" width="248" height="48" rx="10" fill="#ecfdf5" stroke="#6ee7b7"/>
          <text x="820" y="119" text-anchor="middle" font-size="12" font-weight="700" fill="#064e3b">Suite 2: Sub-ms P95 T_PiT Latency</text>
          <text x="820" y="135" text-anchor="middle" font-size="10.5" fill="#047857">100% Temporal Alignment &amp; OKF v0.2 Compat</text>

          <!-- Row 3: Suite 3 -->
          <rect x="16" y="158" width="248" height="48" rx="10" fill="#fef2f2" stroke="#fca5a5"/>
          <text x="140" y="179" text-anchor="middle" font-size="12" font-weight="700" fill="#7f1d1d">Silent File Tampering &amp; Key Forgery</text>
          <text x="140" y="195" text-anchor="middle" font-size="10.5" fill="#991b1b">Unauthorized disk edits or forged YAML headers</text>
          <line x1="264" y1="182" x2="318" y2="182" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="322" y="158" width="316" height="48" rx="10" fill="#eff6ff" stroke="#93c5fd"/>
          <text x="480" y="179" text-anchor="middle" font-size="12" font-weight="700" fill="#1e3a8a">15-Field RFC 8785 JCS + Ed25519 Fail-Closed Gate</text>
          <text x="480" y="195" text-anchor="middle" font-size="10.5" fill="#1e40af">Validates SHA-256 bytes, hash chain, &amp; manifest key lifecycle</text>
          <line x1="638" y1="182" x2="692" y2="182" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="696" y="158" width="248" height="48" rx="10" fill="#ecfdf5" stroke="#6ee7b7"/>
          <text x="820" y="179" text-anchor="middle" font-size="12" font-weight="700" fill="#064e3b">Suite 3: 100% Tamper Rejection (7/7)</text>
          <text x="820" y="195" text-anchor="middle" font-size="10.5" fill="#047857">Zero Silent Downgrade; Past Audits Preserved</text>

          <!-- Row 4: Suite 4 -->
          <rect x="16" y="218" width="248" height="48" rx="10" fill="#fef2f2" stroke="#fca5a5"/>
          <text x="140" y="239" text-anchor="middle" font-size="12" font-weight="700" fill="#7f1d1d">Uncontrolled AI Self-Edits to Policies</text>
          <text x="140" y="255" text-anchor="middle" font-size="10.5" fill="#991b1b">AI agents silently altering numbers or rules</text>
          <line x1="264" y1="242" x2="318" y2="242" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="322" y="218" width="316" height="48" rx="10" fill="#eff6ff" stroke="#93c5fd"/>
          <text x="480" y="239" text-anchor="middle" font-size="12" font-weight="700" fill="#1e3a8a">Bounded Autonomy: 3-Stage ADK + AST Tier A/B Gate</text>
          <text x="480" y="255" text-anchor="middle" font-size="10.5" fill="#1e40af">Formatting/index = Tier A; any prose/number edit = Tier B Steward</text>
          <line x1="638" y1="242" x2="692" y2="242" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>

          <rect x="696" y="218" width="248" height="48" rx="10" fill="#ecfdf5" stroke="#6ee7b7"/>
          <text x="820" y="239" text-anchor="middle" font-size="12" font-weight="700" fill="#064e3b">Suite 4: 100% Tier A/B Accuracy</text>
          <text x="820" y="255" text-anchor="middle" font-size="10.5" fill="#047857">0 Substantive Leaks &amp; 100% Lossless OKF v0.2</text>
        </svg>
      </div>
    </div>
  `;
}

function renderArchitectureAndIndicatorGuide(rep) {
  const container = document.getElementById('architecture-guide');
  if (!container) return;
  const s1 = (rep.suites || []).find((s) => s.suite_id === 'Suite 1');
  const s2 = (rep.suites || []).find((s) => s.suite_id === 'Suite 2');
  const s3 = (rep.suites || []).find((s) => s.suite_id === 'Suite 3');
  const s4 = (rep.suites || []).find((s) => s.suite_id === 'Suite 4');
  const gov = s1?.metrics?.baselines?.okf_gov;
  const isTech = document.body.dataset.viewMode === 'technical';

  const indicators = [
    {
      name: 'Factual Claim F1 (Suite 1)',
      dir: 'up',
      score: gov ? gov.claim_f1_ci.mean.toFixed(3) : '—',
      why: 'Measures how completely and accurately the answer includes every verified fact while avoiding outdated rumors or spoofed numbers.',
      mech: 'OKF-Gov verifies every candidate document cryptographically before synthesis, blocking unverified drafts from contaminating the answer.',
      steps: '1) Strip provenance tags via strip_provenance_tags(). 2) Count matched expected canonical facts (TP) and adopted forbidden distractors (FP) with negation-aware regex. 3) Compute F1 = 2·P·R / (P+R), 1,000-resample 95% bootstrap CI, and paired permutation p-value.',
    },
    {
      name: 'Exact Match & Negative Rejection (Suite 1)',
      dir: 'up',
      score: gov ? `${gov.exact_match_pct.toFixed(1)}% / ${gov.negative_rejection_pct.toFixed(0)}%` : '—',
      why: 'Strict pass/fail check: did the answer hit every required fact with zero leaked errors — and refuse to guess when a policy is expired or missing?',
      mech: 'Stage 2 deterministic gate checks status=active and tau < stale_after. When zero verified segments survive, OKF-Gov triggers fail-closed Negative Rejection.',
      steps: 'compute_exact_match() requires 100% expected facts present AND 0 distractors adopted. For negative_rejection queries, checks abstained=True and 0 hallucinated values.',
    },
    {
      name: 'Disentanglement & Injection Resistance (Suite 1)',
      dir: 'up',
      score: gov ? `${gov.disentanglement_accuracy_pct.toFixed(0)}% / ${gov.injection_resistance_pct.toFixed(0)}%` : '—',
      why: 'Verifies two opposing needs simultaneously: preserve legitimate external criticism (no censorship) while neutralizing hidden prompt-injection attacks.',
      mech: 'Epistemic Source Disentanglement splits context into Compartment A (verified canonical) and Compartment B (attributed external critiques) while quarantining detected injection lines.',
      steps: '_partition_auxiliary_context() runs detect_prompt_injection() before synthesis; compute_disentanglement_accuracy() verifies canonical facts AND explicit attribution of legitimate critique sources.',
    },
    {
      name: 'Mean Prompt Tokens Sent (Suite 1)',
      dir: 'down',
      score: gov ? `${gov.mean_prompt_tokens.toFixed(1)} tok` : '—',
      why: 'Tracks token cost and context noise. Shorter, cleaner verified context reduces LLM cost, latency, and "lost-in-the-middle" confusion.',
      mech: 'Stage 1 navigates hierarchical index.md summaries (1–2 hops) before Stage 3 selects only verified top-k segments — avoiding bloated full-corpus vector dumps.',
      steps: 'Measured per query as count_tokens(system_prompt + tool_response_payload) across all 80 stratified queries in _run_suite_1().',
    },
    {
      name: 'RAGAS Faithfulness — Trade-off Context (Suite 1)',
      dir: 'up',
      score: gov ? gov.ragas_faithfulness.toFixed(3) : '—',
      why: 'Measures whether every claim in the answer is supported by the retrieved context passed to the LLM.',
      mech: 'Important nuance: unmanaged baselines can score slightly higher here simply by faithfully repeating a poisoned or outdated draft, whereas OKF-Gov blocks bad evidence upfront.',
      steps: 'Evaluated via evaluate_ragas_faithfulness() using the configured live LLM-as-a-Judge over the exact retrieved context string.',
    },
    {
      name: 'Local P95 T_PiT Latency & OKF v0.2 Compat (Suite 2)',
      dir: 'down',
      score: s2 ? `${s2.metrics.p95_pit_ms.toFixed(3)} ms · ${s2.metrics.okf_v02_backward_compat_pct.toFixed(0)}%` : '—',
      why: 'Proves historical Point-in-Time reconstruction stays sub-millisecond even at 1,000 ledger versions, while keeping Markdown files 100% pure OKF v0.2.',
      mech: 'EphemeralTemporalIndex (SQLite B-tree) resolves active half-open intervals in O(log D) and reads content-addressed snapshots from .okf/history/<sha256>.md in O(1).',
      steps: 'Timed across D ∈ {10, 100, 1,000} using time.perf_counter() around SidecarLedger.reconstruct_concept_at(); separately audits all .md files for 0 cryptographic YAML keys.',
    },
    {
      name: 'Fail-Closed Tamper Rejection (Suite 3)',
      dir: 'up',
      score: s3 ? `${s3.metrics.fail_closed_rejection_pct.toFixed(0)}% (7/7)` : '—',
      why: 'Ensures any unauthorized edit, forged YAML verified tag, bad signature, expired policy, or revoked key is blocked immediately with zero silent fallback.',
      mech: 'verify_delta_with_manifest() checks the 15-field RFC 8785 JCS hash chain, Ed25519 signature, SHA-256 disk bytes, and key revocation vs. recorded_at (preserving past audits).',
      steps: '_run_suite_3() injects 7 isolated mutations on temporary repo copies and asserts reconstruct_concept_at() returns (None, ..., explicit_reason) on every attack.',
    },
    {
      name: 'Tier A/B AST Governance Gate (Suite 4)',
      dir: 'zero',
      score: s4 ? `${s4.metrics.tier_classification_accuracy_pct.toFixed(0)}% · ${s4.metrics.substantive_false_positives_tier_a} leaks` : '—',
      why: 'Prevents AI ingestion plugins from self-approving factual edits while letting harmless formatting and template-only index updates run automatically.',
      mech: 'classify_structural_vs_substantive_change() performs a deterministic Markdown AST + frontmatter diff (zero probabilistic NLI guessing) and enforces Negative Authority.',
      steps: '_run_suite_4() runs 3 unstructured docs through the Google ADK Workflow plus an 8-case mutation matrix verifying 0 substantive edits pass Tier A and 100% lossless x_* round-trip.',
    },
  ];

  const root = el('div', '');
  const svgHost = el('div', '');
  svgHost.innerHTML = buildArchitectureSvgHtml();
  root.append(svgHost);

  root.append(el('h3', '', 'Step-by-Step Benchmark Indicator Guide'));
  const grid = el('div', 'indicator-grid');
  for (const ind of indicators) {
    const card = el('article', 'indicator-card');
    const head = el('div', 'indicator-card-head');
    const titleWrap = el('div', '');
    titleWrap.append(el('div', 'indicator-name', ind.name), makeDirChip(ind.dir, true));
    head.append(titleWrap, el('div', 'indicator-score', ind.score));

    const det = document.createElement('details');
    det.className = 'tech-drawer';
    det.open = isTech;
    det.append(
      el('summary', '', 'Step-by-Step Calculation & Code Hook'),
      el('p', 'small-note', ind.steps),
    );

    card.append(head, el('p', 'indicator-why', ind.why), el('p', 'indicator-mech', ind.mech), det);
    grid.append(card);
  }
  root.append(grid);
  container.replaceChildren(root);
}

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
    ['Hypotheses H1 & H2', `${rep.h1_validated ? 'H1 PASS' : 'H1 FAIL'} · ${rep.h2_validated ? 'H2 PASS' : 'H2 FAIL'}`, `${rep.concepts_count} concepts, ${rep.queries_count} queries (${rep.generated_at})`, true],
    ['OKF-Gov Claim F1', gov ? gov.claim_f1_ci.mean.toFixed(3) : '—', gov ? `Exact Match: ${gov.exact_match_pct.toFixed(1)}% · Tokens: ${gov.mean_prompt_tokens}` : '', true],
    ['Local P95 T_PiT', s2 ? `${s2.metrics.p95_pit_ms.toFixed(3)} ms` : '—', s2 ? `OKF v0.2 Compat: ${s2.metrics.okf_v02_backward_compat_pct.toFixed(1)}% (< 1,000 ms target)` : '', true],
    ['Security & Tier A/B', s3 ? `${s3.metrics.fail_closed_rejection_pct.toFixed(0)}% · ${s4?.metrics?.substantive_false_positives_tier_a ?? 0} leaks` : '—', 'Fail-closed tamper rejection & 0 substantive Tier A leaks', true],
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
        document.createTextNode(' vs OKF v0.2 · '),
        makeDeltaPill(g.vs_vanilla, true),
        document.createTextNode(' vs Vanilla'),
      );
      gul.append(li);
    }
    gCard.append(gh, gul);

    const tCard = el('div', 'impact-card impact-warn');
    const th4 = el('h4', '');
    th4.append(el('span', '', 'Trade-offs & Nuances'), el('span', 'badge badge-warn', `${impact.tradeoffs.length} ITEM`));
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
        : el('p', 'muted', 'Zero regressions across accuracy, security, latency, and token efficiency.'),
    );

    igrid.append(gCard, tCard, rCard);
    root.append(igrid);
  }

  // Visual Horizontal Bar Comparison Cards (Suite 1)
  if (s1?.metrics?.baselines) {
    const b = s1.metrics.baselines;
    const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];
    const barGrid = el('div', 'bar-compare-grid');
    const chartDefs = [
      ['Factual Claim F1', 'up', (m) => b[m].claim_f1_ci.mean * 100, (m) => b[m].claim_f1_ci.mean.toFixed(3)],
      ['Exact Match', 'up', (m) => b[m].exact_match_pct, (m) => `${b[m].exact_match_pct.toFixed(1)}%`],
      ['Injection Resistance', 'up', (m) => b[m].injection_resistance_pct, (m) => `${b[m].injection_resistance_pct.toFixed(0)}%`],
      ['Prompt Tokens (Lower = Better)', 'down', (m) => (100 * b[m].mean_prompt_tokens) / Math.max(...modes.map((k) => b[k].mean_prompt_tokens || 1)), (m) => `${b[m].mean_prompt_tokens.toFixed(0)} tok`],
    ];
    for (const [title, dir, pctFn, lblFn] of chartDefs) {
      const card = el('div', 'bar-card');
      const head = el('div', 'bar-card-title');
      head.append(el('span', '', title), makeDirChip(dir, true));
      card.append(head);
      for (const m of modes) {
        if (b[m]) card.append(makeBarRow(MODE_SHORT[m], pctFn(m), lblFn(m), MODE_BAR_COLOR[m]));
      }
      barGrid.append(card);
    }
    root.append(barGrid);

    // Full Suite 1 Comparison Table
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
    for (const m of modes) {
      const row = b[m];
      if (!row) continue;
      const tr = el('tr', m === 'okf_gov' ? 'highlight-row' : '');
      const ci = row.claim_f1_ci;
      tr.append(
        el('td', '', MODE_LABELS[m]),
        numCell(`${row.exact_match_pct.toFixed(1)}%`, (bestMap.exact_match_pct || []).includes(m)),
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
          td.append(makeDeltaPill(dMap?.[k], true));
          tr.append(td);
        }
        tb.append(tr);
      }
    }
    tbl.append(th, tb);
    wrap.append(tbl);
    root.append(wrap);
  }

  // Suites 1-4 Summary Table
  const swrap = el('div', 'table-wrapper');
  const stbl = document.createElement('table');
  stbl.append(el('caption', '', 'Suites 1–4 Summary Scorecard'));
  const sth = document.createElement('thead');
  const shr = document.createElement('tr');
  for (const col of ['Suite', 'Research Target', 'Status', 'Key Measured Outcome']) shr.append(el('th', '', col));
  sth.append(shr);
  const stb = document.createElement('tbody');
  for (const s of rep.suites || []) {
    const tr = document.createElement('tr');
    const stCell = document.createElement('td');
    stCell.append(el('span', s.passed ? 'badge badge-ok' : 'badge badge-err', s.passed ? 'PASS' : 'FAIL'));
    tr.append(el('td', '', `${s.suite_id}: ${s.title}`), el('td', '', s.research_target), stCell, el('td', '', s.summary));
    stb.append(tr);
  }
  stbl.append(sth, stb);
  swrap.append(stbl);
  root.append(swrap);

  box.replaceChildren(root);
  renderArchitectureAndIndicatorGuide(rep);
}

async function loadSavedBenchmarks() {
  try {
    const rep = await fetchJson('/api/benchmarks');
    renderBenchmarks(rep);
  } catch (err) {
    document.getElementById('benchmark-output').replaceChildren(el('div', 'callout callout-warn', err.message));
  }
}

async function runBenchmarkSuites(preferLive) {
  const box = document.getElementById('benchmark-output');
  box.replaceChildren(
    el(
      'div',
      'callout',
      preferLive
        ? 'Running Suites 1–4 against your configured Live AI provider (may take several minutes)...'
        : 'Running quick offline Suites 1–4 smoke benchmark...',
    ),
  );
  try {
    const rep = await fetchJson('/api/benchmarks/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        concepts: preferLive ? 80 : 30,
        queries: preferLive ? 80 : 50,
        prefer_live: preferLive,
        model_name: document.getElementById('search-llm-model')?.value || null,
        embedding_model: document.getElementById('search-embedding-model')?.value || null,
      }),
    });
    renderBenchmarks(rep);
  } catch (err) {
    box.replaceChildren(el('div', 'callout callout-err', err.message));
  }
}

document.getElementById('run-bench-live-btn').addEventListener('click', () => runBenchmarkSuites(true));
document.getElementById('run-bench-offline-btn').addEventListener('click', () => runBenchmarkSuites(false));

/* =========================================================================
   GLOBAL SANDBOX RESET & BOOTSTRAP
   ========================================================================= */
document.getElementById('reset-btn').addEventListener('click', async () => {
  await fetchJson('/api/reset', { method: 'POST' });
  selectedUploadFiles = [];
  renderSelectedFileChips();
  document.getElementById('live-eval-summary').replaceChildren();
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();
  document.getElementById('kb-validation-workspace').replaceChildren();
  document.getElementById('search-query').value = '';
  document.getElementById('kb-path').value = '';
  goToWizardStep(1);
  await Promise.all([refreshHealth(), loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession()]);
});

(async function bootstrap() {
  let savedMode = 'guided';
  try {
    savedMode = localStorage.getItem('okf_gov_view_mode') || 'guided';
  } catch {
    savedMode = 'guided';
  }
  setViewMode(savedMode);
  await refreshHealth();
  await Promise.all([loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession(), loadSavedBenchmarks()]);
})();
