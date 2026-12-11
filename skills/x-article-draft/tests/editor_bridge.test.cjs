const test = require('node:test');
const assert = require('node:assert/strict');
const api = require('../scripts/editor_bridge.js');
const block = (key, type, text, extra = {}) => ({ key, type, text, depth: 0, data: {}, characterList: text ? [...text].map(() => ({ style: [], entity: null })) : [], ...extra });
const plain = block('p', 'unstyled', '原文');
const blank = block('owned', 'unstyled', '');
const atomic = block('card', 'atomic', ' ', { characterList: [{ style: [], entity: 'e' }] });

test('atomic placeholder space is never an empty paragraph', () => {
  assert.equal(api.isEmptyParagraph(atomic), false);
  assert.equal(api.isEmptyParagraph(block('s', 'unstyled', ' ')), false);
  assert.equal(api.isEmptyParagraph(blank), true);
});
test('requires plain, empty, depth-zero, entity-free, metadata-free block', () => {
  assert.equal(api.isEmptyParagraph({ ...blank, depth: 1 }), false);
  assert.equal(api.isEmptyParagraph({ ...blank, data: { intentional: true } }), false);
  assert.equal(api.isEmptyParagraph({ ...blank, characterList: [{ entity: 'x' }] }), false);
  assert.equal(api.isEmptyParagraph({ ...blank, type: 'header-one' }), false);
});
test('owned empty before component gets exact newline plan', () => {
  assert.deepEqual(api.planCleanup([plain, blank, atomic], 'card', ['owned']).selection,
    { anchorKey: 'p', anchorOffset: 2, focusKey: 'owned', focusOffset: 0 });
});
test('unowned/source-intentional blank is reported, not deleted', () => {
  const p = api.planCleanup([plain, blank, atomic], 'card', []);
  assert.equal(p.skipped, true);
  assert.equal(p.needsReview, true);
});
test('no preceding blank is an idempotent no-op', () => {
  assert.equal(api.planCleanup([plain, atomic], 'card', ['owned']).skipped, true);
  assert.equal(api.planCleanup([atomic], 'card', ['owned']).skipped, true);
});
test('adjacent atomic uses raw entity offset 1, not visible code length', () => {
  const first = { ...atomic, key: 'first' };
  const p = api.planCleanup([first, blank, atomic], 'card', ['owned']);
  assert.equal(p.previousType, 'atomic');
  assert.equal(p.selection.anchorOffset, 1);
});
test('unexpected atomic length is refused', () => {
  assert.throws(() => api.planCleanup([{ ...atomic, key: 'first', text: 'long' }, blank, atomic], 'card', ['owned']), /atomic length/);
});
test('leading empty paragraph is not merged into following component', () => {
  assert.throws(() => api.planCleanup([blank, atomic], 'card', ['owned']), /LEADING_EMPTY/);
});
test('multiple owned blanks are planned one at a time', () => {
  const p = api.planCleanup([{ ...blank, key: 'earlier' }, blank, atomic], 'card', ['owned', 'earlier']);
  assert.equal(p.previousKey, 'earlier');
  assert.equal(p.previousLength, 0);
  assert.equal(p.blankKey, 'owned');
});
test('ordinary paragraphs cannot be passed as component targets', () => {
  assert.throws(() => api.planCleanup([plain, blank], 'p', ['owned']), /not a current atomic/);
});
test('API is frozen and has no Publish, arbitrary click or content-state write methods', () => {
  assert.equal(Object.isFrozen(api), true);
  assert.deepEqual(Object.keys(api).sort(), ['install', 'isEmptyParagraph', 'planCleanup']);
});
test('explicit target and run namespace are mandatory', () => {
  assert.throws(() => api.install(), /draftId/);
  assert.throws(() => api.install({ draftId: '123456789' }), /runId/);
  assert.throws(() => api.install({ draftId: 'x;alert(1)', runId: 'test' }), /draftId/);
});
test('Preview and wrong draft are denied; matching installation defaults read-only', () => {
  const oldLocation = global.location, oldDocument = global.document;
  let focusCalls = 0;
  const editor = { focus() { focusCalls++; } };
  try {
    global.document = { querySelector() { return editor; } };
    global.location = { hostname: 'x.com', pathname: '/compose/articles/edit/123456789/preview' };
    assert.throws(() => api.install({ draftId: '123456789', runId: 'test' }), /Target guard/);
    global.location.pathname = '/compose/articles/edit/987654321';
    assert.throws(() => api.install({ draftId: '123456789', runId: 'test' }), /Target guard/);
    global.location.pathname = '/compose/articles/edit/123456789';
    const session = api.install({ draftId: '123456789', runId: 'test' });
    assert.throws(() => session.focus(), /READ_ONLY/);
    assert.equal(focusCalls, 0);
    global.location.hostname = 'attacker.example';
    assert.throws(() => session.focus(), /Target guard/);
  } finally { global.location = oldLocation; global.document = oldDocument; }
});
