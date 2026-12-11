const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.X_ARTICLE_THEME_JS || path.join(__dirname, '../ui/review/theme.js'), 'utf8');
const flush = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => { let resolve, reject; const promise = new Promise((ok, no) => { resolve = ok; reject = no; }); return { promise, resolve, reject }; };
function runtime({ reduced = false, supported = true, captureError = false, wrongTarget = false, holdCommit = false } = {}) {
  const storage = new Map(), calls = [], writes = [];
  const ready = deferred(), update = deferred(), finished = deferred(), animated = deferred();
  const element = { dataset: {}, animate(keyframes, options) {
    calls.push({ kind: 'animate', keyframes, options });
    return { effect: { pseudoElement: wrongTarget ? null : options.pseudoElement }, finished: animated.promise,
      cancel() { calls.push({ kind: 'cancel' }); animated.reject(new Error('cancelled')); } };
  } };
  const document = { documentElement: element };
  let commit;
  if (supported) document.startViewTransition = fn => {
    calls.push({ kind: 'start' }); commit = fn;
    if (!holdCommit) queueMicrotask(() => { fn(); update.resolve(); captureError ? ready.reject(new Error('capture failed')) : ready.resolve(); });
    return { ready: ready.promise, updateCallbackDone: update.promise, finished: finished.promise,
      skipTransition() { calls.push({ kind: 'skip' }); ready.resolve(); update.resolve(); finished.resolve(); } };
  };
  const context = vm.createContext({ document, CSS: { supports: () => true },
    matchMedia: query => ({ matches: query.includes('reduced-motion') ? reduced : false }),
    localStorage: { getItem: key => storage.get(key), setItem(key, value) { storage.set(key, value); writes.push({ key, value }); } },
    fetch() { throw new Error('Theme must not make requests'); },
  });
  vm.runInContext(source, context);
  return { theme: context.XArticleTheme, element, calls, writes, storage,
    complete() { animated.resolve(); finished.resolve(); },
    lateCommit() { commit(); update.resolve(); ready.resolve(); },
  };
}

test('uses the supplied eight-horizontal-blinds snapshot geometry, timing and easing', async () => {
  const r = runtime(), pending = r.theme.toggle(); await flush();
  const animation = r.calls.find(call => call.kind === 'animate');
  assert.ok(animation);
  assert.equal(animation.options.duration, 760);
  assert.equal(animation.options.easing, 'cubic-bezier(.2,.75,.25,1)');
  assert.equal(animation.options.pseudoElement, '::view-transition-new(root)');
  assert.equal(animation.keyframes.clipPath[0].match(/%/g).length, 64); // 8 bands × 4 vertices × 2 coordinates.
  assert.match(animation.keyframes.clipPath[0], /^polygon\(0% 6\.25%/);
  assert.match(animation.keyframes.clipPath[1], /^polygon\(0% 0%/);
  assert.match(animation.keyframes.clipPath[1], /0% 100%\)$/);
  assert.equal(r.element.dataset.theme, 'dark');
  r.complete(); await pending;
  assert.equal(r.element.dataset.themeTransitioning, undefined);
  assert.deepEqual(r.writes, [{ key: 'x-article-review-theme', value: 'dark' }]);
});

test('reduced motion and unavailable View Transition switch instantly without snapshots', async () => {
  for (const options of [{ reduced: true }, { supported: false }]) {
    const r = runtime(options); await r.theme.toggle();
    assert.equal(r.element.dataset.theme, 'dark');
    assert.equal(r.calls.length, 0);
    assert.equal(r.element.dataset.themeTransitioning, undefined);
  }
});

test('capture failure leaves the chosen theme applied, without a stuck transition', async () => {
  const r = runtime({ captureError: true });
  await r.theme.toggle();
  assert.equal(r.theme.get(), 'dark');
  assert.equal(r.writes.length, 1);
  assert.equal(r.calls.filter(call => call.kind === 'animate').length, 0);
  assert.equal(r.element.dataset.themeTransitioning, undefined);
});

test('unsupported pseudo-element animation is cancelled instead of masking live DOM', async () => {
  const r = runtime({ wrongTarget: true });
  await r.theme.toggle();
  assert.equal(r.element.dataset.theme, 'dark');
  assert.ok(r.calls.some(call => call.kind === 'cancel'));
  assert.equal(r.element.dataset.themeTransitioning, undefined);
  assert.equal(r.writes.length, 1);
});

test('leaving cancels the transition and prevents late capture from changing theme', async () => {
  const r = runtime({ holdCommit: true }), pending = r.theme.toggle();
  r.theme.dispose(); r.lateCommit(); await pending;
  assert.equal(r.element.dataset.theme, 'light');
  assert.equal(r.writes.length, 0);
  assert.equal(r.element.dataset.themeTransitioning, undefined);
  assert.equal(r.calls.filter(call => call.kind === 'animate').length, 0);
  await r.theme.toggle(); assert.equal(r.element.dataset.theme, 'light');
});
