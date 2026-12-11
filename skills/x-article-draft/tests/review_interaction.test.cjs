const test = require('node:test');
const assert = require('node:assert/strict');
const { throttleAsync, fetchJSON, createPoller } = require('../ui/shared/interaction.js');

test('async click entry rejects rapid repeats and concurrent work', async () => {
  let now = 0, count = 0, finish;
  const fn = throttleAsync(() => { count++; return new Promise(resolve => { finish = resolve; }); }, 1200, () => now);
  const first = fn();
  await fn();
  now = 2000;
  await fn();
  assert.equal(count, 1);
  finish();
  await first;
  const second = fn();
  assert.equal(count, 2);
  finish();
  await second;
});

test('rejection unlocks without swallowing errors or producing another rejection', async () => {
  let now = 0, count = 0;
  const fn = throttleAsync(() => { count++; throw new Error('expected'); }, 1200, () => now);
  await assert.rejects(fn(), /expected/);
  await fn();
  assert.equal(count, 1);
  now = 1200;
  await assert.rejects(fn(), /expected/);
  assert.equal(count, 2);
});

test('request timeout aborts and surfaces a readable error', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = (_url, { signal }) => new Promise((_resolve, reject) => {
    signal.addEventListener('abort', () => reject(new Error('aborted')), { once: true });
  });
  try { await assert.rejects(fetchJSON('status', {}, { timeoutMs: 10 }), /请求超时/); }
  finally { globalThis.fetch = original; }
});

test('network failure uses a readable connection message', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  try { await assert.rejects(fetchJSON('status'), /暂时无法连接电脑/); }
  finally { globalThis.fetch = original; }
});

test('status monitor never overlaps requests and stops on page lifecycle cleanup', async () => {
  let count = 0, active = 0, maxActive = 0, finish;
  const poller = createPoller(async () => {
    count++; active++; maxActive = Math.max(maxActive, active);
    await new Promise(resolve => { finish = resolve; }); active--;
  }, { delay: 5 });
  poller.start(); poller.start();
  await new Promise(resolve => setTimeout(resolve, 15));
  assert.equal(count, 1);
  finish();
  await new Promise(resolve => setTimeout(resolve, 15));
  assert.equal(count, 2); assert.equal(maxActive, 1);
  poller.stop(); finish();
  await new Promise(resolve => setTimeout(resolve, 15));
  assert.equal(count, 2);
});

test('cancelled page cannot dispatch a later click', async () => {
  let count = 0;
  const fn = throttleAsync(async () => { count++; });
  fn.cancel();
  await fn();
  assert.equal(count, 0);
});
