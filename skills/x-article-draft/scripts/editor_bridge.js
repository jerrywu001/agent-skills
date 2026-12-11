/* X Articles spacing helper. Native selection/Cut only; no state/store writes.
 * Loading this file performs no editing. install() is read-only by default.
 */
(function (root) {
  'use strict';
  const clone = value => JSON.parse(JSON.stringify(value));
  const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const isEmptyParagraph = b => !!b && b.type === 'unstyled' && b.text === '' &&
    b.depth === 0 && Array.isArray(b.characterList) && b.characterList.length === 0 &&
    b.data && Object.keys(b.data).length === 0;

  function planCleanup(blocks, componentKey, ownedKeys) {
    const owned = new Set(ownedKeys);
    const at = blocks.findIndex(b => b.key === componentKey);
    if (at < 0 || blocks[at].type !== 'atomic') throw new Error('Target is not a current atomic component');
    const blank = blocks[at - 1];
    if (!isEmptyParagraph(blank)) return { skipped: true, reason: 'No plain empty paragraph immediately before component' };
    if (!owned.has(blank.key)) return { skipped: true, needsReview: true, reason: 'Empty paragraph is not owned by this run', blankKey: blank.key };
    const previous = blocks[at - 2];
    if (!previous) throw new Error('LEADING_EMPTY: no safe previous block; do not select into the following atomic');
    if (previous.type === 'atomic' && previous.text.length !== 1) throw new Error('Unsupported atomic length');
    return {
      skipped: false, componentKey, blankKey: blank.key, previousKey: previous.key,
      previousType: previous.type, previousLength: previous.text.length,
      selection: { anchorKey: previous.key, anchorOffset: previous.text.length, focusKey: blank.key, focusOffset: 0 }
    };
  }

  function install(config = {}) {
    const { draftId, runId, allowMutation = false, allowReactSelectionFallback = false } = config;
    if (!/^\d+$/.test(String(draftId || ''))) throw new Error('Explicit numeric draftId required');
    if (!/^[A-Za-z0-9-]{1,64}$/.test(String(runId || ''))) throw new Error('Explicit runId from compiler required');
    const owned = new Set(), anchors = new Map(), history = [];
    let pending = null;

    function guard(write = false) {
      if (!['x.com', 'www.x.com'].includes(root.location.hostname) ||
          root.location.pathname.replace(/\/$/, '') !== '/compose/articles/edit/' + draftId) {
        throw new Error('Target guard: wrong draft, origin, or Preview; no mutation permitted');
      }
      if (write && !allowMutation) throw new Error('READ_ONLY: explicit authorized allowMutation required');
      const editor = root.document.querySelector('[data-testid="composer"]');
      if (!editor) throw new Error('Current X editor unavailable; observe UI again');
      return editor;
    }

    function live() {
      const e = guard();
      let f = e[Object.keys(e).find(k => k.startsWith('__reactFiber'))];
      for (let i = 0; f && i < 24; i++, f = f.return) {
        if (f.stateNode && f.stateNode._latestEditorState) {
          const s = f.stateNode._latestEditorState;
          if (typeof s.getCurrentContent === 'function') return s;
        }
      }
      throw new Error('Unsupported editor internals; do not substitute cached memoizedProps');
    }

    function capture() {
      const state = live(), content = state.getCurrentContent();
      const blocks = content.getBlocksAsArray().map(b => clone(b.toJS()));
      const entityKeys = new Set();
      content.getBlocksAsArray().forEach(b => b.getCharacterList().forEach(c => {
        const k = c.getEntity(); if (k != null) entityKeys.add(k);
      }));
      const entities = [...entityKeys].sort().map(key => {
        const e = content.getEntity(key);
        return { key, type: e.getType(), mutability: e.getMutability(), data: clone(e.getData()) };
      });
      const title = root.document.querySelector('textarea[placeholder="Add a title"]');
      return { title: title ? title.value : null, blocks, entities };
    }

    function blockNode(key) {
      const node = [...guard().querySelectorAll('[data-block="true"]')]
        .find(n => n.getAttribute('data-offset-key').startsWith(key + '-'));
      if (!node) throw new Error('Current DOM block missing: ' + key);
      return node;
    }

    function notifySelection(editor) {
      root.document.dispatchEvent(new Event('selectionchange', { bubbles: true }));
      editor.dispatchEvent(new Event('select', { bubbles: true }));
      if (allowReactSelectionFallback) {
        const p = editor[Object.keys(editor).find(k => k.startsWith('__reactProps'))];
        if (!p || typeof p.onSelect !== 'function') throw new Error('Selection fallback unavailable');
        // Invoke only the observed UI selection handler. Never write props/state/content.
        p.onSelect({ target: editor, currentTarget: editor });
      }
    }

    function select(range) {
      const e = guard(true);
      if (root.document.activeElement !== e) throw new Error('Focus editor in a preceding tool call, after native insertion has committed');
      const selection = root.getSelection();
      selection.removeAllRanges(); selection.addRange(range);
      notifySelection(e);
    }

    function textLeaves(node) {
      const walker = root.document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      const out = []; let t;
      while ((t = walker.nextNode())) if (t.length) out.push(t);
      return out;
    }

    function checkPendingFree() {
      if (pending && pending.phase !== 'verified') throw new Error('Previous transaction must be verified before preparing another');
    }

    function rememberAnchors(markers) {
      guard();
      const blocks = capture().blocks, result = [];
      for (const marker of markers) {
        if (!marker.startsWith('⟦XAMD:' + runId + ':') || !marker.endsWith('⟧')) throw new Error('Marker is not in this run namespace');
        const matches = blocks.filter(b => b.text === marker);
        if (matches.length !== 1 || matches[0].type !== 'unstyled') throw new Error('Anchor must uniquely occupy a plain paragraph');
        const b = matches[0];
        anchors.set(marker, b.key); owned.add(b.key);
        result.push({ marker, blockKey: b.key });
      }
      return result;
    }

    function focus() { guard(true).focus(); return { focused: true }; }

    function prepareMarkerCut(marker) {
      guard(true); checkPendingFree();
      const key = anchors.get(marker);
      if (!key) throw new Error('Register the compiler anchor before any insertion');
      const before = capture(), b = before.blocks.find(b => b.key === key);
      if (!b || b.type !== 'unstyled' || b.text !== marker || b.depth !== 0 || Object.keys(b.data).length ||
          b.characterList.some(c => c.entity != null || c.style.length)) throw new Error('Anchor is no longer a pure owned marker');
      const leaves = textLeaves(blockNode(key));
      if (!leaves.length) throw new Error('Anchor text leaf missing');
      const range = root.document.createRange();
      range.setStart(leaves[0], 0); range.setEnd(leaves.at(-1), leaves.at(-1).length);
      select(range);
      const expected = clone(before);
      const changed = expected.blocks.find(x => x.key === key);
      changed.text = ''; changed.characterList = [];
      pending = { kind: 'marker', phase: 'prepared', before, expected, key,
        selection: { anchorKey: key, anchorOffset: 0, focusKey: key, focusOffset: marker.length } };
      return { prepared: 'marker', key, expectedSelection: pending.selection, next: 'Separate call: cutPrepared()' };
    }

    function prepareCleanup(componentKey) {
      guard(true); checkPendingFree();
      const before = capture(), plan = planCleanup(before.blocks, componentKey, owned);
      if (plan.skipped) return plan;
      const previous = blockNode(plan.previousKey), blank = blockNode(plan.blankKey);
      const range = root.document.createRange();
      const leaves = textLeaves(previous);
      if (plan.previousType === 'atomic') {
        if (!leaves.length) throw new Error('No verified atomic text mapping; do not Backspace');
        // Displayed atomic text is not the raw one-character entity. The next
        // call MUST verify live SelectionState is raw offset 1 before Cut.
        range.setStart(leaves[0], 1);
      } else if (plan.previousLength === 0) {
        const start = previous.querySelector('[data-offset-key]') || previous;
        range.setStart(start, 0);
      } else {
        if (!leaves.length) throw new Error('Previous text leaf unavailable');
        range.setStart(leaves.at(-1), leaves.at(-1).length);
      }
      range.setEnd(blank.querySelector('[data-offset-key]') || blank, 0);
      select(range);
      const expected = clone(before);
      expected.blocks = expected.blocks.filter(b => b.key !== plan.blankKey);
      pending = { kind: 'empty', phase: 'prepared', before, expected, key: plan.blankKey, selection: plan.selection };
      return { prepared: 'empty paragraph boundary only', ...plan, next: 'Separate call: cutPrepared()' };
    }

    function cutPrepared() {
      const e = guard(true);
      if (!pending || pending.phase !== 'prepared') throw new Error('No prepared unsent Cut; inspect status after timeouts, do not repeat');
      if (root.document.querySelector('[role="dialog"]')) throw new Error('Close/finish native dialog first');
      if (!equal(capture(), pending.before)) throw new Error('Content changed since selection preparation; stop, do not overwrite concurrent edits');
      const s = live().getSelection().toJS(), wanted = pending.selection;
      for (const k of ['anchorKey', 'anchorOffset', 'focusKey', 'focusOffset']) {
        if (s[k] !== wanted[k]) throw new Error('Unsafe live selection at ' + k + '; no Cut dispatched');
      }
      if (!s.hasFocus || s.isBackward) throw new Error('Selection focus/direction not verified');
      const event = new ClipboardEvent('cut', { clipboardData: new DataTransfer(), bubbles: true, cancelable: true });
      pending.phase = 'sent'; // Never automatically repeat a possibly-consumed event.
      e.dispatchEvent(event);
      return { sent: true, kind: pending.kind, key: pending.key, next: 'Separate call: verifyCut()' };
    }

    function verifyCut() {
      guard();
      if (!pending || pending.phase !== 'sent') throw new Error('No sent Cut awaiting verification');
      const actual = capture();
      if (!equal(actual, pending.expected)) throw new Error('CUT_INVARIANT_FAILED: stop; compare/Undo only this action, never rewrite the whole draft');
      pending.phase = 'verified';
      const proof = { kind: pending.kind, key: pending.key, beforeBlocks: pending.before.blocks.length,
        afterBlocks: actual.blocks.length, allOtherBlocksEntitiesAndTitlePreserved: true };
      history.push(proof);
      return proof;
    }

    function readComponentSource(key) {
      const content = live().getCurrentContent(), b = content.getBlockForKey(key);
      if (!b || b.getType() !== 'atomic') throw new Error('Not an atomic component');
      const e = content.getEntity(b.getEntityAt(0)), d = e.getData();
      return { blockKey: key, entityType: e.getType(), markdown: d.markdown,
        tweetId: d.tweetId, mediaItems: d.mediaItems ? clone(d.mediaItems) : undefined };
    }

    function scan() {
      const snap = capture(), components = [];
      snap.blocks.forEach((b, i) => {
        if (b.type === 'atomic') {
          const c = readComponentSource(b.key), node = blockNode(b.key), previous = snap.blocks[i - 1];
          components.push({ blockKey: b.key, entityType: c.entityType,
            kind: node.querySelector('pre') ? 'code' : node.querySelector('table') ? 'table' : c.entityType,
            rawMarkdownLength: c.markdown == null ? undefined : c.markdown.length,
            previousKey: previous && previous.key, previousEmptyParagraph: isEmptyParagraph(previous),
            previousOwned: !!previous && owned.has(previous.key) });
        }
      });
      return { draftId: String(draftId), mode: allowMutation ? 'authorized-draft-only' : 'read-only',
        title: snap.title, blockCount: snap.blocks.length, components,
        emptyParagraphs: snap.blocks.filter(isEmptyParagraph).map(b => ({ key: b.key, owned: owned.has(b.key) })),
        pending: pending ? { kind: pending.kind, key: pending.key, phase: pending.phase } : null,
        verifiedTransactions: clone(history) };
    }

    guard();
    return Object.freeze({ focus, rememberAnchors, prepareMarkerCut, prepareCleanup,
      cutPrepared, verifyCut, readComponentSource, scan });
  }

  const api = Object.freeze({ isEmptyParagraph, planCleanup, install });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.XArticleDraft = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
