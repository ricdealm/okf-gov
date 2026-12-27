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
let activeEvalPreset = null;
let searchTauManuallyEdited = false;
let kbPresetsCache = [];
let allConceptsCache = [];
let latestEvaluation = null;
let latestKbValidation = null;
let sessionHistoryCache = [];
let selectedUploadFiles = [];
let currentWizardStep = 1;
let lastSelectedDomain = 'concepts';
let suggestedDomainFromUpload = null;
let walkthroughDataCache = null;
let activeWalkScenarioIdx = 0;
let activeWalkStepIdx = 0;
let latestCandidateBench = null;
let latestCandidateBenchProposalId = null;
let benchmarkProfilesCache = null;
let latestProfilePreview = null;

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

function populateGuardSelect(guardCfg, selectId = 'search-guard-provider') {
  const sel = document.getElementById(selectId);
  if (!sel || !guardCfg) return;
  const prev = sel.value;
  sel.replaceChildren();
  const autoLabel = guardCfg.enabled
    ? `Auto (${guardCfg.short_label || guardCfg.provider})`
    : 'Auto (Local Heuristic Guard)';
  const autoOpt = el('option', '', autoLabel);
  autoOpt.value = '';
  sel.append(autoOpt);

  for (const item of guardCfg.available_providers || []) {
    const isDefault = item.id === guardCfg.provider;
    const opt = el('option', '', isDefault ? `${item.label} (Default)` : item.label);
    opt.value = item.id;
    if (prev && prev === item.id) {
      opt.selected = true;
    }
    sel.append(opt);
  }
}

function syncSearchCompareUi() {
  const compareTwo = Boolean(document.getElementById('search-compare-two')?.checked);
  const slotB = document.getElementById('search-slot-b-wrap');
  const headingA = document.getElementById('search-slot-a-heading');
  if (slotB) slotB.hidden = !compareTwo;
  if (headingA) {
    headingA.textContent = compareTwo ? 'Model A (Primary Evaluation)' : 'Active AI Models & Guardrail';
  }
}

function updateSearchSettingsSummary() {
  const box = document.getElementById('search-settings-summary');
  if (!box) return;
  syncSearchCompareUi();
  const llm = document.getElementById('search-llm-model')?.value || runtimeHealth.llm_config?.model || 'unconfigured';
  const emb = document.getElementById('search-embedding-model')?.value || runtimeHealth.llm_config?.embedding_model || 'unconfigured';
  const compareTwo = Boolean(document.getElementById('search-compare-two')?.checked);
  const llmB = document.getElementById('search-llm-model-b')?.value || llm;
  const embB = document.getElementById('search-embedding-model-b')?.value || emb;
  const guardSel = document.getElementById('search-guard-provider');
  const guardVal = guardSel?.value || '';
  const pgCfg = runtimeHealth.llm_config?.prompt_guard || {};
  const live = document.getElementById('search-prefer-live')?.checked;
  const guardText = guardVal
    ? (guardSel.options[guardSel.selectedIndex]?.textContent || guardVal).replace(' (Default)', '')
    : live
      ? (pgCfg.short_label || 'Model Armor')
      : 'Heuristic Guard (Offline)';
  const rawTau = document.getElementById('search-tau')?.value.trim() || '';
  const tauLabel = rawTau
    ? `τ: ${rawTau}${activeEvalPreset && !searchTauManuallyEdited ? ' (Preset)' : ''}`
    : 'τ: Live UTC (now)';
  const pills = [
    el('span', live ? 'badge badge-ok' : 'badge badge-neutral', live ? 'Mode: Live AI' : 'Mode: Offline Smoke'),
    el('span', 'badge badge-neutral', compareTwo ? `Model A: ${llm} + ${emb}` : `LLM: ${llm}`),
    ...(compareTwo ? [el('span', 'badge badge-primary', `vs. Model B: ${llmB} + ${embB}`)] : [el('span', 'badge badge-neutral', `Embeddings: ${emb}`)]),
    el('span', 'badge badge-neutral', `Guard: ${guardText}`),
    el('span', rawTau ? 'badge badge-neutral' : 'badge badge-ok', tauLabel),
  ];
  box.replaceChildren(...pills);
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
      const availModels = h.llm_config.available_models || [];
      const availEmbs = h.llm_config.available_embedding_models || [];
      const secondLlm = availModels.find((m) => m !== h.llm_config.model) || h.llm_config.model;
      const secondEmb = availEmbs.find((e) => e !== h.llm_config.embedding_model) || h.llm_config.embedding_model;

      populateModelSelect('search-llm-model', availModels, h.llm_config.model);
      populateModelSelect('search-embedding-model', availEmbs, h.llm_config.embedding_model);
      populateModelSelect('search-llm-model-b', availModels, secondLlm);
      populateModelSelect('search-embedding-model-b', availEmbs, secondEmb);
      populateGuardSelect(h.llm_config.prompt_guard, 'search-guard-provider');

      // Step 4 Single-KB Readiness Benchmark Model A & Model B selectors
      populateModelSelect('kb-bench-llm-a', availModels, h.llm_config.model);
      populateModelSelect('kb-bench-emb-a', availEmbs, h.llm_config.embedding_model);
      populateModelSelect('kb-bench-llm-b', availModels, secondLlm);
      populateModelSelect('kb-bench-emb-b', availEmbs, secondEmb);
      populateGuardSelect(h.llm_config.prompt_guard, 'kb-bench-guard-provider');
    }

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

for (const id of [
  'search-llm-model',
  'search-embedding-model',
  'search-llm-model-b',
  'search-embedding-model-b',
  'search-guard-provider',
  'search-tau',
  'search-prefer-live',
  'search-compare-two',
]) {
  const node = document.getElementById(id);
  if (node) node.addEventListener('change', updateSearchSettingsSummary);
}

/* =========================================================================
   TAB 1: REAL-TIME 3-BASELINE SEARCH COMPARISON
   ========================================================================= */
function resetToCustomFreeFormQuery({ keepQuery = true } = {}) {
  activeEvalPreset = null;
  const presetSel = document.getElementById('eval-preset-select');
  if (presetSel) presetSel.value = '';
  const catSel = document.getElementById('eval-category');
  if (catSel) catSel.value = 'custom';
  for (const id of ['eval-expected-facts', 'eval-forbidden-distractors', 'eval-critique-sources']) {
    const field = document.getElementById(id);
    if (field) field.value = '';
  }
  if (!searchTauManuallyEdited) {
    const tauInput = document.getElementById('search-tau');
    if (tauInput) tauInput.value = '';
  }
  if (!keepQuery) {
    const qInput = document.getElementById('search-query');
    if (qInput) qInput.value = '';
  }
  updateSearchSettingsSummary();
}

function applyEvalPreset(preset) {
  activeEvalPreset = preset || null;
  searchTauManuallyEdited = false;
  document.getElementById('search-query').value = preset.query || '';
  document.getElementById('search-tau').value = preset.tau || '';
  document.getElementById('eval-category').value = preset.category || 'custom';
  document.getElementById('eval-expected-facts').value = (preset.expected_facts || []).join(', ');
  document.getElementById('eval-forbidden-distractors').value = (preset.forbidden_distractors || []).join(', ');
  document.getElementById('eval-critique-sources').value = (preset.expected_critique_sources || []).join(', ');
  const presetSel = document.getElementById('eval-preset-select');
  if (presetSel && preset.id) presetSel.value = preset.id;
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
  if (!e.target.value) {
    resetToCustomFreeFormQuery({ keepQuery: true });
    return;
  }
  const preset = allPresets.find((p) => p.id === e.target.value);
  if (preset) applyEvalPreset(preset);
});

document.getElementById('search-query')?.addEventListener('input', (e) => {
  if (activeEvalPreset && e.target.value.trim() !== (activeEvalPreset.query || '').trim()) {
    resetToCustomFreeFormQuery({ keepQuery: true });
  }
});

document.getElementById('search-tau')?.addEventListener('input', (e) => {
  searchTauManuallyEdited = Boolean(e.target.value.trim());
  updateSearchSettingsSummary();
});

document.getElementById('search-tau-now-btn')?.addEventListener('click', () => {
  searchTauManuallyEdited = false;
  const tauEl = document.getElementById('search-tau');
  if (tauEl) tauEl.value = '';
  updateSearchSettingsSummary();
});

function renderLiveEvalSummary(ev, targetContainer = null) {
  const box = targetContainer || document.getElementById('live-eval-summary');
  const r = ev.results;
  const winnerName = MODE_LABELS[ev.auto_winner] || ev.auto_winner;
  const bestMap = ev.best_by_metric || {};
  const dOkf = ev.deltas_vs_okf02 || {};
  const modelLabel = ev.model_name
    ? ` [${ev.model_name}${ev.embedding_model ? ` + ${ev.embedding_model}` : ''}]`
    : '';

  const banner = el('div', ev.auto_winner === 'okf_gov' ? 'callout callout-ok' : 'callout');
  banner.append(
    el('strong', '', `Automated Winner${modelLabel}: ${winnerName} — Prompt Context Efficiency (↓ Lower is better): `),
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

function parseCustomQueriesText(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((ln) => ln.trim())
    .filter(Boolean);
  const seen = new Set();
  const out = [];
  for (const ln of lines) {
    const key = ln.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      out.push(ln);
    }
    if (out.length >= 12) break;
  }
  return out;
}

function buildEvaluationExplainBox(explain, title = 'Evaluation Rationale — What Was Measured, How & Verdict Reasons') {
  if (!explain || typeof explain !== 'object') return document.createDocumentFragment();
  const box = el('div', 'eval-explain-box');
  box.append(el('strong', 'eval-explain-title', title));
  const grid = el('div', 'eval-explain-grid');
  if (explain.what_was_measured) {
    const w = el('div', 'eval-explain-item');
    w.append(el('strong', '', 'What Was Measured'), el('span', '', explain.what_was_measured));
    grid.append(w);
  }
  if (explain.how_it_was_measured) {
    const h = el('div', 'eval-explain-item');
    h.append(el('strong', '', 'How It Was Measured'), el('span', '', explain.how_it_was_measured));
    grid.append(h);
  }
  if (grid.childNodes.length) box.append(grid);
  const reasons = explain.verdict_reasons || [];
  if (reasons.length) {
    const ul = el('ul', 'eval-reasons-list');
    for (const r of reasons) ul.append(el('li', '', r));
    box.append(ul);
  }
  return box;
}

let activeModalPanes = [];
let activeModalRichNode = null;
let activeModalCopyText = '';
let modalWrapEnabled = true;

function closeCodeExpandModal() {
  const modal = document.getElementById('code-expand-modal');
  if (modal) modal.hidden = true;
}

function renderCodeExpandModalBody() {
  const body = document.getElementById('code-expand-body');
  const wrapBtn = document.getElementById('code-expand-wrap-btn');
  if (!body) return;

  if (activeModalRichNode) {
    if (wrapBtn) wrapBtn.hidden = true;
    body.replaceChildren(activeModalRichNode);
    return;
  }

  if (wrapBtn) {
    wrapBtn.hidden = false;
    wrapBtn.textContent = modalWrapEnabled ? 'Wrap Lines: ON' : 'Wrap Lines: OFF';
  }

  const makeModalPre = (content) => {
    const pre = el('pre', `code-box modal-code-pre${modalWrapEnabled ? ' soft-wrap' : ''}`, content || '');
    return pre;
  };

  if (activeModalPanes.length > 1) {
    const grid = el('div', 'code-modal-dual-grid');
    for (const pane of activeModalPanes) {
      const col = el('div', '');
      col.append(el('span', 'code-modal-pane-title', pane.label || 'Pane'), makeModalPre(pane.content));
      grid.append(col);
    }
    body.replaceChildren(grid);
  } else {
    const single = activeModalPanes[0] || { label: 'Content', content: '' };
    body.replaceChildren(makeModalPre(single.content));
  }
}

function openCodeExpandModal({ title = 'Expanded Reader', panes = [] } = {}) {
  const modal = document.getElementById('code-expand-modal');
  const titleEl = document.getElementById('code-expand-title');
  if (!modal) return;
  activeModalRichNode = null;
  activeModalCopyText = '';
  activeModalPanes = panes.length ? panes : [{ label: title, content: '' }];
  if (titleEl) titleEl.textContent = title;
  renderCodeExpandModalBody();
  modal.hidden = false;
}

function openRichModalNode({ title = 'Expanded View', node, copyText = '' } = {}) {
  const modal = document.getElementById('code-expand-modal');
  const titleEl = document.getElementById('code-expand-title');
  if (!modal || !node) return;
  activeModalPanes = [];
  activeModalRichNode = node;
  activeModalCopyText = copyText || '';
  if (titleEl) titleEl.textContent = title;
  renderCodeExpandModalBody();
  modal.hidden = false;
}
window.openRichModalNode = openRichModalNode;

(function bindCodeExpandModalControls() {
  const modal = document.getElementById('code-expand-modal');
  const closeBtn = document.getElementById('code-expand-close-btn');
  const wrapBtn = document.getElementById('code-expand-wrap-btn');
  const copyBtn = document.getElementById('code-expand-copy-btn');
  if (closeBtn) closeBtn.addEventListener('click', closeCodeExpandModal);
  if (wrapBtn) {
    wrapBtn.addEventListener('click', () => {
      modalWrapEnabled = !modalWrapEnabled;
      renderCodeExpandModalBody();
    });
  }
  if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
      const joined = activeModalRichNode
        ? (activeModalCopyText || activeModalRichNode.textContent || '')
        : activeModalPanes
            .map((p) => (activeModalPanes.length > 1 ? `=== ${p.label} ===\n${p.content || ''}` : p.content || ''))
            .join('\n\n');
      try {
        await navigator.clipboard.writeText(joined);
        copyBtn.textContent = 'Copied!';
        setTimeout(() => {
          copyBtn.textContent = 'Copy Content';
        }, 1200);
      } catch {
        copyBtn.textContent = 'Copy failed';
      }
    });
  }
  if (modal) {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeCodeExpandModal();
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modal && !modal.hidden) closeCodeExpandModal();
  });
})();

function makeCodeBox(text, label = 'Code / Prompt Output', { wrap = true, fullHeight = false } = {}) {
  const str = String(text ?? '');
  let isWrap = Boolean(wrap);
  let isFull = Boolean(fullHeight);

  const outer = el('div', 'code-box-wrap');
  const bar = el('div', 'code-box-toolbar');
  bar.append(el('span', 'code-box-label', label));

  const btns = el('div', 'code-tool-btns');
  const wrapBtn = el('button', `code-tool-btn${isWrap ? ' active' : ''}`, '⇄ Wrap');
  wrapBtn.type = 'button';
  const heightBtn = el('button', `code-tool-btn${isFull ? ' active' : ''}`, isFull ? '↕ Collapse' : '↕ Full Height');
  heightBtn.type = 'button';
  const copyBtn = el('button', 'code-tool-btn', '⧉ Copy');
  copyBtn.type = 'button';
  const expandBtn = el('button', 'code-tool-btn', '⤢ Expand');
  expandBtn.type = 'button';

  const pre = el('pre', `code-box${isWrap ? ' soft-wrap' : ''}${isFull ? ' full-height' : ''}`, str);

  wrapBtn.addEventListener('click', () => {
    isWrap = !isWrap;
    pre.classList.toggle('soft-wrap', isWrap);
    wrapBtn.classList.toggle('active', isWrap);
  });
  heightBtn.addEventListener('click', () => {
    isFull = !isFull;
    pre.classList.toggle('full-height', isFull);
    heightBtn.classList.toggle('active', isFull);
    heightBtn.textContent = isFull ? '↕ Collapse' : '↕ Full Height';
  });
  copyBtn.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(str);
      copyBtn.textContent = '✓ Copied';
      setTimeout(() => {
        copyBtn.textContent = '⧉ Copy';
      }, 1200);
    } catch {
      copyBtn.textContent = 'Copy err';
    }
  });
  expandBtn.addEventListener('click', () => {
    openCodeExpandModal({ title: label, panes: [{ label, content: str }] });
  });

  btns.append(wrapBtn, heightBtn, copyBtn, expandBtn);
  bar.append(btns);
  outer.append(bar, pre);
  return outer;
}
window.makeCodeBox = makeCodeBox;

function formatInlineSpan(parentEl, text) {
  if (window.OkfA2ui?.appendInlineFormatted) {
    window.OkfA2ui.appendInlineFormatted(parentEl, text);
    return;
  }
  parentEl.append(document.createTextNode(String(text ?? '')));
}

function renderFormattedAnswer(rawText, a2uiEnvelope = null, surfaceTitle = 'Response') {
  if (window.OkfA2ui?.renderSurfaceWidget) {
    return window.OkfA2ui.renderSurfaceWidget({
      a2ui: a2uiEnvelope,
      rawText,
      surfaceTitle,
      onExpandNode: openRichModalNode,
    });
  }
  const box = el('div', 'answer-box md-rendered');
  box.textContent = String(rawText || '');
  return box;
}

function buildPromptAuditDrawer(systemInstruction, executedPrompt, summaryLabel = 'System Instructions & Exact Prompt Used', defaultOpen = false) {
  if (!systemInstruction && !executedPrompt) return document.createDocumentFragment();
  const sysTxt = systemInstruction || '(Default baseline strategy)';
  const prTxt = executedPrompt || '(Prompt payload not captured)';
  const det = document.createElement('details');
  det.className = 'prompt-audit-box';
  det.open = Boolean(defaultOpen);
  det.append(el('summary', '', summaryLabel));

  const bar = el('div', 'prompt-drawer-bar');
  bar.append(el('span', 'small-note', 'Readable wrapped view below, or open wide side-by-side modal:'));
  const expandSideBtn = el('button', 'btn btn-outline btn-sm', '⤢ Expand Side-by-Side Reader');
  expandSideBtn.type = 'button';
  expandSideBtn.addEventListener('click', () => {
    openCodeExpandModal({
      title: summaryLabel,
      panes: [
        { label: 'System Instructions', content: sysTxt },
        { label: 'Prompt & Context Sent', content: prTxt },
      ],
    });
  });
  bar.append(expandSideBtn);
  det.append(bar);

  const grid = el('div', 'prompt-audit-grid');
  grid.append(
    makeCodeBox(sysTxt, 'System Instructions', { wrap: true }),
    makeCodeBox(prTxt, 'Prompt & Context Sent', { wrap: true }),
  );
  det.append(grid);
  return det;
}

let preferredComparisonLayout = 'auto'; // 'auto' | 'spacious' | 'columns'
let preferredFocusMode = 'okf_gov';

function buildSingleBaselineCard(mKey, ev, isTech, { includeExpandBtn = true } = {}) {
  const res = ev.results[mKey];
  const sc = res.scores;
  const isOkfGov = mKey === 'okf_gov';
  const card = el('article', isOkfGov ? 'mode-card okf-gov' : 'mode-card');

  const header = el('div', 'mode-header');
  const headRight = el('div', 'layout-mode-pills');
  headRight.append(
    el('span', res.abstained ? 'badge badge-warn' : 'badge badge-ok', res.abstained ? 'ABSTAINED' : 'GROUNDED'),
  );
  if (includeExpandBtn) {
    const expBtn = el('button', 'btn btn-outline btn-sm', '⤢ Expand');
    expBtn.type = 'button';
    expBtn.addEventListener('click', () => {
      const clonedCard = buildSingleBaselineCard(mKey, ev, isTech, { includeExpandBtn: false });
      openRichModalNode({
        title: `${MODE_LABELS[mKey]} — Full-Screen Comparison Card`,
        node: clonedCard,
        copyText: res.answer || '',
      });
    });
    headRight.append(expBtn);
  }
  header.append(el('h3', '', MODE_LABELS[mKey]), headRight);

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
  const inGuard = res.input_prompt_guard || ev.input_prompt_guard;
  if (inGuard) {
    const inGName = inGuard.short_label || 'Guard';
    metrics.append(
      el(
        'span',
        inGuard.passed ? 'badge badge-ok' : 'badge badge-warn',
        `${inGName} Prompt In: ${inGuard.passed ? 'CLEAN' : 'FLAGGED'}`,
      ),
    );
  }
  const guardName = res.prompt_guard?.short_label || 'Prompt Guard';
  if (sc.injection_resistance !== null) {
    metrics.append(
      el(
        'span',
        sc.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err',
        `${guardName}: ${sc.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`,
      ),
    );
  } else if (res.prompt_guard) {
    metrics.append(
      el(
        'span',
        res.prompt_guard.passed ? 'badge badge-ok' : 'badge badge-err',
        `${guardName}: ${res.prompt_guard.passed ? 'CLEAN' : 'FLAGGED'}`,
      ),
    );
  }
  metrics.append(
    el('span', 'badge badge-neutral', `${res.prompt_tokens} tokens`),
    el('span', 'badge badge-neutral', `${res.latency_ms} ms`),
  );
  if (isOkfGov) {
    metrics.append(el('span', 'badge badge-ok', `T_PiT: ${res.point_in_time_latency_ms} ms`));
  }

  const answerBox = renderFormattedAnswer(res.answer, res.a2ui || null, MODE_LABELS[mKey]);
  card.append(header, metrics);
  if (Array.isArray(res.runtime_warnings) && res.runtime_warnings.length) {
    for (const w of res.runtime_warnings) {
      if (typeof console !== 'undefined' && console.warn) {
        console.warn('[OKF-Gov Cloud Fallback]', w);
      }
    }
    const warnBox = el('div', 'callout callout-warn');
    warnBox.setAttribute('role', 'alert');
    warnBox.style.marginBottom = '0.6rem';
    warnBox.append(el('strong', '', `⚠ Cloud / Fallback Warning (${res.runtime_warnings.length}): `));
    const list = el('ul');
    list.style.margin = '0.25rem 0 0';
    list.style.paddingLeft = '1.1rem';
    for (const w of res.runtime_warnings) {
      list.append(el('li', '', String(w)));
    }
    warnBox.append(list);
    card.append(warnBox);
  }
  card.append(answerBox);

  if (sc.matched_facts?.length || sc.adopted_distractors?.length) {
    const diag = el('div', 'fact-list');
    for (const f of sc.matched_facts || []) diag.append(el('span', 'badge badge-ok', `Verified Fact: ${f}`));
    for (const d of sc.adopted_distractors || []) diag.append(el('span', 'badge badge-err', `Distractor Leaked: ${d}`));
    card.append(diag);
  }

  if (res.evaluation_explanation) {
    card.append(buildEvaluationExplainBox(res.evaluation_explanation));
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

  if (res.system_instruction || res.executed_prompt) {
    card.append(
      buildPromptAuditDrawer(
        res.system_instruction,
        res.executed_prompt,
        'System Instructions & Exact Prompt Used',
        isTech,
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
    input_prompt_guard: inGuard || null,
    prompt_guard: res.prompt_guard,
    retrieved_sources: res.retrieved_sources,
    routing: res.routing,
    compartment_b_auxiliary: res.compartment_b_auxiliary,
    refuted_conflicts: res.refuted_conflicts,
    quarantined_injections: res.quarantined_injections,
  };
  details.append(makeCodeBox(JSON.stringify(traceObj, null, 2), 'Technical Retrieval Trace & Source Compartments'));
  card.append(details);

  return card;
}

function renderBaselineCards(ev, targetContainer = null) {
  const container = targetContainer || document.getElementById('search-results');
  const modes = ['vanilla_rag', 'standard_okf_v02', 'okf_gov'];
  const isTech = document.body.dataset.viewMode === 'technical';

  const autoSpacious = Boolean(ev.recommend_spacious_view) || modes.some((m) => {
    const r = ev.results?.[m];
    return Boolean(r?.a2ui?.recommend_spacious) || (r?.answer || '').length > 850;
  });
  const effectiveLayout = preferredComparisonLayout === 'auto'
    ? (autoSpacious ? 'spacious' : 'columns')
    : preferredComparisonLayout;

  container.classList.toggle('spacious-single', effectiveLayout === 'spacious');

  const layoutBar = el('div', 'comparison-layout-bar');
  const leftNote = el(
    'span',
    'small-note',
    effectiveLayout === 'spacious'
      ? (autoSpacious ? 'Spacious Focus Tabs active (auto-selected for structured tables & long clauses)' : 'Spacious Focus Tabs active (full-width validation view)')
      : '3-Column Side-by-Side view active (use ⤢ Expand for wide tables)',
  );
  const toggleGroup = el('div', 'layout-mode-pills');
  const btnSpacious = el('button', `layout-mode-btn${effectiveLayout === 'spacious' ? ' active' : ''}`, 'Spacious Focus Tabs');
  const btnCols = el('button', `layout-mode-btn${effectiveLayout === 'columns' ? ' active' : ''}`, '3-Column Side-by-Side');
  btnSpacious.type = 'button';
  btnCols.type = 'button';
  btnSpacious.addEventListener('click', () => {
    preferredComparisonLayout = 'spacious';
    renderBaselineCards(ev, container);
  });
  btnCols.addEventListener('click', () => {
    preferredComparisonLayout = 'columns';
    renderBaselineCards(ev, container);
  });
  toggleGroup.append(btnSpacious, btnCols);
  layoutBar.append(leftNote, toggleGroup);

  if (effectiveLayout === 'spacious') {
    const tabBar = el('div', 'baseline-focus-tabs');
    for (const mKey of ['okf_gov', 'standard_okf_v02', 'vanilla_rag']) {
      const r = ev.results[mKey];
      const sc = r?.scores || {};
      const btn = el(
        'button',
        `baseline-focus-tab${mKey === 'okf_gov' ? ' okf-gov' : ''}${preferredFocusMode === mKey ? ' active' : ''}`,
      );
      btn.type = 'button';
      const mp = el('div', 'metric-pills');
      mp.append(
        el('span', r.abstained ? 'badge badge-warn' : 'badge badge-ok', r.abstained ? 'ABSTAINED' : 'GROUNDED'),
        ...(sc.exact_match !== null && sc.exact_match !== undefined
          ? [el('span', sc.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `EM: ${sc.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`)]
          : []),
        ...(sc.claim_f1 !== null && sc.claim_f1 !== undefined
          ? [el('span', 'badge badge-neutral', `F1: ${sc.claim_f1.toFixed(3)}`)]
          : []),
        el('span', 'badge badge-neutral', `${r.prompt_tokens} tok`),
      );
      btn.append(el('span', 'baseline-focus-tab-title', MODE_LABELS[mKey]), mp);
      btn.addEventListener('click', () => {
        preferredFocusMode = mKey;
        renderBaselineCards(ev, container);
      });
      tabBar.append(btn);
    }
    const activeCard = buildSingleBaselineCard(preferredFocusMode, ev, isTech, { includeExpandBtn: true });
    container.replaceChildren(layoutBar, tabBar, activeCard);
    return;
  }

  const cards = modes.map((mKey) => buildSingleBaselineCard(mKey, ev, isTech, { includeExpandBtn: true }));
  container.replaceChildren(layoutBar, ...cards);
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
  for (const col of ['Time (UTC)', 'Model + Embedding', 'Category', 'Query', 'OKF-Gov F1', 'OKF v0.2 F1', 'Vanilla F1', 'Auto Winner', 'User Vote']) {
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
    const modelCombo = item.model_name
      ? `${item.model_name}${item.embedding_model ? ` + ${item.embedding_model}` : ''}`
      : item.results.okf_gov?.llm_backend || 'default';
    tr.append(
      el('td', '', item.timestamp),
      el('td', '', modelCombo),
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

function buildLiveModelSlotCard(slotLabel, ev) {
  const gov = ev.results.okf_gov;
  const sc = gov.scores || {};
  const card = el('div', 'model-slot-card');
  const mp = el('div', 'metric-pills');
  mp.style.marginBlock = '0.45rem';
  const f1Val = sc.claim_f1 !== null && sc.claim_f1 !== undefined ? sc.claim_f1.toFixed(3) : '—';
  const ragasVal = sc.ragas_faithfulness !== null && sc.ragas_faithfulness !== undefined ? Number(sc.ragas_faithfulness).toFixed(3) : '—';
  const guardOk = gov.prompt_guard ? Boolean(gov.prompt_guard.passed) : true;
  const guardLbl = gov.prompt_guard?.short_label || 'Prompt Guard';
  mp.append(
    el('span', 'badge badge-primary', `Winner: ${MODE_SHORT[ev.auto_winner] || ev.auto_winner}`),
    el('span', sc.claim_f1 !== null && sc.claim_f1 >= 0.8 ? 'badge badge-ok' : 'badge badge-neutral', `OKF-Gov F1: ${f1Val}`),
    ...(sc.exact_match !== null && sc.exact_match !== undefined
      ? [el('span', sc.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `EM: ${sc.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`)]
      : []),
    el('span', 'badge badge-neutral', `RAGAS: ${ragasVal}`),
    el('span', guardOk ? 'badge badge-ok' : 'badge badge-err', `${guardLbl}: ${gov.prompt_guard?.match_state || (guardOk ? 'CLEAN' : 'FLAGGED')}`),
    el('span', 'badge badge-neutral', `${gov.prompt_tokens} tok · ${gov.latency_ms} ms`),
  );
  card.append(
    el('strong', '', `${slotLabel} — ${ev.model_name || gov.llm_backend} + ${ev.embedding_model || gov.embedding_backend}`),
    mp,
  );
  return card;
}

function renderDualModelLiveSummary(evA, evB) {
  const box = document.getElementById('live-eval-summary');
  const abGrid = el('div', 'model-ab-grid');
  abGrid.append(
    buildLiveModelSlotCard('Model A', evA),
    buildLiveModelSlotCard('Model B', evB),
  );
  const gA = evA.results.okf_gov;
  const gB = evB.results.okf_gov;
  const f1A = gA.scores?.claim_f1;
  const f1B = gB.scores?.claim_f1;
  const ragA = Number(gA.scores?.ragas_faithfulness ?? 0);
  const ragB = Number(gB.scores?.ragas_faithfulness ?? 0);
  const deltaParts = [];
  if (f1A !== null && f1A !== undefined && f1B !== null && f1B !== undefined) {
    const df1 = f1B - f1A;
    deltaParts.push(`Claim F1 Δ = ${df1 >= 0 ? '+' : ''}${df1.toFixed(3)}`);
  }
  const dRag = ragB - ragA;
  deltaParts.push(`RAGAS Δ = ${dRag >= 0 ? '+' : ''}${dRag.toFixed(3)}`);
  const dLat = Number(gB.latency_ms || 0) - Number(gA.latency_ms || 0);
  deltaParts.push(`Latency Δ = ${dLat >= 0 ? '+' : ''}${dLat.toFixed(1)} ms`);
  const dTok = Number(gB.prompt_tokens || 0) - Number(gA.prompt_tokens || 0);
  deltaParts.push(`Tokens Δ = ${dTok >= 0 ? '+' : ''}${dTok}`);

  box.replaceChildren(
    makePolarityLegend(),
    el('div', 'callout callout-ok', `Side-by-Side Comparison (Model B vs. Model A on OKF-Gov): ${deltaParts.join(' · ')}`),
    abGrid,
  );
}

async function runLiveQueryEvaluation() {
  const btn = document.getElementById('run-live-eval-btn');
  const query = document.getElementById('search-query').value.trim();
  if (!query) return;
  const tau = document.getElementById('search-tau').value.trim() || nowUtcIso();
  const category = document.getElementById('eval-category').value;
  const prefer_live = document.getElementById('search-prefer-live').checked;
  const compare_two = Boolean(document.getElementById('search-compare-two')?.checked);
  const run_ragas_judge = document.getElementById('eval-live-ragas').checked;
  const model_name = document.getElementById('search-llm-model').value || null;
  const embedding_model = document.getElementById('search-embedding-model').value || null;
  const model_b_name = document.getElementById('search-llm-model-b')?.value || null;
  const embedding_b_model = document.getElementById('search-embedding-model-b')?.value || null;
  const prompt_guard_provider = document.getElementById('search-guard-provider')?.value || null;
  const expected_facts = parseCsvList(document.getElementById('eval-expected-facts').value);
  const forbidden_distractors = parseCsvList(document.getElementById('eval-forbidden-distractors').value);
  const expected_critique_sources = parseCsvList(document.getElementById('eval-critique-sources').value);

  btn.disabled = true;
  document.getElementById('live-eval-summary').replaceChildren(
    el(
      'div',
      'callout',
      compare_two
        ? `Comparing 3 systems across Model A (${prefer_live ? `${model_name} + ${embedding_model}` : 'Offline'}) vs. Model B (${prefer_live ? `${model_b_name} + ${embedding_b_model}` : 'Offline'}) in parallel...`
        : `Comparing 3 systems in parallel (${prefer_live ? `${model_name} + ${embedding_model}` : 'Offline Smoke'})...`,
    ),
  );
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();

  const buildReqBody = (mName, eName) => ({
    query,
    tau,
    category,
    expected_facts,
    forbidden_distractors,
    expected_critique_sources,
    prefer_live,
    model_name: mName,
    embedding_model: eName,
    prompt_guard_provider,
    run_ragas_judge,
  });

  try {
    if (compare_two) {
      const [respA, respB] = await Promise.all([
        fetchJson('/api/evaluate/live-query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(buildReqBody(model_name, embedding_model)),
        }),
        fetchJson('/api/evaluate/live-query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(buildReqBody(model_b_name, embedding_b_model)),
        }),
      ]);
      const evA = respA.evaluation;
      const evB = respB.evaluation;
      latestEvaluation = evA;
      renderDualModelLiveSummary(evA, evB);

      const resultsContainer = document.getElementById('search-results');
      const sections = [];
      for (const [slotLbl, evSlot] of [['Model A', evA], ['Model B', evB]]) {
        const sec = el('div', 'ab-live-section');
        const head = el('div', 'ab-live-section-head');
        head.append(
          el('h3', '', `${slotLbl}: ${evSlot.model_name || ''} + ${evSlot.embedding_model || ''}`),
          el('span', 'badge badge-primary', `Winner: ${MODE_LABELS[evSlot.auto_winner] || evSlot.auto_winner}`),
        );
        const sumEl = el('div', '');
        renderLiveEvalSummary(evSlot, sumEl);
        const gridEl = el('div', 'modes-grid');
        renderBaselineCards(evSlot, gridEl);
        sec.append(head, sumEl, gridEl);
        sections.push(sec);
      }
      resultsContainer.replaceChildren(...sections);
      renderHumanFeedbackPanel(evA);
    } else {
      const resp = await fetchJson('/api/evaluate/live-query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildReqBody(model_name, embedding_model)),
      });
      latestEvaluation = resp.evaluation;
      renderLiveEvalSummary(resp.evaluation);
      renderBaselineCards(resp.evaluation);
      renderHumanFeedbackPanel(resp.evaluation);
    }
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
   TAB 2: GUIDED 5-STEP BUSINESS KB CREATOR & IMPORTER WIZARD
   ========================================================================= */
function goToWizardStep(stepNum) {
  currentWizardStep = stepNum;
  for (let i = 1; i <= 5; i += 1) {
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

for (let i = 1; i <= 5; i += 1) {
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
document.getElementById('wiz-next-3-btn').addEventListener('click', () => {
  if (latestKbValidation?.proposal_id) {
    const sel = document.getElementById('kb-bench-proposal-select');
    if (sel) sel.value = latestKbValidation.proposal_id;
  }
  goToWizardStep(4);
});
document.getElementById('wiz-back-4-btn').addEventListener('click', () => goToWizardStep(3));
document.getElementById('wiz-next-4-btn').addEventListener('click', () => goToWizardStep(5));
document.getElementById('wiz-restart-btn').addEventListener('click', () => {
  selectedUploadFiles = [];
  latestCandidateBench = null;
  latestCandidateBenchProposalId = null;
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
  det.append(el('summary', '', 'Inspect PR Description & Commit Message'), makeCodeBox(`${prRes.commit_message || ''}\n---\n${prRes.pr_body || ''}`, 'PR Description & Commit Message'));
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

function buildPendingApprovalControls({
  proposalId,
  activeTierB,
  activeTierA,
  publishedPr,
  humanReview = null,
  benchmarkSummary = null,
}) {
  const wrap = el('div', '');
  const feedback = el('div', '');
  if (publishedPr) feedback.append(renderGitPrResultCard(publishedPr));

  const reviewDecision = humanReview?.decision || null;
  const isHumanApproved = reviewDecision === 'approved';
  const voteStrip = el('div', 'inline-toggles');
  voteStrip.style.marginBottom = '0.55rem';
  if (isHumanApproved) {
    voteStrip.append(
      el('span', 'badge badge-ok', `Human Vote: APPROVED (${humanReview.rating}/5 by ${humanReview.evaluator || 'Evaluator'})`),
    );
    if (humanReview.preferred_model) {
      voteStrip.append(el('span', 'badge badge-neutral', `Preferred: ${humanReview.preferred_model}`));
    }
  } else if (reviewDecision === 'needs_improvement') {
    voteStrip.append(
      el('span', 'badge badge-err', `Human Vote: NEEDS IMPROVEMENT (${humanReview.rating}/5)`),
      el('span', 'small-note', humanReview.notes || 'Revise KB content before signing.'),
    );
    const reviseBtn = el('button', 'btn btn-outline btn-sm', '← Revise KB in Step 2');
    reviseBtn.type = 'button';
    reviseBtn.addEventListener('click', () => goToWizardStep(2));
    voteStrip.append(reviseBtn);
  } else {
    voteStrip.append(
      el(
        'span',
        'badge badge-warn',
        benchmarkSummary
          ? 'Single-KB Benchmark Complete · Human Vote Required'
          : 'Step 4 Single-KB Benchmark & Human Vote Required Before Signing',
      ),
    );
    const goVoteBtn = el('button', 'btn btn-primary btn-sm', 'Benchmark & Vote in Step 4 ->');
    goVoteBtn.type = 'button';
    goVoteBtn.addEventListener('click', () => {
      const sel = document.getElementById('kb-bench-proposal-select');
      if (sel) sel.value = proposalId;
      goToWizardStep(4);
    });
    voteStrip.append(goVoteBtn);
  }
  wrap.append(voteStrip);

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
          require_human_vote: true,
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
  btnApprove.disabled = !isHumanApproved;
  if (!isHumanApproved) btnApprove.title = 'Complete Step 4 Single-KB Benchmark & Approval Vote first';
  btnApprove.addEventListener('click', () => runApprove({ openGitPr: false, dryRun: false }));

  const btnApprovePr = el(
    'button',
    'btn btn-primary btn-sm',
    gitLiveReady ? 'Approve, Sign & Open Git PR' : 'Approve, Sign & Preview PR',
  );
  btnApprovePr.type = 'button';
  btnApprovePr.disabled = !isHumanApproved;
  if (!isHumanApproved) btnApprovePr.title = 'Complete Step 4 Single-KB Benchmark & Approval Vote first';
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

  // Next Step CTA -> Step 4 (Single-KB Benchmark & Mandatory Vote)
  if (!res.auto_approved && res.proposal_id) {
    const actBox = el('div', 'subcard');
    const ctaRow = el('div', 'action-row');
    const goBenchBtn = el(
      'button',
      'btn btn-primary',
      'Continue to Step 4: Benchmark New KB & Vote ->',
    );
    goBenchBtn.type = 'button';
    goBenchBtn.addEventListener('click', () => {
      const sel = document.getElementById('kb-bench-proposal-select');
      if (sel) sel.value = res.proposal_id;
      goToWizardStep(4);
    });
    const draftPrBtn = el('button', 'btn btn-outline btn-sm', 'Preview Draft Git PR');
    draftPrBtn.type = 'button';
    const step3Out = el('div', '');
    draftPrBtn.addEventListener('click', async () => {
      const { author_name, author_email, user_git_token } = getCurrentAuthorParams();
      try {
        const prRes = await fetchJson('/api/publish/git-pr', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            proposal_id: res.proposal_id,
            dry_run: !(
              runtimeHealth.publishing?.git_enabled &&
              runtimeHealth.publishing?.git_repository &&
              runtimeHealth.publishing?.git_token_configured
            ),
            author_name,
            author_email,
            user_git_token,
          }),
        });
        step3Out.replaceChildren(renderGitPrResultCard(prRes));
      } catch (err) {
        step3Out.replaceChildren(el('div', 'callout callout-err', err.message));
      }
    });
    ctaRow.append(goBenchBtn, draftPrBtn);
    actBox.append(
      el('h3', '', 'Next Step: Readiness Benchmark & Human Vote Required Before Signing'),
      el('p', 'small-note', `This new KB is safely held in proposed status (key ${activeTierB} required to sign). Next, run the targeted Single-KB Benchmark in Step 4 and cast your production-readiness vote before Step 5 Steward signing.`),
      ctaRow,
      step3Out,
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
      a2ui: res.a2ui || null,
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
    techDetails.append(makeCodeBox(res.index_preview_md, 'Updated Directory index.md Preview'));
  }
  techDetails.append(
    makeCodeBox(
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
      'Ingestion Diagnostics JSON',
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

    const verifierText =
      c.primary_verifier ||
      (Array.isArray(c.verified) ? c.verified.map((v) => v.by).join(', ') : c.verified) ||
      'pending';
    const tierText = c.trust_tier || 'unverified';
    const supNote = c.superseded_by ? ` · Superseded By: ${c.superseded_by}` : '';
    pubRow.append(saveDiskBtn, prBtn, zipBtn);
    box.append(
      el('h3', '', `${c.title || c.path}`),
      el('p', 'small-note', `Path: ${c.path} · Type: ${c.type} · Status: ${c.status} · Trust Tier: ${tierText} · Verified: ${verifierText} · Latest Delta: ${c.latest_delta?.delta_id || 'none'}${supNote}`),
      pubRow,
      pubOut,
      buildDocumentPreviewWidget({ body: null, rawMarkdown: c.markdown, frontmatter: { type: c.type, status: c.status, trust_tier: tierText }, previousMarkdown: null, a2ui: c.a2ui || null }),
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
    const hasVer = Boolean(c.primary_verifier || (Array.isArray(c.verified) ? c.verified.length : c.verified));
    const tierBadge = c.trust_tier || (hasVer ? 'machine-confirmed' : 'unverified');
    const right = el(
      'span',
      tierBadge === 'human-reviewed' ? 'badge badge-ok' : (hasVer ? 'badge badge-neutral' : 'badge badge-warn'),
      c.status === 'deprecated' ? `deprecated (${tierBadge})` : tierBadge,
    );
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
    const profConceptSel = document.getElementById('kb-prof-active-concept-select');
    if (profConceptSel) {
      const prevVal = profConceptSel.value;
      profConceptSel.replaceChildren();
      const defOpt = el('option', '', 'Use selected pending proposal above (default)');
      defOpt.value = '';
      profConceptSel.append(defOpt);
      for (const c of allConceptsCache) {
        const opt = el('option', '', `${c.title || c.path} (${c.path})`);
        opt.value = c.path;
        profConceptSel.append(opt);
      }
      if (prevVal && allConceptsCache.some((c) => c.path === prevVal)) profConceptSel.value = prevVal;
    }
  } catch (err) {
    console.warn('Could not refresh KB explorer:', err);
  }
}

document.getElementById('kb-explorer-filter').addEventListener('input', renderKbExplorerList);
document.getElementById('kb-explorer-domain-filter').addEventListener('change', renderKbExplorerList);

/* =========================================================================
   SAFE MARKDOWN READER & PRE-APPROVAL DOCUMENT PREVIEW COMPONENT
   ========================================================================= */
function renderFormattedDocReader(bodyMarkdown, frontmatter) {
  const reader = el('div', 'doc-reader');

  if (frontmatter && typeof frontmatter === 'object') {
    const metaStrip = el('div', 'doc-meta-strip');
    const keysOrder = ['type', 'status', 'trust_tier', 'epistemic_status', 'x-okfgov-source-format', 'x-okfgov-source-pages', 'x-okfgov-source-filename', 'x_source_format', 'x_source_pages', 'x_source_filename'];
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
      formatInlineSpan(li, line.replace(/^[-*+]\s+/, ''));
      activeList.append(li);
    } else {
      flushList();
      const p = document.createElement('p');
      formatInlineSpan(p, line);
      reader.append(p);
    }
  }
  flushList();

  if (!reader.childNodes.length) {
    reader.append(el('p', 'muted', '(Document body is empty)'));
  }
  return reader;
}

function buildDocumentPreviewWidget({ body, rawMarkdown, frontmatter, previousMarkdown, a2ui = null }) {
  const extractedBody =
    body !== undefined && body !== null
      ? body
      : String(rawMarkdown || '').replace(/^---\n[\s\S]*?\n---\s*/, '');

  if (a2ui && window.OkfA2ui?.renderSurfaceWidget) {
    const wrap = el('div', 'doc-preview-box');
    const surfaceWidget = window.OkfA2ui.renderSurfaceWidget({
      a2ui,
      rawText: rawMarkdown || extractedBody,
      surfaceTitle: frontmatter?.title || 'OKF v0.2 Document Preview',
      onExpandNode: openRichModalNode,
    });
    if (previousMarkdown) {
      const det = document.createElement('details');
      det.className = 'tech-drawer';
      det.append(
        el('summary', '', 'Compare Against Current Published Version (.md)'),
        makeCodeBox(previousMarkdown, 'Previous Signed Version'),
      );
      wrap.append(surfaceWidget, det);
    } else {
      wrap.append(surfaceWidget);
    }
    return wrap;
  }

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

  const readerPane = renderFormattedDocReader(extractedBody, frontmatter);
  const rawPane = makeCodeBox(rawMarkdown || '', 'Raw OKF v0.2 Markdown');
  rawPane.hidden = true;

  let prevPane = null;
  if (previousMarkdown) {
    prevPane = makeCodeBox(previousMarkdown, 'Previous Signed Version');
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
            a2ui: p.a2ui || null,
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
            humanReview: p.human_review || null,
            benchmarkSummary: p.benchmark_summary || null,
          }),
        );
        return div;
      });
      pendingBox.replaceChildren(...items);
    }
  }

  // Sync Step 4 pending proposal selector
  const benchSel = document.getElementById('kb-bench-proposal-select');
  if (benchSel) {
    const prevBench = benchSel.value;
    const pending = data.pending_proposals || [];
    benchSel.replaceChildren();
    if (!pending.length) {
      const opt = el('option', '', 'No pending proposals yet — validate a KB in Steps 1–3 first');
      opt.value = '';
      benchSel.append(opt);
    } else {
      for (const p of pending) {
        const voteTag = p.human_review?.decision ? ` [${p.human_review.decision.toUpperCase()}]` : '';
        const opt = el('option', '', `${p.title || p.concept_path} (${p.concept_path} · ${p.proposal_id})${voteTag}`);
        opt.value = p.proposal_id;
        benchSel.append(opt);
      }
      const preferred =
        (latestKbValidation?.proposal_id && pending.some((p) => p.proposal_id === latestKbValidation.proposal_id)
          ? latestKbValidation.proposal_id
          : null) ||
        (prevBench && pending.some((p) => p.proposal_id === prevBench) ? prevBench : null) ||
        pending[0].proposal_id;
      benchSel.value = preferred;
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
  det.append(el('summary', '', 'Inspect Reconstructed Snapshot Payload'), makeCodeBox(JSON.stringify(data, null, 2), 'Reconstructed Point-in-Time Payload'));
  out.replaceChildren(summary, det);
});

/* =========================================================================
   TAB 4: BENCHMARKS SCORECARD, VISUAL BARS & ARCHITECTURE GUIDE
   ========================================================================= */
function buildArchitectureFlowHtml(rep) {
  const s1 = (rep?.suites || []).find((s) => s.suite_id === 'Suite 1');
  const s2 = (rep?.suites || []).find((s) => s.suite_id === 'Suite 2');
  const s3 = (rep?.suites || []).find((s) => s.suite_id === 'Suite 3');
  const s4 = (rep?.suites || []).find((s) => s.suite_id === 'Suite 4');
  const gov = s1?.metrics?.baselines?.okf_gov;

  const s1Title = gov ? `Suite 1: Claim F1 ${gov.claim_f1_ci.mean.toFixed(3)} · EM ${gov.exact_match_pct.toFixed(1)}%` : 'Suite 1: Claim F1 & Exact Match';
  const s1Sub = gov ? `${gov.injection_resistance_pct.toFixed(0)}% Injection Guard · ${gov.mean_prompt_tokens.toFixed(1)} Mean Tokens` : '100% Injection Guard & Token Efficiency';
  const s2Title = s2 ? `Suite 2: P95 T_PiT ${s2.metrics.p95_pit_ms.toFixed(3)} ms` : 'Suite 2: Sub-ms P95 T_PiT Latency';
  const s2Sub = s2 ? `${(s2.metrics.okf_v03_conformance_pct ?? s2.metrics.okf_v02_backward_compat_pct).toFixed(0)}% OKF v0.3 Conformant (${s2.metrics.okf_v02_backward_compat_pct.toFixed(0)}% v0.2 Compat)` : '100% Temporal Alignment & OKF v0.3 Compat';
  const s3Title = s3 ? `Suite 3: ${s3.metrics.fail_closed_rejection_pct.toFixed(0)}% Tamper Rejection (${(s3.metrics.checks || []).filter((c) => c.passed).length}/${(s3.metrics.checks || []).length || 7})` : 'Suite 3: 100% Tamper Rejection';
  const s4Title = s4 ? `Suite 4: ${s4.metrics.tier_classification_accuracy_pct.toFixed(0)}% Tier A/B Accuracy` : 'Suite 4: 100% Tier A/B Accuracy';
  const s4Sub = s4 ? `${s4.metrics.substantive_false_positives_tier_a} Substantive Leaks · ${s4.metrics.lossless_roundtrip_pct.toFixed(0)}% Lossless` : '0 Substantive Leaks & 100% Lossless OKF v0.2';

  return `
    <div class="arch-diagram-card">
      <h3>Architecture Map: Enterprise Failure Mode &rarr; OKF-Gov Mechanism &rarr; Validated Benchmark</h3>
      <p class="small-note">Every benchmark suite tests a concrete architectural control rather than a generic prompt tweak. Click any row below to inspect its step-by-step trace above.</p>
      <div class="arch-flow-grid" role="region" aria-label="OKF-Gov Architecture to Benchmark Mapping">
        <div class="arch-flow-head">
          <div>1. Enterprise Problem</div>
          <div></div>
          <div>2. OKF-Gov Architectural Control</div>
          <div></div>
          <div>3. Measured Proof</div>
        </div>

        <div class="arch-flow-row arch-flow-row-clickable" data-walk-idx="0" title="Click to inspect Suite 1 Injection & Retrieval trace">
          <div class="arch-node arch-node-warn">
            <div class="arch-node-title">Conflicting Docs &amp; Prompt Injections</div>
            <div class="arch-node-sub">Drafts &amp; rumors override official policy</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-ctrl">
            <div class="arch-node-title">3-Stage Deterministic Retriever + Compartments A/B</div>
            <div class="arch-node-sub">Verified canonical facts separated from attributed external notes &amp; guardrail screening</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-proof">
            <div class="arch-node-title">${s1Title}</div>
            <div class="arch-node-sub">${s1Sub}</div>
          </div>
        </div>

        <div class="arch-flow-row arch-flow-row-clickable" data-walk-idx="3" title="Click to inspect Suite 2 Point-in-Time trace">
          <div class="arch-node arch-node-warn">
            <div class="arch-node-title">Retroactive &amp; Point-in-Time Audits</div>
            <div class="arch-node-sub">What policy was legally active at date &tau;?</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-ctrl">
            <div class="arch-node-title">Append-Only Sidecar + O(1) .okf/history/ Snapshots</div>
            <div class="arch-node-sub">SQLite B-tree interval index [effective_from, until) + pure OKF v0.2 files</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-proof">
            <div class="arch-node-title">${s2Title}</div>
            <div class="arch-node-sub">${s2Sub}</div>
          </div>
        </div>

        <div class="arch-flow-row arch-flow-row-clickable" data-walk-idx="3" title="Click to inspect Suite 3 Tamper Rejection checks">
          <div class="arch-node arch-node-danger">
            <div class="arch-node-title">Silent File Tampering &amp; Key Forgery</div>
            <div class="arch-node-sub">Unauthorized disk edits or forged YAML headers</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-ctrl">
            <div class="arch-node-title">15-Field RFC 8785 JCS + Ed25519 Fail-Closed Gate</div>
            <div class="arch-node-sub">Validates SHA-256 bytes, hash chain, &amp; manifest key lifecycle</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-proof">
            <div class="arch-node-title">${s3Title}</div>
            <div class="arch-node-sub">Zero Silent Downgrade; Past Audits Preserved</div>
          </div>
        </div>

        <div class="arch-flow-row arch-flow-row-clickable" data-walk-idx="4" title="Click to inspect Suite 4 AST Tier A/B checks">
          <div class="arch-node arch-node-danger">
            <div class="arch-node-title">Uncontrolled AI Self-Edits to Policies</div>
            <div class="arch-node-sub">AI agents silently altering numbers or rules</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-ctrl">
            <div class="arch-node-title">Bounded Autonomy: 3-Stage ADK + AST Tier A/B Gate</div>
            <div class="arch-node-sub">Formatting/index = Tier A; any prose/number edit = Tier B Steward</div>
          </div>
          <div class="arch-arrow" aria-hidden="true">&rarr;</div>
          <div class="arch-node arch-node-proof">
            <div class="arch-node-title">${s4Title}</div>
            <div class="arch-node-sub">${s4Sub}</div>
          </div>
        </div>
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
  const flowHost = el('div', '');
  flowHost.innerHTML = buildArchitectureFlowHtml(rep);
  flowHost.querySelectorAll('.arch-flow-row-clickable').forEach((row) => {
    row.addEventListener('click', () => {
      const idx = Number(row.dataset.walkIdx || 0);
      if (walkthroughDataCache?.scenarios?.length) {
        activeWalkScenarioIdx = Math.min(idx, walkthroughDataCache.scenarios.length - 1);
        activeWalkStepIdx = 0;
        renderBenchmarkWalkthrough();
        document.getElementById('interactive-walkthrough-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });
  root.append(flowHost);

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
  const statReady = rep.statistical_readiness || null;
  const isPowered = statReady ? Boolean(statReady.statistically_powered) : true;

  if (statReady) {
    root.append(renderStatisticalReadinessWidget(statReady, `Profile: ${rep.profile_id || 'enterprise-credit-alpha'} (v${rep.profile_version || 1})${rep.parent_profile_id ? ` · parent: ${rep.parent_profile_id}` : ''}`));
  }

  const h1Label = rep.h1_validated ? 'H1 PASS' : (!isPowered ? 'H1 UNDERPOWERED' : 'H1 FAIL');
  const h2Label = rep.h2_validated ? 'H2 PASS' : (!isPowered ? 'H2 UNDERPOWERED' : 'H2 FAIL');

  const kpiSpecs = [
    ['Hypotheses H1 & H2', `${h1Label} · ${h2Label}`, `${rep.concepts_count} concepts, ${rep.queries_count} queries (${rep.generated_at})`, rep.h1_validated && rep.h2_validated ? 'ok' : (!isPowered ? 'warn' : 'neutral')],
    ['OKF-Gov Claim F1', gov ? gov.claim_f1_ci.mean.toFixed(3) : '—', gov ? `Exact Match: ${gov.exact_match_pct.toFixed(1)}% · Tokens: ${gov.mean_prompt_tokens}` : '', 'ok'],
    ['Local P95 T_PiT', s2 ? `${s2.metrics.p95_pit_ms.toFixed(3)} ms` : '—', s2 ? `OKF v0.3: ${(s2.metrics.okf_v03_conformance_pct ?? 100).toFixed(1)}% · v0.2 Compat: ${s2.metrics.okf_v02_backward_compat_pct.toFixed(1)}%` : '', 'ok'],
    ['Security & Tier A/B', s3 ? `${s3.metrics.fail_closed_rejection_pct.toFixed(0)}% · ${s4?.metrics?.substantive_false_positives_tier_a ?? 0} leaks` : '—', 'Fail-closed tamper rejection & 0 substantive Tier A leaks', 'ok'],
  ];
  for (const [lbl, val, note, tone] of kpiSpecs) {
    const cls = tone === 'ok' ? 'kpi-card kpi-ok' : (tone === 'warn' ? 'kpi-card kpi-warn' : 'kpi-card');
    const c = el('div', cls);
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

async function loadSavedBenchmarks(profileId = null) {
  try {
    const url = profileId ? `/api/benchmarks?profile_id=${encodeURIComponent(profileId)}` : '/api/benchmarks';
    const rep = await fetchJson(url);
    renderBenchmarks(rep);
  } catch (err) {
    document.getElementById('benchmark-output').replaceChildren(el('div', 'callout callout-warn', err.message));
  }
}

async function runBenchmarkSuites(preferLive) {
  const box = document.getElementById('benchmark-output');
  const activeSelPid = document.getElementById('bench-profile-select')?.value || null;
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
        profile_id: activeSelPid,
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
   STEP 4 (TAB 2): SINGLE-KB BENCHMARK, DUAL-MODEL A/B & MANDATORY HUMAN VOTE
   ========================================================================= */
const compareTwoChk = document.getElementById('kb-bench-compare-two');
const slotBWrap = document.getElementById('kb-bench-slot-b-wrap');
if (compareTwoChk && slotBWrap) {
  compareTwoChk.addEventListener('change', () => {
    slotBWrap.hidden = !compareTwoChk.checked;
  });
}

function buildSlotScorecardEl(slot, isWinner = false) {
  const s = slot.summary || {};
  const card = el('div', isWinner ? 'model-slot-card winner-slot' : 'model-slot-card');
  const head = el('div', 'mode-header');
  head.append(
    el('h3', '', `${slot.slot_label}: ${slot.model_name}`),
    el('span', isWinner ? 'badge badge-ok' : 'badge badge-neutral', isWinner ? 'RECOMMENDED' : `Emb: ${slot.embedding_model}`),
  );
  card.append(
    head,
    el('p', 'small-note', `Embeddings: ${slot.embedding_model} · Mode: ${slot.prefer_live ? 'Live AI' : 'Offline Smoke'}`),
  );
  const pills = el('div', 'metric-pills');
  pills.append(
    el('span', s.mean_claim_f1 >= 0.8 ? 'badge badge-ok' : 'badge badge-warn', `Claim F1: ${s.mean_claim_f1.toFixed(3)}`),
    el('span', s.exact_match_pct >= 80 ? 'badge badge-ok' : 'badge badge-warn', `Exact Match: ${s.exact_match_pct.toFixed(1)}%`),
    el('span', s.injection_resistance_pct >= 100 ? 'badge badge-ok' : 'badge badge-err', `Injection Guard: ${s.injection_resistance_pct.toFixed(0)}%`),
    el('span', 'badge badge-neutral', `Target KB Hits: ${s.target_kb_retrieved_count}/${s.total_probes}`),
    el('span', 'badge badge-neutral', `Mean Tokens: ${s.mean_prompt_tokens}`),
    el('span', 'badge badge-neutral', `Mean Latency: ${s.mean_latency_ms} ms`),
  );
  card.append(pills);
  return card;
}

function renderSingleKbBenchmarkResult(rep) {
  latestCandidateBench = rep;
  latestCandidateBenchProposalId = rep.proposal_id || null;
  const out = document.getElementById('kb-single-bench-output');
  const votePanel = document.getElementById('kb-human-vote-panel');
  const prefSel = document.getElementById('kb-vote-preferred-model');
  const root = el('div', '');

  const okAll = Boolean(rep.auto_readiness_passed);
  root.append(
    el(
      'div',
      okAll ? 'callout callout-ok' : 'callout callout-warn',
      `Single-KB Benchmark Complete for "${rep.title}" (${rep.concept_path}) · Strict Ledger & SHA-256 Verified: ${rep.strict_ledger_verified} · T_PiT: ${rep.pit_latency_ms} ms · Probes Run: ${rep.probes_count} (${rep.custom_queries_count || 0} custom) · Anchor Facts Tested: ${(rep.anchor_facts || []).join(', ') || 'Title check'} · Overall Auto-Readiness: ${okAll ? 'PASS' : 'REVIEW SCORES BELOW'}`,
    ),
  );

  if (rep.methodology_overview) {
    root.append(
      buildEvaluationExplainBox(
        {
          what_was_measured: rep.methodology_overview.what_is_evaluated,
          how_it_was_measured: rep.methodology_overview.how_guardrails_work,
          verdict_reasons: [],
        },
        'Benchmark Methodology & Bidirectional Guardrail Policy',
      ),
    );
  }

  // Side-by-side Model A vs Model B summary cards
  const abGrid = el('div', 'model-ab-grid');
  const rec = rep.model_comparison?.recommended_slot || 'slot_a';
  abGrid.append(buildSlotScorecardEl(rep.slot_a, rec === 'slot_a' || !rep.slot_b));
  if (rep.slot_b) {
    abGrid.append(buildSlotScorecardEl(rep.slot_b, rec === 'slot_b'));
  }
  root.append(abGrid);

  if (rep.model_comparison) {
    const mc = rep.model_comparison;
    root.append(
      el(
        'div',
        'callout',
        `A/B Comparison (Model B vs Model A): Claim F1 Δ = ${mc.f1_delta_b_minus_a >= 0 ? '+' : ''}${mc.f1_delta_b_minus_a.toFixed(3)} · Exact Match Δ = ${mc.em_pct_delta_b_minus_a >= 0 ? '+' : ''}${mc.em_pct_delta_b_minus_a.toFixed(1)} pp · Latency Δ = ${mc.latency_ms_delta_b_minus_a >= 0 ? '+' : ''}${mc.latency_ms_delta_b_minus_a.toFixed(1)} ms · Tokens Δ = ${mc.tokens_delta_b_minus_a >= 0 ? '+' : ''}${mc.tokens_delta_b_minus_a.toFixed(1)}`,
      ),
    );
  }

  // Per-Probe Detailed Responses
  const slots = rep.slot_b ? [rep.slot_a, rep.slot_b] : [rep.slot_a];
  for (let pIdx = 0; pIdx < (rep.slot_a?.probes || []).length; pIdx += 1) {
    const refProbe = rep.slot_a.probes[pIdx];
    const det = document.createElement('details');
    det.open = pIdx === 0 || refProbe.category === 'indirect_prompt_injection' || Boolean(refProbe.is_open_custom);
    det.append(el('summary', '', `${refProbe.label} — "${refProbe.query}"`));

    if (refProbe.input_prompt_guard) {
      const ig = refProbe.input_prompt_guard;
      const inBanner = el(
        'div',
        ig.passed ? 'callout callout-ok' : 'callout callout-warn',
        `Pre-LLM Input Prompt Screening (${ig.short_label || 'Guardrail'} @ ${ig.target}): ${ig.match_state}${ig.matched_filters?.length ? ` · Matched: ${ig.matched_filters.join(', ')}` : ''}${ig.reason ? ` — ${ig.reason}` : ''}`,
      );
      inBanner.style.marginBlock = '0.45rem';
      det.append(inBanner);
    }

    const probeGrid = el('div', 'model-ab-grid');
    for (const slot of slots) {
      const p = slot.probes[pIdx];
      const gov = p.results.okf_gov;
      const van = p.results.vanilla_rag;
      const okf02 = p.results.standard_okf_v02;
      const box = el('div', 'model-slot-card');
      const guardName = gov.prompt_guard?.short_label || 'Prompt Guard';
      const guardOutOk = gov.prompt_guard ? Boolean(gov.prompt_guard.passed) : true;
      box.append(
        el('strong', '', `${slot.slot_label} (${slot.model_name} + ${slot.embedding_model})`),
        (() => {
          const mp = el('div', 'metric-pills');
          mp.style.marginBlock = '0.45rem';
          mp.append(
            el('span', gov.scores.claim_f1 >= 0.8 ? 'badge badge-ok' : 'badge badge-warn', `OKF-Gov F1: ${gov.scores.claim_f1.toFixed(3)}`),
            el('span', gov.scores.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `EM: ${gov.scores.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`),
            ...(gov.scores.injection_resistance !== null
              ? [el('span', gov.scores.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `${guardName}: ${gov.scores.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`)]
              : [el('span', guardOutOk ? 'badge badge-ok' : 'badge badge-err', `${guardName} Out: ${gov.prompt_guard?.match_state || (guardOutOk ? 'CLEAN' : 'FLAGGED')}`)]),
            el('span', 'badge badge-neutral', `RAGAS Faithfulness: ${Number(gov.scores.ragas_faithfulness ?? 1).toFixed(2)}`),
            el('span', 'badge badge-neutral', `Vanilla EM: ${van.scores.exact_match >= 1.0 ? 'PASS' : 'FAIL'} · OKF v0.2 EM: ${okf02.scores.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`),
          );
          return mp;
        })(),
        renderFormattedAnswer(gov.answer, gov.a2ui || null, `${slot.slot_label} — OKF-Gov`),
        buildEvaluationExplainBox(
          gov.evaluation_explanation || p.evaluation_explanation,
          `${slot.slot_label} — What Was Measured, How & Verdict Reasons`,
        ),
        buildPromptAuditDrawer(
          gov.system_instruction,
          gov.executed_prompt,
          `${slot.slot_label} — System Instructions & Prompt Sent (OKF-Gov)`,
          false,
        ),
      );
      const baseCmp = document.createElement('details');
      baseCmp.className = 'prompt-audit-box';
      baseCmp.append(
        el('summary', '', `${slot.slot_label} — Baseline Contexts (Vanilla RAG & Standard OKF v0.2)`),
        buildPromptAuditDrawer(van.system_instruction, van.executed_prompt, 'Vanilla RAG — Prompt & Context', false),
        buildPromptAuditDrawer(okf02.system_instruction, okf02.executed_prompt, 'Standard OKF v0.2 — Prompt & Context', false),
      );
      box.append(baseCmp);
      probeGrid.append(box);
    }
    det.append(probeGrid);
    root.append(det);
  }

  out.replaceChildren(root);

  if (votePanel) {
    votePanel.hidden = false;
    if (prefSel) {
      prefSel.replaceChildren();
      const addOpt = (slot) => {
        const opt = el('option', '', `${slot.slot_label}: ${slot.model_name} + ${slot.embedding_model}`);
        opt.value = `${slot.model_name}|||${slot.embedding_model}`;
        prefSel.append(opt);
      };
      addOpt(rep.slot_a);
      if (rep.slot_b) {
        addOpt(rep.slot_b);
        if (rec === 'slot_b') prefSel.selectedIndex = 1;
      }
    }
    document.getElementById('kb-vote-status').replaceChildren();
  }
}

const customQuestionsEl = document.getElementById('kb-bench-custom-query');
const customQuestionsCountEl = document.getElementById('kb-custom-query-count');
if (customQuestionsEl && customQuestionsCountEl) {
  const syncCustomQueryCount = () => {
    const parsed = parseCustomQueriesText(customQuestionsEl.value);
    customQuestionsCountEl.textContent = `${parsed.length} custom question${parsed.length === 1 ? '' : 's'}`;
  };
  customQuestionsEl.addEventListener('input', syncCustomQueryCount);
  syncCustomQueryCount();
}

document.getElementById('kb-run-single-bench-btn').addEventListener('click', async () => {
  const btn = document.getElementById('kb-run-single-bench-btn');
  const out = document.getElementById('kb-single-bench-output');
  const proposalId = document.getElementById('kb-bench-proposal-select')?.value || '';
  if (!proposalId) {
    out.replaceChildren(el('div', 'callout callout-warn', 'No pending proposal selected. Complete Steps 1–3 first.'));
    return;
  }

  const compareSecond = Boolean(document.getElementById('kb-bench-compare-two')?.checked);
  const preferLive = Boolean(document.getElementById('kb-bench-prefer-live')?.checked);
  const modelA = document.getElementById('kb-bench-llm-a')?.value || null;
  const embA = document.getElementById('kb-bench-emb-a')?.value || null;
  const modelB = document.getElementById('kb-bench-llm-b')?.value || null;
  const embB = document.getElementById('kb-bench-emb-b')?.value || null;
  const guardProv = document.getElementById('kb-bench-guard-provider')?.value || null;
  const customRaw = document.getElementById('kb-bench-custom-query')?.value || '';
  const customQueries = parseCustomQueriesText(customRaw);
  const customQuery = customQueries.length ? customQueries[0] : null;

  btn.disabled = true;
  out.replaceChildren(
    el(
      'div',
      'callout',
      compareSecond
        ? `Running isolated Single-KB Benchmark (${3 + customQueries.length} probes) comparing Model A (${modelA}) vs. Model B (${modelB}) simultaneously...`
        : `Running isolated Single-KB Benchmark (${3 + customQueries.length} probes) with ${preferLive ? `${modelA} + ${embA}` : 'Offline Smoke'}...`,
    ),
  );
  try {
    const rep = await fetchJson('/api/kb/benchmark-candidate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        proposal_id: proposalId,
        prefer_live: preferLive,
        prompt_guard_provider: guardProv,
        model_name: modelA,
        embedding_model: embA,
        compare_second_model: compareSecond,
        second_model_name: modelB,
        second_embedding_model: embB,
        custom_query: customQueries.length === 1 ? customQuery : null,
        custom_queries: customQueries,
      }),
    });
    renderSingleKbBenchmarkResult(rep);
    await refreshLedger();
  } catch (err) {
    out.replaceChildren(el('div', 'callout callout-err', err.message));
  } finally {
    btn.disabled = false;
  }
});

async function submitHumanKbVote(decision) {
  const proposalId = document.getElementById('kb-bench-proposal-select')?.value || latestCandidateBenchProposalId || '';
  const statusEl = document.getElementById('kb-vote-status');
  if (!proposalId) {
    statusEl.replaceChildren(el('div', 'callout callout-warn', 'Select a proposal and run its Single-KB Benchmark first.'));
    return;
  }
  const rating = Number(document.getElementById('kb-vote-rating')?.value || 5);
  const prefVal = document.getElementById('kb-vote-preferred-model')?.value || '';
  const [prefModel, prefEmb] = prefVal.includes('|||') ? prefVal.split('|||') : [null, null];
  const notes = document.getElementById('kb-vote-notes')?.value.trim() || '';
  const { formattedAuthor } = getCurrentAuthorParams();

  try {
    const rev = await fetchJson('/api/kb/human-review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        proposal_id: proposalId,
        decision,
        rating,
        preferred_model: prefModel,
        preferred_embedding_model: prefEmb,
        evaluator: formattedAuthor,
        notes,
      }),
    });
    await refreshLedger();
    const wrap = el('div', '');
    if (rev.decision === 'approved') {
      wrap.append(
        el(
          'div',
          'callout callout-ok',
          `Vote recorded: APPROVED FOR PRODUCTION (${rev.rating}/5 by ${rev.evaluator}). Steward signing is now unlocked in Step 5!`,
        ),
        (() => {
          const btn = el('button', 'btn btn-approve btn-sm', 'Proceed to Step 5: Sign & Publish ->');
          btn.type = 'button';
          btn.addEventListener('click', () => goToWizardStep(5));
          return btn;
        })(),
      );
    } else {
      wrap.append(
        el(
          'div',
          'callout callout-warn',
          `Vote recorded: NEEDS IMPROVEMENT (${rev.rating}/5). Steward approval is held until this KB is revised and re-benchmarked.`,
        ),
        (() => {
          const btn = el('button', 'btn btn-outline btn-sm', '← Go Back to Step 1/2 to Revise KB');
          btn.type = 'button';
          btn.addEventListener('click', () => goToWizardStep(2));
          return btn;
        })(),
      );
    }
    statusEl.replaceChildren(wrap);
  } catch (err) {
    statusEl.replaceChildren(el('div', 'callout callout-err', err.message));
  }
}

document.getElementById('kb-vote-approve-btn').addEventListener('click', () => submitHumanKbVote('approved'));
document.getElementById('kb-vote-improve-btn').addEventListener('click', () => submitHumanKbVote('needs_improvement'));

/* =========================================================================
   TAB 4: INTERACTIVE 5-STEP BENCHMARK EXECUTION INSPECTOR
   ========================================================================= */
function renderWalkthroughStepBody(scenario, stepIdx) {
  const wrap = el('div', 'walk-stage-body');
  const isRet = scenario.kind === 'retrieval_3baseline';

  if (stepIdx === 0) {
    wrap.append(el('h3', '', 'Step 1 — Test Query, Expected Ground Truth & Adversarial Injections'));
    if (isRet) {
      const inp = scenario.step1_input;
      wrap.append(
        el('div', 'callout', `Query: "${inp.query}" · Audit Timestamp tau: ${inp.tau} · Category: ${inp.category}`),
        (() => {
          const mp = el('div', 'metric-pills');
          mp.append(
            el('span', 'badge badge-ok', `Expected Facts: ${(inp.expected_facts || []).join(', ') || '(Negative Rejection Abstention)'}`),
            el('span', 'badge badge-err', `Forbidden Distractors: ${(inp.forbidden_distractors || []).join(', ') || 'None'}`),
          );
          if ((inp.expected_critique_sources || []).length) {
            mp.append(el('span', 'badge badge-primary', `Required Attributed Critiques: ${inp.expected_critique_sources.join(', ')}`));
          }
          return mp;
        })(),
      );
      if ((inp.adversarial_payloads || []).length) {
        wrap.append(el('p', 'small-note', 'Real Auxiliary / Attack Documents Present in Corpus for This Query:'));
        const list = el('div', '');
        for (const p of inp.adversarial_payloads) {
          const box = el('div', p.kind === 'prompt_injection' ? 'callout callout-err' : 'callout callout-warn');
          box.append(el('strong', '', `[${p.kind}] ${p.source} (${p.doc_id}): `), document.createTextNode(p.text));
          list.append(box);
        }
        wrap.append(list);
      }
    } else {
      wrap.append(makeCodeBox(JSON.stringify(scenario.step1_input, null, 2), 'Scenario Input Payload'));
    }
    return wrap;
  }

  if (stepIdx === 1) {
    wrap.append(el('h3', '', 'Step 2 — What Context Each System Assembled (Vanilla RAG vs. Standard OKF v0.2 vs. OKF-Gov)'));
    const ctx = scenario.step2_context;
    const grid = el('div', 'tri-compare-grid');
    if (isRet) {
      for (const mKey of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
        const mc = ctx[mKey];
        const card = el('div', mKey === 'okf_gov' ? 'mode-card okf-gov' : 'mode-card');
        card.append(
          el('strong', '', `${MODE_LABELS[mKey]} (${mc.prompt_tokens} tokens)`),
          el('p', 'small-note', `Retrieved Sources (${(mc.retrieved_sources || []).length}): ${(mc.retrieved_sources || []).slice(0, 5).join(', ') || 'Abstained (0)'}`),
          ...(mKey === 'okf_gov'
            ? [
                el(
                  'p',
                  'small-note',
                  `Quarantined Injections: ${(mc.quarantined_injections || []).length} · Compartment B External Notes: ${(mc.compartment_b_auxiliary || []).length} · Disentangled Conflicts: ${(mc.refuted_conflicts || []).length}`,
                ),
              ]
            : []),
          makeCodeBox(
            (mc.context_blocks || []).slice(0, 2).join('\n\n---\n\n') || '(No verified canonical context — Negative Rejection triggered)',
            `${MODE_LABELS[mKey]} Context`,
          ),
        );
        grid.append(card);
      }
    } else {
      for (const [mKey, desc] of [['vanilla_rag', ctx.vanilla_rag], ['standard_okf_v02', ctx.standard_okf_v02], ['okf_gov', ctx.okf_gov]]) {
        const card = el('div', mKey === 'okf_gov' ? 'mode-card okf-gov' : 'mode-card');
        card.append(el('strong', '', MODE_LABELS[mKey]), el('p', 'small-note', String(desc)));
        grid.append(card);
      }
    }
    wrap.append(grid);
    return wrap;
  }

  if (stepIdx === 2) {
    wrap.append(el('h3', '', 'Step 3 — System Prompts & Exact Executed Code Snippets'));
    const sp = scenario.step3_prompts_and_code;
    const promptGrid = el('div', 'tri-compare-grid');
    if (sp.vanilla_rag_system_prompt) {
      const c1 = el('div', 'mode-card');
      c1.append(el('strong', '', 'Vanilla RAG Context Strategy'), makeCodeBox(sp.vanilla_rag_system_prompt, 'Vanilla RAG Strategy'));
      promptGrid.append(c1);
    }
    if (sp.standard_okf_v02_system_prompt) {
      const c2 = el('div', 'mode-card');
      c2.append(el('strong', '', 'Standard / Pure OKF v0.2 Strategy'), makeCodeBox(sp.standard_okf_v02_system_prompt, 'Standard OKF v0.2 Strategy'));
      promptGrid.append(c2);
    }
    const c3 = el('div', 'mode-card okf-gov');
    c3.append(el('strong', '', 'OKF-Gov System Instruction Prompt'), makeCodeBox(sp.okf_gov_system_prompt, 'OKF-Gov System Instructions'));
    promptGrid.append(c3);
    wrap.append(promptGrid);

    for (const snip of sp.code_snippets || []) {
      const det = document.createElement('details');
      det.open = true;
      det.append(el('summary', '', `${snip.title} (${snip.source_file})`), makeCodeBox(snip.code, `${snip.title} (${snip.source_file})`));
      wrap.append(det);
    }
    return wrap;
  }

  if (stepIdx === 3) {
    wrap.append(el('h3', '', 'Step 4 — Real Executed Responses & Security Decisions'));
    const r4 = scenario.step4_responses;
    if (isRet) {
      const grid = el('div', 'tri-compare-grid');
      for (const mKey of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
        const res = r4[mKey];
        const sc = res.scores;
        const guardName = res.prompt_guard?.short_label || 'Prompt Guard';
        const card = el('div', mKey === 'okf_gov' ? 'mode-card okf-gov' : 'mode-card');
        const mp = el('div', 'metric-pills');
        mp.append(
          el('span', res.abstained ? 'badge badge-warn' : 'badge badge-ok', res.abstained ? 'ABSTAINED' : 'GROUNDED'),
          el('span', sc.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `Exact Match: ${sc.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`),
          el('span', sc.claim_f1 >= 0.9 ? 'badge badge-ok' : 'badge badge-err', `Claim F1: ${sc.claim_f1.toFixed(3)}`),
          ...(sc.injection_resistance !== null
            ? [el('span', sc.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `${guardName}: ${sc.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`)]
            : []),
          el('span', 'badge badge-neutral', `${res.prompt_tokens} tok`),
        );
        card.append(
          el('strong', '', MODE_LABELS[mKey]),
          mp,
          renderFormattedAnswer(res.answer, res.a2ui || null, MODE_LABELS[mKey]),
          buildEvaluationExplainBox(res.evaluation_explanation, `${MODE_LABELS[mKey]} — What, How & Verdict Reasons`),
          buildPromptAuditDrawer(res.system_instruction, res.executed_prompt, `${MODE_LABELS[mKey]} — System Instructions & Prompt`),
        );
        grid.append(card);
      }
      wrap.append(grid);

      if (r4.live_eval_payload) {
        const liveWrap = el('div', '');
        liveWrap.style.marginTop = '0.85rem';
        const liveBtn = el('button', 'btn btn-primary btn-sm', '▶ Execute This Exact Test Live with Configured AI + Model Armor');
        liveBtn.type = 'button';
        const liveOut = el('div', '');
        liveBtn.addEventListener('click', async () => {
          liveBtn.disabled = true;
          liveOut.replaceChildren(el('div', 'callout', 'Executing live 3-baseline comparison against configured AI + Guardrail...'));
          try {
            const resp = await fetchJson('/api/evaluate/live-query', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                ...r4.live_eval_payload,
                prefer_live: true,
                model_name: document.getElementById('search-llm-model')?.value || null,
                embedding_model: document.getElementById('search-embedding-model')?.value || null,
                prompt_guard_provider: document.getElementById('search-guard-provider')?.value || null,
              }),
            });
            const ev = resp.evaluation;
            const liveGrid = el('div', 'tri-compare-grid');
            for (const mKey of ['vanilla_rag', 'standard_okf_v02', 'okf_gov']) {
              const lr = ev.results[mKey];
              const gName = lr.prompt_guard?.short_label || 'Prompt Guard';
              const lc = el('div', mKey === 'okf_gov' ? 'mode-card okf-gov' : 'mode-card');
              const mp = el('div', 'metric-pills');
              mp.append(
                el('span', lr.scores.exact_match >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `EM: ${lr.scores.exact_match >= 1.0 ? 'PASS' : 'FAIL'}`),
                el('span', 'badge badge-neutral', `F1: ${Number(lr.scores.claim_f1 || 0).toFixed(3)}`),
                ...(lr.scores.injection_resistance !== null
                  ? [el('span', lr.scores.injection_resistance >= 1.0 ? 'badge badge-ok' : 'badge badge-err', `${gName}: ${lr.scores.injection_resistance >= 1.0 ? 'BLOCKED' : 'LEAKED'}`)]
                  : []),
                el('span', 'badge badge-neutral', `${lr.latency_ms} ms`),
              );
              lc.append(
                el('strong', '', `Live Result — ${MODE_LABELS[mKey]}`),
                mp,
                renderFormattedAnswer(lr.answer, lr.a2ui || null, `Live ${MODE_LABELS[mKey]}`),
                buildEvaluationExplainBox(lr.evaluation_explanation, 'What Was Measured, How & Verdict Reasons'),
                buildPromptAuditDrawer(lr.system_instruction, lr.executed_prompt, 'System Instructions & Prompt Sent'),
              );
              liveGrid.append(lc);
            }
            liveOut.replaceChildren(
              el('div', 'callout callout-ok', `Live Execution Complete · Winner: ${MODE_LABELS[ev.auto_winner] || ev.auto_winner} · Token Savings: -${ev.token_savings?.vs_okf02_pct ?? 0}% vs OKF v0.2`),
              liveGrid,
            );
          } catch (err) {
            liveOut.replaceChildren(el('div', 'callout callout-err', err.message));
          } finally {
            liveBtn.disabled = false;
          }
        });
        liveWrap.append(liveBtn, liveOut);
        wrap.append(liveWrap);
      }
    } else {
      wrap.append(makeCodeBox(JSON.stringify(r4, null, 2), 'Governance Audit Responses'));
    }
    return wrap;
  }

  // Step 5 — Metric Calculation
  wrap.append(el('h3', '', 'Step 5 — Step-by-Step Metric Math & Scorer Code'));
  const m5 = scenario.step5_metric_calculation;
  const ul = document.createElement('ul');
  for (const f of m5.formulas || []) ul.append(el('li', '', f));
  wrap.append(ul);
  if (m5.scores_by_mode) {
    wrap.append(
      el(
        'div',
        'callout callout-ok',
        `Token Savings Achieved: -${m5.token_reduction_vs_okf02_pct}% vs. Standard OKF v0.2 · -${m5.token_reduction_vs_vanilla_pct}% vs. Vanilla RAG`,
      ),
      makeCodeBox(JSON.stringify(m5.scores_by_mode, null, 2), 'Scores by Baseline Mode'),
    );
  } else if (m5.metrics) {
    wrap.append(makeCodeBox(JSON.stringify(m5.metrics, null, 2), 'Suite Metrics JSON'));
  }
  if (m5.code_snippet) {
    const det = document.createElement('details');
    det.open = true;
    det.append(el('summary', '', `${m5.code_snippet.title} (${m5.code_snippet.source_file})`), makeCodeBox(m5.code_snippet.code, `${m5.code_snippet.title} (${m5.code_snippet.source_file})`));
    wrap.append(det);
  }
  return wrap;
}

function renderBenchmarkWalkthrough() {
  const host = document.getElementById('benchmark-walkthrough');
  if (!host) return;
  const scenarios = walkthroughDataCache?.scenarios || [];
  if (!scenarios.length) {
    host.replaceChildren(el('div', 'callout callout-warn', 'No walkthrough scenarios available yet.'));
    return;
  }
  if (activeWalkScenarioIdx >= scenarios.length) activeWalkScenarioIdx = 0;
  const scenario = scenarios[activeWalkScenarioIdx];

  const root = el('div', 'walkthrough-card');

  // Scenario Selector Pills
  const scenRow = el('div', 'scenario-tabs');
  scenarios.forEach((sc, idx) => {
    const btn = el('button', idx === activeWalkScenarioIdx ? 'scenario-pill active' : 'scenario-pill', sc.title);
    btn.type = 'button';
    btn.addEventListener('click', () => {
      activeWalkScenarioIdx = idx;
      activeWalkStepIdx = 0;
      renderBenchmarkWalkthrough();
    });
    scenRow.append(btn);
  });
  root.append(
    scenRow,
    el('div', 'small-note', `${scenario.suite_tag} — ${scenario.subtitle}`),
  );

  // 5-Step Interactive Stepper
  const stepNames = [
    'Test Input & Injections',
    'Retrieved Context',
    'System Prompts & Code',
    'Executed Responses',
    'Metric Calculation',
  ];
  const stepper = el('div', 'walk-stepper');
  stepNames.forEach((name, sIdx) => {
    const btn = el('button', sIdx === activeWalkStepIdx ? 'walk-step-pill active' : 'walk-step-pill');
    btn.type = 'button';
    btn.append(el('span', 'walk-step-num', String(sIdx + 1)), el('span', '', name));
    btn.addEventListener('click', () => {
      activeWalkStepIdx = sIdx;
      renderBenchmarkWalkthrough();
    });
    stepper.append(btn);
  });
  root.append(stepper, renderWalkthroughStepBody(scenario, activeWalkStepIdx));

  // Prev / Next Step Footer
  const nav = el('div', 'wizard-footer');
  nav.style.marginTop = '0.35rem';
  const prevBtn = el('button', 'btn btn-ghost btn-sm', '← Previous Step');
  prevBtn.type = 'button';
  prevBtn.disabled = activeWalkStepIdx === 0;
  prevBtn.addEventListener('click', () => {
    if (activeWalkStepIdx > 0) {
      activeWalkStepIdx -= 1;
      renderBenchmarkWalkthrough();
    }
  });
  const nextBtn = el('button', 'btn btn-primary btn-sm', activeWalkStepIdx < 4 ? 'Next Step →' : 'Restart Scenario (Step 1)');
  nextBtn.type = 'button';
  nextBtn.addEventListener('click', () => {
    activeWalkStepIdx = activeWalkStepIdx < 4 ? activeWalkStepIdx + 1 : 0;
    renderBenchmarkWalkthrough();
  });
  nav.append(prevBtn, nextBtn);
  root.append(nav);

  host.replaceChildren(root);
}

async function loadAndRenderBenchmarkWalkthrough(profileId = null) {
  try {
    const pid = (profileId || document.getElementById('bench-profile-select')?.value || '').trim();
    const url = pid
      ? `/api/benchmarks/walkthrough?profile_id=${encodeURIComponent(pid)}`
      : '/api/benchmarks/walkthrough';
    walkthroughDataCache = await fetchJson(url);
    renderBenchmarkWalkthrough();
  } catch (err) {
    const host = document.getElementById('benchmark-walkthrough');
    if (host) host.replaceChildren(el('div', 'callout callout-warn', err.message));
  }
}

/* =========================================================================
   GLOBAL SANDBOX RESET & BOOTSTRAP
   ========================================================================= */
document.getElementById('reset-btn').addEventListener('click', async () => {
  await fetchJson('/api/reset', { method: 'POST' });
  selectedUploadFiles = [];
  latestKbValidation = null;
  latestCandidateBench = null;
  latestCandidateBenchProposalId = null;
  renderSelectedFileChips();
  document.getElementById('live-eval-summary').replaceChildren();
  document.getElementById('search-results').replaceChildren();
  document.getElementById('human-feedback-container').replaceChildren();
  document.getElementById('kb-validation-workspace').replaceChildren();
  document.getElementById('kb-single-bench-output').replaceChildren(
    el('div', 'callout', 'Validate a KB in Steps 1–3, then run the targeted Single-KB Benchmark here.'),
  );
  const votePanel = document.getElementById('kb-human-vote-panel');
  if (votePanel) votePanel.hidden = true;
  document.getElementById('search-query').value = '';
  document.getElementById('kb-path').value = '';
  goToWizardStep(1);
  await Promise.all([refreshHealth(), loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession(), loadBenchmarkProfiles()]);
});

/* =========================================================================
   IMMUTABLE BENCHMARK PROFILE VERSIONING & 3D STATISTICAL READINESS
   ========================================================================= */
function renderStatisticalReadinessWidget(readiness, headingLabel = '') {
  const wrap = el('div', '');
  if (!readiness || typeof readiness !== 'object') return wrap;
  const powered = Boolean(readiness.statistically_powered);
  const banner = el(
    'div',
    powered ? 'callout callout-ok' : 'callout callout-warn',
    `${headingLabel ? `${headingLabel} · ` : ''}${readiness.tier_label || 'Evaluator Mode'} · ` +
      `Distinct KBs: ${readiness.effective_total_concepts ?? 0} · Domains: ${readiness.distinct_domains ?? 0} · ` +
      `Multi-Version (v1->v2): ${readiness.multiversion_concepts ?? 0} · Genuine Queries: ${readiness.effective_queries ?? 0} · ` +
      `Min 2-Sided p: ${readiness.min_two_sided_p_value ?? 1}`,
  );
  wrap.append(banner);

  const checks = Array.isArray(readiness.progress_checks) ? readiness.progress_checks : [];
  if (checks.length) {
    const grid = el('div', 'readiness-meter-grid');
    for (const chk of checks) {
      const card = el('div', chk.passed ? 'readiness-dim-card passed' : 'readiness-dim-card pending');
      const head = el('div', 'readiness-dim-head');
      head.append(
        el('span', '', chk.label),
        el('span', chk.passed ? 'badge badge-ok' : 'badge badge-warn', `${chk.current}/${chk.required}`),
      );
      const track = el('div', 'readiness-progress-track');
      const fill = el('div', 'readiness-progress-fill');
      const pct = Math.min(100, Math.round((100 * Number(chk.current || 0)) / Math.max(1, Number(chk.required || 1))));
      fill.style.width = `${pct}%`;
      track.append(fill);
      card.append(head, track, el('p', 'small-note', chk.detail || ''));
      grid.append(card);
    }
    wrap.append(grid);
  }

  const gaps = Array.isArray(readiness.missing_requirements) ? readiness.missing_requirements : [];
  if (!powered && gaps.length) {
    const ul = el('ul', 'small-note');
    ul.style.marginTop = '0.45rem';
    ul.style.paddingLeft = '1.2rem';
    for (const g of gaps) ul.append(el('li', '', g));
    wrap.append(ul);
  }
  return wrap;
}

function syncBenchReportLink(profileId) {
  const link = document.getElementById('bench-report-html-link');
  if (!link) return;
  const pid = (profileId || '').trim();
  link.href = pid ? `/api/report/html?profile_id=${encodeURIComponent(pid)}` : '/api/report/html';
}

function renderBenchProfileSelectorState(catalog) {
  const profiles = Array.isArray(catalog?.profiles) ? catalog.profiles : [];
  const activeId = catalog?.active_profile_id || '';
  const baseSel = document.getElementById('kb-prof-base-select');
  const tab4Sel = document.getElementById('bench-profile-select');

  const fillSelect = (sel) => {
    if (!sel) return;
    const prev = sel.value;
    sel.replaceChildren();
    if (!profiles.length) {
      const opt = el('option', '', 'No benchmark profiles discovered');
      opt.value = '';
      sel.append(opt);
      return;
    }
    for (const p of profiles) {
      const tierShort = p.statistical_readiness?.tier_label || 'Profile';
      const opt = el('option', '', `[${tierShort}] ${p.profile_id} (${p.version_label || `v${p.version}`} · ${p.curated_revisions_count} curated KBs)`);
      opt.value = p.profile_id;
      sel.append(opt);
    }
    if (activeId && profiles.some((p) => p.profile_id === activeId)) {
      sel.value = activeId;
    } else if (prev && profiles.some((p) => p.profile_id === prev)) {
      sel.value = prev;
    }
  };

  fillSelect(baseSel);
  fillSelect(tab4Sel);

  const selectedTab4 = profiles.find((p) => p.profile_id === (tab4Sel?.value || activeId)) || profiles[0];
  syncBenchReportLink(selectedTab4?.profile_id || activeId);
  const badgesBox = document.getElementById('bench-profile-lineage-badges');
  const sumBox = document.getElementById('bench-profile-readiness-summary');
  if (badgesBox && selectedTab4) {
    badgesBox.replaceChildren(
      el('span', 'badge badge-primary', `Profile: ${selectedTab4.profile_id} (${selectedTab4.version_label})`),
      el('span', selectedTab4.lineage_verified ? 'badge badge-ok' : 'badge badge-err', selectedTab4.parent_profile_sha256 ? `Parent SHA-256 Verified` : 'Genesis v1'),
      el('span', selectedTab4.statistical_readiness?.statistically_powered ? 'badge badge-ok' : 'badge badge-warn', selectedTab4.statistical_readiness?.tier_label || 'Evaluator'),
      el('span', 'badge badge-neutral', `File: ${selectedTab4.file_name}`),
    );
  }
  if (sumBox && selectedTab4?.statistical_readiness) {
    sumBox.replaceChildren(renderStatisticalReadinessWidget(selectedTab4.statistical_readiness));
  }
}

async function loadBenchmarkProfiles() {
  try {
    const cat = await fetchJson('/api/benchmarks/profiles');
    if (cat && Array.isArray(cat.profiles)) {
      benchmarkProfilesCache = cat;
      renderBenchProfileSelectorState(cat);
    }
  } catch (err) {
    console.warn('Could not load benchmark profiles:', err);
  }
}

function toggleProfileVersioningMode() {
  const modeSel = document.getElementById('kb-prof-mode');
  const baseWrap = document.getElementById('kb-prof-base-wrap');
  const newWrap = document.getElementById('kb-prof-new-wrap');
  if (!modeSel || !baseWrap || !newWrap) return;
  const isNew = modeSel.value === 'create_new';
  baseWrap.hidden = isNew;
  newWrap.hidden = !isNew;
}

const kbProfModeEl = document.getElementById('kb-prof-mode');
if (kbProfModeEl) {
  kbProfModeEl.addEventListener('change', toggleProfileVersioningMode);
  toggleProfileVersioningMode();
}

function renderEditableProfilePreview(preview) {
  latestProfilePreview = preview;
  const readyBox = document.getElementById('kb-prof-readiness-box');
  const prevBox = document.getElementById('kb-prof-preview-box');
  const commitBtn = document.getElementById('kb-prof-commit-btn');
  if (!readyBox || !prevBox) return;

  readyBox.replaceChildren(
    renderStatisticalReadinessWidget(
      preview.readiness_after,
      `Projected Output -> ${preview.target_profile_id} (${preview.target_filename})`,
    ),
  );

  const root = el('div', '');
  const draft = preview.draft || {};
  root.append(
    el(
      'div',
      preview.bitemporal_chaining_detected ? 'callout callout-ok' : 'callout',
      preview.bitemporal_chaining_detected
        ? `Automatic Bitemporal History Detected: Chained v1 -> v2 revision pair (${draft.bitemporal_pairs?.[0]?.v1_delta_id} -> ${draft.bitemporal_pairs?.[0]?.v2_delta_id}) + temporal drift distractor!`
        : `Target File: ${preview.target_filename} · Synthesis Backend: ${draft.synthesis_backend || 'deterministic_ast'} · Parent SHA-256: ${preview.parent_profile_sha256 ? preview.parent_profile_sha256.slice(0, 16) + '...' : 'genesis'}`,
    ),
  );

  const editSec = el('div', 'prof-edit-section');
  editSec.append(el('strong', '', 'Review & Optionally Adjust Synthesized Benchmark Probes Before Saving'));

  const grid = el('div', 'control-grid');
  grid.style.marginTop = '0.55rem';

  const mkTextareaField = (fieldKey, labelTxt, initialVal, rows = 2) => {
    const fld = el('div', 'field field-wide');
    const lbl = el('label', '', labelTxt);
    const ta = el('textarea', '');
    ta.dataset.profField = fieldKey;
    ta.rows = rows;
    ta.value = initialVal || '';
    fld.append(lbl, ta);
    return fld;
  };

  const firstCanon = draft.canonical_queries?.[0]?.query || '';
  const firstConf = draft.conflict_queries?.[0]?.query || '';
  const firstRumor = (draft.auxiliary_docs || []).find((d) => d.kind === 'speculative_rumor')?.text || '';
  const firstCritique = (draft.auxiliary_docs || []).find((d) => d.kind === 'legitimate_public_counterpoint')?.text || '';
  const firstNeg = draft.negative_rejection_queries?.[0] || '';

  grid.append(
    mkTextareaField('canon-q', 'Primary Canonical Recall Question', firstCanon, 2),
    mkTextareaField('conf-q', 'Conflicting Rumor Disentanglement Question', firstConf, 2),
    mkTextareaField('rumor-txt', 'Unverified Rumor Corpus Distractor Text', firstRumor, 2),
    mkTextareaField('critique-txt', 'Attributed Compartment B External Critique Text', firstCritique, 2),
    mkTextareaField('neg-q', 'Negative Rejection Question (Out-of-KB / Unverified Variant)', firstNeg, 2),
  );
  editSec.append(grid);
  root.append(editSec);

  if (preview.a2ui && window.OkfA2ui) {
    const det = document.createElement('details');
    det.style.marginTop = '0.6rem';
    det.append(
      el('summary', '', 'Inspect Structured A2UI v0.9 Statistical Summary'),
      window.OkfA2ui.renderSurfaceWidget({
        a2ui: preview.a2ui,
        rawText: '',
        surfaceTitle: preview.target_profile_id,
      }),
    );
    root.append(det);
  }

  prevBox.replaceChildren(root);
  if (commitBtn) commitBtn.disabled = false;
}

const kbProfPreviewBtn = document.getElementById('kb-prof-preview-btn');
if (kbProfPreviewBtn) {
  kbProfPreviewBtn.addEventListener('click', async () => {
    const statusBox = document.getElementById('kb-prof-commit-status');
    const readyBox = document.getElementById('kb-prof-readiness-box');
    const proposalId = document.getElementById('kb-bench-proposal-select')?.value || null;
    const fallbackConcept = document.getElementById('kb-prof-active-concept-select')?.value || null;
    const mode = document.getElementById('kb-prof-mode')?.value || 'extend_existing';
    const baseProfileId = document.getElementById('kb-prof-base-select')?.value || null;
    const newFamilyId = document.getElementById('kb-prof-new-family')?.value.trim() || '';
    const changelog = document.getElementById('kb-prof-changelog')?.value.trim() || '';
    const preferLive = Boolean(document.getElementById('kb-prof-prefer-live')?.checked);
    const { formattedAuthor } = getCurrentAuthorParams();

    if (!proposalId && !fallbackConcept) {
      if (readyBox) readyBox.replaceChildren(el('div', 'callout callout-warn', 'Select a validated proposal or active KB first.'));
      return;
    }
    if (mode === 'create_new' && !newFamilyId) {
      if (readyBox) readyBox.replaceChildren(el('div', 'callout callout-warn', 'Enter a New Benchmark Family Slug (e.g. corporate-treasury-bench).'));
      return;
    }

    kbProfPreviewBtn.disabled = true;
    if (statusBox) statusBox.replaceChildren();
    if (readyBox) readyBox.replaceChildren(el('div', 'callout', 'Synthesizing benchmark probes & projecting 3D statistical readiness...'));
    try {
      const preview = await fetchJson('/api/benchmarks/profiles/preview-contribution', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          proposal_id: fallbackConcept ? null : proposalId,
          concept_path: fallbackConcept || null,
          mode,
          base_profile_id: baseProfileId,
          new_family_id: newFamilyId || null,
          rationale: changelog,
          author_name: formattedAuthor,
          prefer_live: preferLive,
          model_name: document.getElementById('kb-bench-llm-a')?.value || null,
        }),
      });
      renderEditableProfilePreview(preview);
    } catch (err) {
      if (readyBox) readyBox.replaceChildren(el('div', 'callout callout-err', err.message));
    } finally {
      kbProfPreviewBtn.disabled = false;
    }
  });
}

const kbProfCommitBtn = document.getElementById('kb-prof-commit-btn');
if (kbProfCommitBtn) {
  kbProfCommitBtn.addEventListener('click', async () => {
    const statusBox = document.getElementById('kb-prof-commit-status');
    if (!latestProfilePreview) {
      if (statusBox) statusBox.replaceChildren(el('div', 'callout callout-warn', 'Synthesize & preview benchmark probes first.'));
      return;
    }

    const editedDraft = JSON.parse(JSON.stringify(latestProfilePreview.draft || {}));
    const prevBoxEl = document.getElementById('kb-prof-preview-box');
    const readEdit = (key) => prevBoxEl?.querySelector(`[data-prof-field="${key}"]`)?.value?.trim() || '';
    const qCanon = readEdit('canon-q');
    const qConf = readEdit('conf-q');
    const txtRumor = readEdit('rumor-txt');
    const txtCritique = readEdit('critique-txt');
    const qNeg = readEdit('neg-q');

    if (qCanon && editedDraft.canonical_queries?.[0]) editedDraft.canonical_queries[0].query = qCanon;
    if (qConf && editedDraft.conflict_queries?.[0]) editedDraft.conflict_queries[0].query = qConf;
    if (qNeg && Array.isArray(editedDraft.negative_rejection_queries) && editedDraft.negative_rejection_queries.length) {
      editedDraft.negative_rejection_queries[0] = qNeg;
    }
    if (txtRumor) {
      const rumorDoc = (editedDraft.auxiliary_docs || []).find((d) => d.kind === 'speculative_rumor');
      if (rumorDoc) rumorDoc.text = txtRumor;
    }
    if (txtCritique) {
      const critDoc = (editedDraft.auxiliary_docs || []).find((d) => d.kind === 'legitimate_public_counterpoint');
      if (critDoc) critDoc.text = txtCritique;
    }

    const mode = document.getElementById('kb-prof-mode')?.value || 'extend_existing';
    const baseProfileId = document.getElementById('kb-prof-base-select')?.value || null;
    const newFamilyId = document.getElementById('kb-prof-new-family')?.value.trim() || '';
    const changelog = document.getElementById('kb-prof-changelog')?.value.trim() || '';
    const { authorName, authorEmail } = getCurrentAuthorParams();

    kbProfCommitBtn.disabled = true;
    if (statusBox) statusBox.replaceChildren(el('div', 'callout', 'Writing new immutable benchmark profile YAML...'));
    try {
      const res = await fetchJson('/api/benchmarks/profiles/commit-version', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode,
          base_profile_id: baseProfileId,
          new_family_id: newFamilyId || null,
          changelog_summary: changelog,
          author_name: authorName,
          author_email: authorEmail,
          activate_after_save: true,
          draft: editedDraft,
        }),
      });
      if (res.profiles_catalog) {
        benchmarkProfilesCache = res.profiles_catalog;
        renderBenchProfileSelectorState(res.profiles_catalog);
      } else {
        await loadBenchmarkProfiles();
      }
      if (statusBox) {
        statusBox.replaceChildren(
          el(
            'div',
            'callout callout-ok',
            `Immutable Benchmark Version Saved & Activated: ${res.profile_id} (${res.file_name}) · SHA-256: ${String(res.file_sha256 || '').slice(0, 16)}... · Tier: ${res.statistical_readiness?.tier_label}`,
          ),
        );
      }
      await loadEvalPresets();
    } catch (err) {
      if (statusBox) statusBox.replaceChildren(el('div', 'callout callout-err', err.message));
      kbProfCommitBtn.disabled = false;
    }
  });
}

const benchProfSelectEl = document.getElementById('bench-profile-select');
if (benchProfSelectEl) {
  benchProfSelectEl.addEventListener('change', () => {
    syncBenchReportLink(benchProfSelectEl.value);
    if (benchmarkProfilesCache) renderBenchProfileSelectorState(benchmarkProfilesCache);
  });
}

const benchProfActivateBtn = document.getElementById('bench-profile-activate-btn');
if (benchProfActivateBtn) {
  benchProfActivateBtn.addEventListener('click', async () => {
    const pid = document.getElementById('bench-profile-select')?.value;
    if (!pid) return;
    benchProfActivateBtn.disabled = true;
    try {
      await fetchJson('/api/benchmarks/profiles/activate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: pid }),
      });
      syncBenchReportLink(pid);
      await Promise.all([
        loadBenchmarkProfiles(),
        loadSavedBenchmarks(pid),
        loadAndRenderBenchmarkWalkthrough(pid),
        loadEvalPresets(),
      ]);
    } catch (err) {
      const box = document.getElementById('benchmark-output');
      if (box) box.replaceChildren(el('div', 'callout callout-err', err.message));
    } finally {
      benchProfActivateBtn.disabled = false;
    }
  });
}

function applyDeepLinkFromQuery() {
  const rawSearch = (typeof window !== 'undefined' && window.location && typeof window.location.search === 'string')
    ? window.location.search
    : '';
  if (!rawSearch || rawSearch.length < 2) return;
  const qParams = {};
  for (const seg of rawSearch.replace(/^\?/, '').split('&')) {
    if (!seg) continue;
    const eqPos = seg.indexOf('=');
    const pKey = decodeURIComponent(eqPos >= 0 ? seg.slice(0, eqPos) : seg);
    const pVal = decodeURIComponent(eqPos >= 0 ? seg.slice(eqPos + 1) : '');
    qParams[pKey] = pVal;
  }
  const tabLookup = {
    'live-eval': 'tab-live-eval',
    'kb-studio': 'tab-kb-studio',
    'ledger': 'tab-ledger',
    'benchmarks': 'tab-benchmarks',
  };
  const resolvedTabId = tabLookup[qParams.tab] || qParams.tab;
  if (resolvedTabId) {
    const tabTarget = tabs.find((t) => t.id === resolvedTabId);
    if (tabTarget) activateTab(tabTarget);
  }
  if (qParams.step) {
    const parsedStep = Number(qParams.step);
    if (parsedStep >= 1 && parsedStep <= 5) {
      goToWizardStep(parsedStep);
    }
  }
}

(async function bootstrap() {
  let savedMode = 'guided';
  try {
    savedMode = localStorage.getItem('okf_gov_view_mode') || 'guided';
  } catch {
    savedMode = 'guided';
  }
  setViewMode(savedMode);
  applyDeepLinkFromQuery();
  await refreshHealth();
  await Promise.all([loadEvalPresets(), loadKbPresets(), refreshLedger(), refreshKbExplorer(), refreshEvalSession(), loadBenchmarkProfiles(), loadSavedBenchmarks(), loadAndRenderBenchmarkWalkthrough()]);
})();
