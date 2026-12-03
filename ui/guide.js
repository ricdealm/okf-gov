(function initOkfGovGuide() {
  'use strict';

  const TAB_SLUG_TO_ID = {
    problem: 'tab-guide-problem',
    arch: 'tab-guide-arch',
    architecture: 'tab-guide-arch',
    bench: 'tab-guide-bench',
    benchmark: 'tab-guide-bench',
    kb: 'tab-guide-kb',
    onboarding: 'tab-guide-kb',
  };

  const TAB_ID_TO_SLUG = {
    'tab-guide-problem': 'problem',
    'tab-guide-arch': 'arch',
    'tab-guide-bench': 'bench',
    'tab-guide-kb': 'kb',
  };

  const TAB_DISPLAY_NAMES = {
    'tab-guide-problem': '1. Problem & Research',
    'tab-guide-arch': '2. Technical Architecture',
    'tab-guide-bench': '3. Benchmark Guide',
    'tab-guide-kb': '4. KB Onboarding',
  };

  const tablistEl = document.getElementById('guide-tablist');
  const guideTabs = tablistEl ? Array.from(tablistEl.querySelectorAll('[role="tab"]')) : [];
  const guidePanels = Array.from(document.querySelectorAll('[role="tabpanel"]'));
  const tocTitleEl = document.getElementById('guide-toc-title');
  const tocListEl = document.getElementById('guide-toc-list');

  const guidedBtn = document.getElementById('guide-mode-guided-btn');
  const technicalBtn = document.getElementById('guide-mode-technical-btn');

  const searchInputEl = document.getElementById('guide-search-input');
  const searchClearBtn = document.getElementById('guide-search-clear-btn');
  const quickChipsEl = document.getElementById('guide-quick-chips');
  const searchResultsEl = document.getElementById('guide-search-results');

  const modalBackdropEl = document.getElementById('guide-code-modal');
  const modalTitleEl = document.getElementById('guide-modal-title');
  const modalBodyEl = document.getElementById('guide-modal-body');
  const modalWrapBtn = document.getElementById('guide-modal-wrap-btn');
  const modalCopyBtn = document.getElementById('guide-modal-copy-btn');
  const modalCloseBtn = document.getElementById('guide-modal-close-btn');

  let activeTocObserver = null;
  let modalPreEl = null;
  let modalWrapOn = true;
  let indexedSections = [];

  function createEl(tag, className, textValue) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (textValue !== undefined && textValue !== null) {
      node.textContent = String(textValue);
    }
    return node;
  }

  /* =========================================================================
     VIEW MODE SYNC (Guided View <-> Technical Deep-Dive)
     ========================================================================= */
  function setGuideViewMode(mode) {
    const normalized = mode === 'technical' ? 'technical' : 'guided';
    document.body.dataset.viewMode = normalized;
    if (guidedBtn) guidedBtn.setAttribute('aria-pressed', String(normalized === 'guided'));
    if (technicalBtn) technicalBtn.setAttribute('aria-pressed', String(normalized === 'technical'));
    try {
      localStorage.setItem('okf_gov_view_mode', normalized);
    } catch {
      // ignore storage errors
    }
    const openTech = normalized === 'technical';
    for (const det of document.querySelectorAll('details.tech-drawer')) {
      det.open = openTech;
    }
  }

  if (guidedBtn) guidedBtn.addEventListener('click', () => setGuideViewMode('guided'));
  if (technicalBtn) technicalBtn.addEventListener('click', () => setGuideViewMode('technical'));

  /* =========================================================================
     STICKY TOC BUILDER & SCROLL-SPY
     ========================================================================= */
  function setActiveTocLink(headingId) {
    if (!tocListEl) return;
    for (const link of tocListEl.querySelectorAll('a.toc-link')) {
      const targetId = (link.getAttribute('href') || '').replace(/^#/, '');
      link.classList.toggle('active', targetId === headingId);
    }
  }

  function rebuildTocForPanel(panelEl, tabId) {
    if (!tocListEl) return;
    if (activeTocObserver) {
      activeTocObserver.disconnect();
      activeTocObserver = null;
    }
    tocListEl.replaceChildren();
    if (tocTitleEl) {
      tocTitleEl.textContent = TAB_DISPLAY_NAMES[tabId] || 'On This Tab';
    }
    if (!panelEl) return;

    const headings = Array.from(panelEl.querySelectorAll('h2[id], h3[id]'));
    const listRoot = createEl('ul', 'toc-list');

    for (const h of headings) {
      const li = createEl('li', '');
      const cls = h.tagName === 'H3' ? 'toc-link toc-sub' : 'toc-link';
      const anchor = createEl('a', cls, h.textContent.trim());
      anchor.href = `#${h.id}`;
      anchor.addEventListener('click', (ev) => {
        ev.preventDefault();
        h.scrollIntoView({ behavior: 'smooth', block: 'start' });
        setActiveTocLink(h.id);
      });
      li.append(anchor);
      listRoot.append(li);
    }
    tocListEl.append(listRoot);

    if (headings.length > 0) {
      setActiveTocLink(headings[0].id);
    }

    if (typeof IntersectionObserver !== 'undefined' && headings.length > 0) {
      activeTocObserver = new IntersectionObserver(
        (entries) => {
          const visible = entries.find((e) => e.isIntersecting);
          if (visible && visible.target && visible.target.id) {
            setActiveTocLink(visible.target.id);
          }
        },
        { rootMargin: '-80px 0px -65% 0px', threshold: 0.05 },
      );
      for (const h of headings) {
        activeTocObserver.observe(h);
      }
    }
  }

  /* =========================================================================
     4-TAB ACCESSIBLE CONTROLLER + URL SYNC
     ========================================================================= */
  function activateGuideTab(targetTab, syncUrl) {
    if (!targetTab) return;
    let activePanel = null;
    for (const tab of guideTabs) {
      const isActive = tab === targetTab;
      tab.setAttribute('aria-selected', String(isActive));
      tab.tabIndex = isActive ? 0 : -1;
    }
    for (const panel of guidePanels) {
      const matches = panel.getAttribute('aria-labelledby') === targetTab.id;
      panel.hidden = !matches;
      if (matches) activePanel = panel;
    }
    rebuildTocForPanel(activePanel, targetTab.id);

    if (syncUrl && typeof window !== 'undefined' && window.history && typeof window.history.replaceState === 'function') {
      const slug = TAB_ID_TO_SLUG[targetTab.id] || 'problem';
      try {
        const nextUrl = `${window.location.pathname}?tab=${encodeURIComponent(slug)}`;
        window.history.replaceState(null, '', nextUrl);
      } catch {
        // ignore URL update restrictions
      }
    }
  }

  if (tablistEl) {
    tablistEl.addEventListener('click', (e) => {
      const btn = e.target.closest('[role="tab"]');
      if (btn) activateGuideTab(btn, true);
    });

    tablistEl.addEventListener('keydown', (e) => {
      const idx = guideTabs.indexOf(document.activeElement);
      if (idx < 0) return;
      let nextIdx = -1;
      if (e.key === 'ArrowRight') nextIdx = (idx + 1) % guideTabs.length;
      else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + guideTabs.length) % guideTabs.length;
      else if (e.key === 'Home') nextIdx = 0;
      else if (e.key === 'End') nextIdx = guideTabs.length - 1;
      if (nextIdx >= 0) {
        e.preventDefault();
        guideTabs[nextIdx].focus();
        activateGuideTab(guideTabs[nextIdx], true);
      }
    });
  }

  function applyInitialTabFromUrl() {
    const rawSearch = (typeof window !== 'undefined' && window.location && typeof window.location.search === 'string')
      ? window.location.search
      : '';
    let initialTab = guideTabs[0] || null;
    if (rawSearch && rawSearch.length > 1) {
      for (const seg of rawSearch.replace(/^\?/, '').split('&')) {
        const eqIdx = seg.indexOf('=');
        const k = decodeURIComponent(eqIdx >= 0 ? seg.slice(0, eqIdx) : seg);
        const v = decodeURIComponent(eqIdx >= 0 ? seg.slice(eqIdx + 1) : '');
        if (k === 'tab') {
          const resolvedId = TAB_SLUG_TO_ID[v] || v;
          const matched = guideTabs.find((t) => t.id === resolvedId);
          if (matched) initialTab = matched;
        }
      }
    }
    if (initialTab) {
      activateGuideTab(initialTab, false);
    }
  }

  /* =========================================================================
     CROSS-TAB TECHNICAL KEYWORD SEARCH
     ========================================================================= */
  function buildSearchIndex() {
    indexedSections = [];
    for (const panel of guidePanels) {
      const tabId = panel.getAttribute('aria-labelledby') || '';
      const tabLabel = TAB_DISPLAY_NAMES[tabId] || 'Guide';
      for (const card of panel.querySelectorAll('[data-guide-section]')) {
        const heading = card.querySelector('h2[id], h3[id]');
        if (!heading) continue;
        const title = heading.textContent.trim();
        const rawText = (card.textContent || '').replace(/\s+/g, ' ').trim();
        indexedSections.push({
          tabId,
          tabLabel,
          headingId: heading.id,
          headingEl: heading,
          cardEl: card,
          title,
          rawText,
          lowerText: rawText.toLowerCase(),
        });
      }
    }
  }

  function extractSnippet(rawText, queryLower) {
    const pos = rawText.toLowerCase().indexOf(queryLower);
    if (pos < 0) return rawText.slice(0, 140) + (rawText.length > 140 ? '...' : '');
    const start = Math.max(0, pos - 48);
    const end = Math.min(rawText.length, pos + queryLower.length + 96);
    return (start > 0 ? '...' : '') + rawText.slice(start, end) + (end < rawText.length ? '...' : '');
  }

  function runGuideSearch(rawQuery) {
    if (!searchResultsEl) return;
    const q = String(rawQuery || '').trim();
    if (searchClearBtn) searchClearBtn.hidden = q.length === 0;
    if (!q) {
      searchResultsEl.hidden = true;
      searchResultsEl.replaceChildren();
      return;
    }
    const qLow = q.toLowerCase();
    const hits = indexedSections.filter((sec) => sec.lowerText.includes(qLow));
    searchResultsEl.hidden = false;
    searchResultsEl.replaceChildren();

    if (hits.length === 0) {
      searchResultsEl.append(
        createEl('div', 'small-note', `No sections matched "${q}". Try keywords like Ed25519, Algorithm 1, CEL, RAGAS, Model Armor, or okf-gov.`),
      );
      return;
    }

    const headerNote = createEl('div', 'small-note', `Found ${hits.length} matching section(s) across all 4 tabs:`);
    headerNote.style.marginBottom = '0.45rem';
    searchResultsEl.append(headerNote);

    for (const hit of hits) {
      const btn = createEl('button', 'guide-search-item');
      btn.type = 'button';
      const head = createEl('div', 'guide-search-item-head');
      head.append(createEl('span', '', hit.title), createEl('span', 'badge badge-primary', hit.tabLabel));
      const snip = createEl('div', 'guide-search-item-snippet', extractSnippet(hit.rawText, qLow));
      btn.append(head, snip);

      btn.addEventListener('click', () => {
        const targetTab = guideTabs.find((t) => t.id === hit.tabId);
        if (targetTab) activateGuideTab(targetTab, true);
        hit.headingEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        setActiveTocLink(hit.headingId);
        hit.cardEl.classList.remove('guide-section-highlight');
        void hit.cardEl.offsetWidth;
        hit.cardEl.classList.add('guide-section-highlight');
      });
      searchResultsEl.append(btn);
    }
  }

  if (searchInputEl) {
    searchInputEl.addEventListener('input', (e) => runGuideSearch(e.target.value));
  }
  if (searchClearBtn) {
    searchClearBtn.addEventListener('click', () => {
      if (searchInputEl) searchInputEl.value = '';
      runGuideSearch('');
      if (searchInputEl) searchInputEl.focus();
    });
  }
  if (quickChipsEl) {
    quickChipsEl.addEventListener('click', (e) => {
      const chip = e.target.closest('[data-search-term]');
      if (!chip || !searchInputEl) return;
      const term = chip.getAttribute('data-search-term') || '';
      searchInputEl.value = term;
      runGuideSearch(term);
    });
  }

  /* =========================================================================
     CODE CARD COPY & EXPAND MODAL
     ========================================================================= */
  function openCodeModal(titleText, codeText) {
    if (!modalBackdropEl || !modalBodyEl) return;
    if (modalTitleEl) modalTitleEl.textContent = titleText || 'Code & Artifact Inspector';
    modalBodyEl.replaceChildren();
    modalPreEl = createEl('pre', 'code-box modal-code-pre', codeText || '');
    modalWrapOn = true;
    modalPreEl.style.whiteSpace = 'pre-wrap';
    if (modalWrapBtn) modalWrapBtn.textContent = 'Wrap Lines: ON';
    modalBodyEl.append(modalPreEl);
    modalBackdropEl.hidden = false;
  }

  function closeCodeModal() {
    if (modalBackdropEl) modalBackdropEl.hidden = true;
  }

  if (modalWrapBtn) {
    modalWrapBtn.addEventListener('click', () => {
      modalWrapOn = !modalWrapOn;
      modalWrapBtn.textContent = `Wrap Lines: ${modalWrapOn ? 'ON' : 'OFF'}`;
      if (modalPreEl) modalPreEl.style.whiteSpace = modalWrapOn ? 'pre-wrap' : 'pre';
    });
  }

  if (modalCopyBtn) {
    modalCopyBtn.addEventListener('click', async () => {
      if (!modalPreEl || !navigator.clipboard) return;
      try {
        await navigator.clipboard.writeText(modalPreEl.textContent || '');
        const prev = modalCopyBtn.textContent;
        modalCopyBtn.textContent = 'Copied!';
        setTimeout(() => { modalCopyBtn.textContent = prev; }, 1200);
      } catch {
        // ignore clipboard denial
      }
    });
  }

  if (modalCloseBtn) modalCloseBtn.addEventListener('click', closeCodeModal);
  if (modalBackdropEl) {
    modalBackdropEl.addEventListener('click', (e) => {
      if (e.target === modalBackdropEl) closeCodeModal();
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modalBackdropEl && !modalBackdropEl.hidden) {
      closeCodeModal();
    }
  });

  document.addEventListener('click', async (e) => {
    const actionBtn = e.target.closest('[data-code-action]');
    if (!actionBtn) return;
    const card = actionBtn.closest('.code-card');
    if (!card) return;
    const pre = card.querySelector('pre');
    const titleEl = card.querySelector('.code-card-title');
    const codeText = pre ? pre.textContent : '';
    const action = actionBtn.getAttribute('data-code-action');

    if (action === 'copy') {
      try {
        if (navigator.clipboard) await navigator.clipboard.writeText(codeText);
        const orig = actionBtn.textContent;
        actionBtn.textContent = 'Copied!';
        setTimeout(() => { actionBtn.textContent = orig; }, 1200);
      } catch {
        // ignore clipboard error
      }
    } else if (action === 'expand') {
      openCodeModal(titleEl ? titleEl.textContent : 'Code Snippet', codeText);
    }
  });

  /* =========================================================================
     LIVE WORKSPACE & APPENDIX A HYDRATION (ZERO HARDCODING)
     ========================================================================= */
  async function safeFetchJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  async function hydrateLiveWorkspace() {
    const badgeEl = document.getElementById('guide-live-badge');
    const stripEl = document.getElementById('guide-telemetry-strip');
    const manifestEl = document.getElementById('live-artifact-manifest');
    const conceptEl = document.getElementById('live-artifact-concept');
    const logEl = document.getElementById('live-artifact-log');
    const ledgerEl = document.getElementById('live-artifact-ledger');

    const fallbackManifest = JSON.stringify(
      {
        canonical_domain: 'knowledge.acme-corp.org',
        keys: [
          {
            key_id: 'key-steward-primary',
            algorithm: 'Ed25519',
            role_scope: 'Tier B Steward',
            public_key: 'z6Mk...(derived-on-init)',
            revoked_at: null,
          },
          {
            key_id: 'key-ci-structural',
            algorithm: 'Ed25519',
            role_scope: 'Tier A Structural Maintenance Only',
            public_key: 'z6Mk...(derived-on-init)',
            revoked_at: null,
          },
        ],
      },
      null,
      2,
    );

    const fallbackConcept = [
      '---',
      'type: Enterprise Product Policy',
      'title: Treasury Liquidity Reserve Policy',
      'status: active',
      'stale_after: 2027-06-01T00:00:00Z',
      'generated: okf-gov-ingestion-skill',
      'verified: steward-board@acme-corp.org',
      '---',
      '',
      '## Treasury Liquidity Reserve Policy',
      '',
      '* **Minimum Liquidity Ratio:** 1.35',
    ].join('\n');

    const fallbackLog = '# Revision History Log\n\n* **2026-12-01** | `policies/treasury_reserve_policy.md` | Initial Steward-signed release.';

    const fallbackLedger = JSON.stringify(
      {
        delta_id: 'delta-2026-12-01-0001',
        concept_path: 'policies/treasury_reserve_policy.md',
        delta_type: 'upsert',
        effective_from: '2026-12-01T10:00:00Z',
        recorded_at: '2026-12-01T10:05:00Z',
        epistemic_status: 'asserted',
        governance_tier: 'Tier B',
        signing_key_id: 'key-steward-primary',
        delta_sha256: '5cf64d29...',
        ed25519_signature: '6fe64b35...',
      },
      null,
      2,
    );

    try {
      const [health, ledgerData, conceptsData, benchData] = await Promise.all([
        safeFetchJson('/api/health'),
        safeFetchJson('/api/ledger').catch(() => null),
        safeFetchJson('/api/kb/concepts').catch(() => null),
        safeFetchJson('/api/benchmarks').catch(() => null),
      ]);

      if (badgeEl) {
        badgeEl.className = 'badge badge-ok';
        badgeEl.textContent = `Connected \u00b7 ${health.canonical_domain || 'Active Workspace'}`;
      }

      if (stripEl) {
        stripEl.replaceChildren();
        const llm = health.llm_config || {};
        const keys = health.active_keys || {};
        const pills = [
          `Domain: ${health.canonical_domain || 'configured'}`,
          `Steward: ${health.steward_id || 'configured'}`,
          `Tier B Key: ${keys.tier_b_key_id || 'none'}`,
          `LLM: ${llm.model || llm.live_provider || 'configured'}`,
          `Guardrail: ${llm.prompt_guard?.provider || 'local_heuristic'}`,
        ];
        if (benchData && benchData.profile_id) {
          const h1 = benchData.h1_validated ? 'H1 PASS' : 'H1 PENDING';
          const h2 = benchData.h2_validated ? 'H2 PASS' : 'H2 PENDING';
          pills.push(`Benchmark: ${benchData.profile_id} v${benchData.profile_version || 1} (${h1} / ${h2})`);
        }
        for (const text of pills) {
          stripEl.append(createEl('span', 'badge badge-neutral', text));
        }
      }

      if (manifestEl) {
        manifestEl.textContent = ledgerData?.manifest
          ? JSON.stringify(ledgerData.manifest, null, 2)
          : fallbackManifest;
      }
      if (logEl) {
        logEl.textContent = ledgerData?.log_markdown || fallbackLog;
      }
      if (ledgerEl) {
        const deltas = ledgerData?.deltas || [];
        ledgerEl.textContent = deltas.length > 0
          ? JSON.stringify(deltas[deltas.length - 1], null, 2)
          : fallbackLedger;
      }

      if (conceptEl) {
        const firstPath = conceptsData?.concepts?.[0]?.path || health.default_concept_path;
        if (firstPath) {
          const detail = await safeFetchJson(`/api/kb/concepts?path=${encodeURIComponent(firstPath)}`).catch(() => null);
          conceptEl.textContent = detail?.markdown || fallbackConcept;
        } else {
          conceptEl.textContent = fallbackConcept;
        }
      }
    } catch {
      if (badgeEl) {
        badgeEl.className = 'badge badge-warn';
        badgeEl.textContent = 'Static Guide Mode (Offline)';
      }
      if (stripEl) {
        stripEl.replaceChildren(
          createEl('span', 'badge badge-neutral', 'Start FastAPI server to inspect live workspace configuration & Appendix A artifacts.'),
        );
      }
      if (manifestEl) manifestEl.textContent = fallbackManifest;
      if (conceptEl) conceptEl.textContent = fallbackConcept;
      if (logEl) logEl.textContent = fallbackLog;
      if (ledgerEl) ledgerEl.textContent = fallbackLedger;
    }
  }

  /* =========================================================================
     BOOTSTRAP
     ========================================================================= */
  let savedMode = 'guided';
  try {
    savedMode = localStorage.getItem('okf_gov_view_mode') || 'guided';
  } catch {
    savedMode = 'guided';
  }
  setGuideViewMode(savedMode);
  buildSearchIndex();
  applyInitialTabFromUrl();
  hydrateLiveWorkspace();
})();
