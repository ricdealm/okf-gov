/**
 * OKF-Gov Studio — Trusted Google A2UI (v0.9) Client DOM Renderer
 * Processes declarative createSurface / updateComponents / updateDataModel envelopes
 * using zero-innerHTML XSS-safe DOM APIs bound to the OKF-Gov A2UI component catalog.
 */
(function (globalScope) {
  'use strict';

  function domEl(tag, className, textContent) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (textContent !== undefined && textContent !== null) {
      node.textContent = String(textContent);
    }
    return node;
  }

  /**
   * Recursive inline formatter supporting nested bold/italic (**Fee (*Tarifa*)**),
   * inline code (`12 meses`), and Markdown links ([Title](../path.md)).
   */
  function appendInlineFormatted(parentEl, text) {
    const src = String(text ?? '');
    const tokenRe = /`([^`\n]+)`|\*\*((?:(?!\*\*).)+?)\*\*|\*([^*\n]+?)\*|\[([^\]\n]+)\]\(([^)\n]+)\)/g;
    let lastIdx = 0;
    let match;
    while ((match = tokenRe.exec(src)) !== null) {
      if (match.index > lastIdx) {
        parentEl.append(document.createTextNode(src.slice(lastIdx, match.index)));
      }
      if (match[1] !== undefined) {
        parentEl.append(domEl('code', 'md-inline-code', match[1]));
      } else if (match[2] !== undefined) {
        const strongEl = document.createElement('strong');
        appendInlineFormatted(strongEl, match[2]);
        parentEl.append(strongEl);
      } else if (match[3] !== undefined) {
        const emEl = document.createElement('em');
        appendInlineFormatted(emEl, match[3]);
        parentEl.append(emEl);
      } else if (match[4] !== undefined) {
        const chip = domEl('span', 'a2ui-link-chip');
        chip.append(domEl('span', 'a2ui-link-label', match[4]));
        chip.append(domEl('code', 'a2ui-link-href', match[5]));
        parentEl.append(chip);
      }
      lastIdx = tokenRe.lastIndex;
    }
    if (lastIdx < src.length) {
      parentEl.append(document.createTextNode(src.slice(lastIdx)));
    }
  }

  function resolvePointer(dataModel, pointerExpr) {
    if (!pointerExpr || typeof pointerExpr !== 'string') return undefined;
    let clean = pointerExpr.trim();
    if (clean.startsWith('{') && clean.endsWith('}')) {
      clean = clean.slice(1, -1).trim();
    }
    if (!clean.startsWith('/')) return undefined;
    const parts = clean
      .slice(1)
      .split('/')
      .filter((p) => p !== '')
      .map((p) => p.replace(/~1/g, '/').replace(/~0/g, '~'));
    let cur = dataModel;
    for (const part of parts) {
      if (cur && typeof cur === 'object' && part in cur) {
        cur = cur[part];
      } else {
        return undefined;
      }
    }
    return cur;
  }

  function splitPipeRow(rowStr) {
    let s = String(rowStr || '').trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|')) s = s.slice(0, -1);
    return s.split('|').map((c) => c.trim());
  }

  function isTableSeparatorCells(cells) {
    const nonEmpty = cells.map((c) => c.replace(/\s+/g, '')).filter(Boolean);
    return nonEmpty.length >= 2 && nonEmpty.every((c) => /^:?-{2,}:?$/.test(c));
  }

  function buildFallbackCodeBox(text, label) {
    if (typeof globalScope.makeCodeBox === 'function') {
      return globalScope.makeCodeBox(text, label, { wrap: true });
    }
    const wrap = domEl('div', 'code-box-wrap');
    wrap.append(domEl('div', 'code-box-toolbar', label || 'Code'));
    wrap.append(domEl('pre', 'code-box soft-wrap', text || ''));
    return wrap;
  }

  /**
   * Lightweight client-side A2UI v0.9 compiler fallback if older cached session data lacks server `a2ui`.
   */
  function compileFallbackTextSurface(rawText, surfaceId = 'client-fallback-surface') {
    const lines = String(rawText || '').replace(/\r\n/g, '\n').split('\n');
    const components = [];
    const rootChildren = [];
    const dataModel = { tables: {}, kv_groups: {}, lists: {}, codes: {} };
    let seq = 0;
    const nextId = (prefix) => {
      seq += 1;
      return `${prefix}_${seq}`;
    };

    let currentCard = null;
    const addComp = (comp, insideCard = true) => {
      components.push(comp);
      if (insideCard && currentCard) currentCard.children.push(comp.id);
      else rootChildren.push(comp.id);
    };
    const startCard = (title, tone = 'default') => {
      const id = nextId('sec');
      currentCard = { id, component: 'Card', title, tone, children: [], collapsible: false, defaultOpen: true };
      components.push(currentCard);
      rootChildren.push(id);
    };

    const sepLineRe = /^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*(?::?-{2,}:?\s*)?\|?\s*$/;
    let i = 0;
    while (i < lines.length) {
      const rawLine = lines[i];
      const t = rawLine.trim();
      if (!t) {
        i += 1;
        continue;
      }

      if (t.startsWith('```')) {
        const lang = t.slice(3).trim();
        const buf = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith('```')) {
          buf.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        const cKey = `c${Object.keys(dataModel.codes).length + 1}`;
        dataModel.codes[cKey] = buf.join('\n');
        addComp({ id: nextId('code'), component: 'CodeSurface', label: lang ? `Code (${lang})` : 'Code Snippet', codePath: `/codes/${cKey}`, wrap: true });
        continue;
      }

      const squashedM = /\|(?:\s*:?-{2,}:?\s*\|){2,}/.test(t) && !sepLineRe.test(t);
      if (squashedM) {
        const segs = t.split(/\|\s*\|/).map((s) => s.trim()).filter(Boolean);
        const sepIdx = segs.findIndex((s) => isTableSeparatorCells(splitPipeRow(s)));
        if (sepIdx > 0) {
          const cols = splitPipeRow(segs[sepIdx - 1]);
          const rows = segs.slice(sepIdx + 1).map(splitPipeRow).filter((r) => r.some(Boolean));
          const tKey = `t${Object.keys(dataModel.tables).length + 1}`;
          dataModel.tables[tKey] = { rows };
          addComp({ id: nextId('tbl'), component: 'DataTable', caption: `Structured Table (${rows.length} rows)`, columns: cols, rowsPath: `/tables/${tKey}/rows`, expandable: true });
          i += 1;
          continue;
        }
      }

      if (t.includes('|') && i + 1 < lines.length && sepLineRe.test(lines[i + 1].trim())) {
        const cols = splitPipeRow(t);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().includes('|')) {
          if (!sepLineRe.test(lines[i].trim())) rows.push(splitPipeRow(lines[i].trim()));
          i += 1;
        }
        const tKey = `t${Object.keys(dataModel.tables).length + 1}`;
        dataModel.tables[tKey] = { rows };
        addComp({ id: nextId('tbl'), component: 'DataTable', caption: `Structured Table (${rows.length} rows)`, columns: cols, rowsPath: `/tables/${tKey}/rows`, expandable: true });
        continue;
      }

      if (/^[-*_]{3,}$/.test(t)) {
        currentCard = null;
        addComp({ id: nextId('div'), component: 'Divider' }, false);
        i += 1;
        continue;
      }

      const hM = t.match(/^(#{1,4})\s+(.+)$/);
      if (hM) {
        if (hM[1].length <= 3) startCard(hM[2].trim(), 'default');
        else addComp({ id: nextId('sub'), component: 'Text', text: hM[2].trim(), variant: 'subheading' });
        i += 1;
        continue;
      }

      if (/^[-*•+]\s+/.test(t)) {
        const items = [];
        while (i < lines.length && /^[-*•+]\s+/.test(lines[i].trim())) {
          items.push({ text: lines[i].trim().replace(/^[-*•+]\s+/, ''), children: [] });
          i += 1;
        }
        const lKey = `l${Object.keys(dataModel.lists).length + 1}`;
        dataModel.lists[lKey] = items;
        addComp({ id: nextId('lst'), component: 'List', ordered: false, itemsPath: `/lists/${lKey}` });
        continue;
      }

      const pLines = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s+|```|[-*_]{3,}$|[-*•+]\s+)/.test(lines[i].trim())) {
        pLines.push(lines[i].trim());
        i += 1;
      }
      addComp({ id: nextId('txt'), component: 'Text', text: pLines.join(' '), variant: 'body' });
    }

    const finalComps = [{ id: 'root', component: 'Column', gap: 'md', children: rootChildren }, ...components];
    return {
      version: 'v0.9',
      surface_id: surfaceId,
      catalog_id: 'urn:okf-gov:a2ui:catalog:v0.9',
      has_table: Object.keys(dataModel.tables).length > 0,
      recommend_spacious: Object.keys(dataModel.tables).length > 0 || String(rawText || '').length > 850,
      messages: [
        { version: 'v0.9', createSurface: { surfaceId, catalogId: 'urn:okf-gov:a2ui:catalog:v0.9' } },
        { version: 'v0.9', updateComponents: { surfaceId, components: finalComps } },
        { version: 'v0.9', updateDataModel: { surfaceId, path: '/', value: dataModel } },
      ],
    };
  }

  function renderDataTableComponent(comp, dataModel, options = {}) {
    const cols = Array.isArray(comp.columns) ? comp.columns : [];
    const rows = resolvePointer(dataModel, comp.rowsPath) || [];
    const wrapCard = domEl('div', 'a2ui-table-card');

    const headBar = domEl('div', 'a2ui-table-head');
    headBar.append(domEl('span', 'a2ui-table-caption', comp.caption || `Structured Table (${rows.length} rows)`));

    const buildHtmlTable = (isExpanded = false) => {
      const tbl = domEl('table', isExpanded ? 'a2ui-data-table expanded' : 'a2ui-data-table');
      const thead = document.createElement('thead');
      const trH = document.createElement('tr');
      for (const col of cols) {
        const th = document.createElement('th');
        appendInlineFormatted(th, col);
        trH.append(th);
      }
      thead.append(trH);

      const tbody = document.createElement('tbody');
      for (const r of rows) {
        const tr = document.createElement('tr');
        for (let cIdx = 0; cIdx < cols.length; cIdx += 1) {
          const td = document.createElement('td');
          appendInlineFormatted(td, Array.isArray(r) ? (r[cIdx] ?? '') : '');
          tr.append(td);
        }
        tbody.append(tr);
      }
      tbl.append(thead, tbody);
      return tbl;
    };

    if (comp.expandable !== false && typeof options.onExpandNode === 'function') {
      const expBtn = domEl('button', 'btn btn-outline btn-sm', '⤢ Expand Table');
      expBtn.type = 'button';
      expBtn.addEventListener('click', () => {
        const scrollWrap = domEl('div', 'a2ui-table-scroll expanded');
        scrollWrap.append(buildHtmlTable(true));
        options.onExpandNode({
          title: comp.caption || 'Expanded A2UI DataTable',
          node: scrollWrap,
          copyText: [cols.join(' | '), ...rows.map((r) => (Array.isArray(r) ? r.join(' | ') : ''))].join('\n'),
        });
      });
      headBar.append(expBtn);
    }

    const scrollBox = domEl('div', 'a2ui-table-scroll');
    scrollBox.append(buildHtmlTable(false));
    wrapCard.append(headBar, scrollBox);
    return wrapCard;
  }

  function renderComponentNode(compId, compMap, dataModel, options = {}, visited = new Set()) {
    if (!compId || visited.has(compId)) return document.createDocumentFragment();
    const comp = compMap[compId];
    if (!comp) return document.createDocumentFragment();
    const nextVisited = new Set(visited);
    nextVisited.add(compId);

    const kind = comp.component;
    if (kind === 'Column') {
      const col = domEl('div', `a2ui-column a2ui-gap-${comp.gap || 'md'}`);
      for (const cid of comp.children || []) {
        col.append(renderComponentNode(cid, compMap, dataModel, options, nextVisited));
      }
      return col;
    }

    if (kind === 'Row') {
      const row = domEl('div', comp.wrap === false ? 'a2ui-row nowrap' : 'a2ui-row');
      for (const cid of comp.children || []) {
        row.append(renderComponentNode(cid, compMap, dataModel, options, nextVisited));
      }
      return row;
    }

    if (kind === 'Card') {
      const tone = comp.tone || 'default';
      if (comp.collapsible) {
        const det = domEl('details', `a2ui-section-card tone-${tone}`);
        det.open = comp.defaultOpen !== false;
        det.append(domEl('summary', 'a2ui-card-summary', comp.title || 'Section'));
        const body = domEl('div', 'a2ui-card-body');
        for (const cid of comp.children || []) {
          body.append(renderComponentNode(cid, compMap, dataModel, options, nextVisited));
        }
        det.append(body);
        return det;
      }
      const card = domEl('section', `a2ui-section-card tone-${tone}`);
      if (comp.title) {
        const head = domEl('div', 'a2ui-card-head');
        const hEl = domEl('h4', 'a2ui-card-title');
        appendInlineFormatted(hEl, comp.title);
        head.append(hEl);
        if (tone !== 'default') {
          head.append(domEl('span', `a2ui-tone-chip tone-${tone}`, tone.toUpperCase()));
        }
        card.append(head);
      }
      const body = domEl('div', 'a2ui-card-body');
      for (const cid of comp.children || []) {
        body.append(renderComponentNode(cid, compMap, dataModel, options, nextVisited));
      }
      card.append(body);
      return card;
    }

    if (kind === 'ProvenanceBanner') {
      const banner = domEl('div', 'a2ui-provenance-banner');
      banner.append(
        domEl('span', 'badge badge-ok', 'VERIFIED COMPARTMENT A'),
        ...(comp.domain ? [domEl('span', 'badge badge-neutral', `Source: ${comp.domain}`)] : []),
        ...(comp.deltaId ? [domEl('span', 'badge badge-neutral', `Delta: ${comp.deltaId}`)] : []),
        ...(comp.effectiveFrom ? [domEl('span', 'badge badge-neutral', `Effective: ${comp.effectiveFrom}`)] : []),
        ...(comp.steward ? [domEl('span', 'badge badge-neutral', `Steward: ${comp.steward}`)] : []),
      );
      return banner;
    }

    if (kind === 'DataTable') {
      return renderDataTableComponent(comp, dataModel, options);
    }

    if (kind === 'KeyValueGroup') {
      const items = resolvePointer(dataModel, comp.itemsPath) || [];
      const dl = domEl('dl', 'a2ui-kv-grid');
      for (const item of items) {
        const dt = domEl('dt', 'a2ui-kv-key');
        appendInlineFormatted(dt, item.key || '');
        const dd = domEl('dd', 'a2ui-kv-val');
        appendInlineFormatted(dd, item.value || '');
        dl.append(dt, dd);
      }
      return dl;
    }

    if (kind === 'List') {
      const items = resolvePointer(dataModel, comp.itemsPath) || [];
      const listEl = domEl(comp.ordered ? 'ol' : 'ul', 'a2ui-list');
      for (const item of items) {
        const li = document.createElement('li');
        appendInlineFormatted(li, typeof item === 'string' ? item : item.text || '');
        if (item && Array.isArray(item.children) && item.children.length) {
          const subUl = domEl('ul', 'a2ui-sublist');
          for (const sub of item.children) {
            const subLi = document.createElement('li');
            appendInlineFormatted(subLi, sub);
            subUl.append(subLi);
          }
          li.append(subUl);
        }
        listEl.append(li);
      }
      return listEl;
    }

    if (kind === 'Text') {
      const txt = comp.textPath ? resolvePointer(dataModel, comp.textPath) : comp.text;
      const variant = comp.variant || 'body';
      const clsMap = {
        heading: 'a2ui-heading',
        subheading: 'a2ui-subheading',
        note: 'a2ui-note',
        caption: 'a2ui-caption',
        body: 'a2ui-p',
      };
      const tag = variant === 'heading' ? 'h4' : variant === 'subheading' ? 'h5' : 'p';
      const p = domEl(tag, clsMap[variant] || 'a2ui-p');
      appendInlineFormatted(p, txt || '');
      return p;
    }

    if (kind === 'Divider') {
      return domEl('hr', 'md-hr');
    }

    if (kind === 'Callout') {
      const toneCls = comp.tone === 'ok' ? 'callout callout-ok' : comp.tone === 'warn' ? 'callout callout-warn' : comp.tone === 'err' ? 'callout callout-err' : 'callout';
      const box = domEl('div', toneCls);
      if (comp.title) box.append(domEl('strong', '', `${comp.title}: `));
      const txt = comp.textPath ? resolvePointer(dataModel, comp.textPath) : comp.text;
      appendInlineFormatted(box, txt || '');
      return box;
    }

    if (kind === 'CodeSurface') {
      const code = resolvePointer(dataModel, comp.codePath) || '';
      return buildFallbackCodeBox(code, comp.label || 'Code Snippet');
    }

    if (kind === 'MetricStrip') {
      const pills = resolvePointer(dataModel, comp.pillsPath) || [];
      const row = domEl('div', 'metric-pills');
      for (const pill of pills) {
        row.append(domEl('span', `badge badge-${pill.tone || 'neutral'}`, pill.label || ''));
      }
      return row;
    }

    if (kind === 'Tabs') {
      const tabsWrap = domEl('div', 'a2ui-tabs-wrap');
      const bar = domEl('div', 'a2ui-tabs-bar');
      const stage = domEl('div', 'a2ui-tabs-stage');
      const tabDefs = comp.tabs || [];
      let activeIdx = 0;
      const paint = () => {
        bar.replaceChildren();
        tabDefs.forEach((td, idx) => {
          const btn = domEl('button', idx === activeIdx ? 'doc-tab-btn active' : 'doc-tab-btn', td.label || td.id);
          btn.type = 'button';
          btn.addEventListener('click', () => {
            activeIdx = idx;
            paint();
          });
          bar.append(btn);
        });
        const activeTab = tabDefs[activeIdx];
        stage.replaceChildren(
          activeTab ? renderComponentNode(activeTab.childId, compMap, dataModel, options, nextVisited) : document.createDocumentFragment(),
        );
      };
      paint();
      tabsWrap.append(bar, stage);
      return tabsWrap;
    }

    return document.createDocumentFragment();
  }

  function renderA2uiMessages(messages, options = {}) {
    const compMap = {};
    let dataModel = {};
    let surfaceId = 'a2ui-surface';

    for (const msg of messages || []) {
      if (!msg || typeof msg !== 'object') continue;
      if (msg.createSurface) {
        surfaceId = msg.createSurface.surfaceId || surfaceId;
      } else if (msg.updateComponents) {
        for (const comp of msg.updateComponents.components || []) {
          if (comp && comp.id) compMap[comp.id] = comp;
        }
      } else if (msg.updateDataModel) {
        const p = msg.updateDataModel.path || '/';
        if (p === '/') {
          dataModel = Object.assign({}, dataModel, msg.updateDataModel.value || {});
        }
      }
    }

    const rootWrap = domEl('div', 'a2ui-surface');
    rootWrap.dataset.surfaceId = surfaceId;
    if (compMap.root) {
      rootWrap.append(renderComponentNode('root', compMap, dataModel, options));
    } else {
      rootWrap.append(domEl('p', 'muted', '(Empty A2UI surface)'));
    }
    return rootWrap;
  }

  /**
   * High-level surface inspector wrapper: renders [A2UI View | Raw Text | A2UI v0.9 JSON]
   * with full backwards compatibility for cached raw responses.
   */
  function renderSurfaceWidget({ a2ui, rawText, surfaceTitle = 'A2UI v0.9 Surface', onExpandNode } = {}) {
    const envelope = a2ui && Array.isArray(a2ui.messages)
      ? a2ui
      : compileFallbackTextSurface(rawText || '', `fallback-${Math.random().toString(36).slice(2, 8)}`);

    const container = domEl('div', 'a2ui-widget');
    const bar = domEl('div', 'a2ui-inspector-bar');
    bar.append(domEl('span', 'a2ui-inspector-label', 'A2UI v0.9 Surface'));

    const btnGroup = domEl('div', 'a2ui-inspector-tabs');
    const btnA2ui = domEl('button', 'a2ui-inspector-btn active', 'Structured View');
    const btnRaw = domEl('button', 'a2ui-inspector-btn', 'Raw Text');
    const btnJson = domEl('button', 'a2ui-inspector-btn', 'A2UI JSON');
    for (const b of [btnA2ui, btnRaw, btnJson]) b.type = 'button';
    btnGroup.append(btnA2ui, btnRaw, btnJson);
    bar.append(btnGroup);

    const a2uiPane = renderA2uiMessages(envelope.messages, { onExpandNode });
    const rawPane = buildFallbackCodeBox(rawText || '', `${surfaceTitle} — Raw Unmodified Text`);
    rawPane.hidden = true;
    const jsonPane = buildFallbackCodeBox(
      JSON.stringify(envelope.messages, null, 2),
      `${surfaceTitle} — Google A2UI v0.9 Messages`,
    );
    jsonPane.hidden = true;

    const activate = (which) => {
      btnA2ui.classList.toggle('active', which === 'a2ui');
      btnRaw.classList.toggle('active', which === 'raw');
      btnJson.classList.toggle('active', which === 'json');
      a2uiPane.hidden = which !== 'a2ui';
      rawPane.hidden = which !== 'raw';
      jsonPane.hidden = which !== 'json';
    };

    btnA2ui.addEventListener('click', () => activate('a2ui'));
    btnRaw.addEventListener('click', () => activate('raw'));
    btnJson.addEventListener('click', () => activate('json'));

    container.append(bar, a2uiPane, rawPane, jsonPane);
    return container;
  }

  globalScope.OkfA2ui = {
    appendInlineFormatted,
    resolvePointer,
    compileFallbackTextSurface,
    renderA2uiMessages,
    renderSurfaceWidget,
  };
})(window);
