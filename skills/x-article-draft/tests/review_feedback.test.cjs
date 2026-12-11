const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { throttleAsync } = require('../ui/shared/interaction.js');
const source = fs.readFileSync(process.env.X_ARTICLE_REVIEW_JS || path.join(__dirname, '../ui/review/review.js'), 'utf8');
const themeSource = fs.readFileSync(process.env.X_ARTICLE_THEME_JS || path.join(__dirname, '../ui/review/theme.js'), 'utf8');
const id = 'fixture-version';
const waiting = { review_id: id, mode: 'draft-only', approved: false, status: 'waiting', sync_phase: null };
const approved = phase => ({ review_id: id, mode: 'draft-only', approved: true, status: 'approved', sync_phase: phase });
class Element {
  constructor() { this.listeners = {}; this.dataset = {}; this.hidden = false; this.checked = false; this.disabled = false; this.history = []; this.attributes = {}; }
  set textContent(value) { this.text = value; this.history.push(value); }
  get textContent() { return this.text; }
  addEventListener(name, fn) { (this.listeners[name] ||= []).push(fn); }
  fire(name) { for (const fn of this.listeners[name] || []) fn({ preventDefault() {} }); }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  focus() { this.focused = true; }
}
const flush = async () => { for (let n = 0; n < 5; n++) await new Promise(resolve => setImmediate(resolve)); };
function app(initial = waiting, initialTheme = 'light') {
  const ids = ['consent','approve','status','statusTitle','statusPanel','retry','needsChanges','hideArticle','reading','concealed','draftLink','notice','connectionStatus','backButton','viewButton','pageLabel','articlePage','decision','dock','dockLabel','dockAction','endReview','readAgain','themeToggle','approvalForm','syncSteps','stepConfirm','stepReceive','stepSave','saveStepTitle','saveStepNote'];
  const elements = Object.fromEntries(ids.map(key => [key, new Element()]));
  let result = initial, postError = null, postReply = approved('pending'), postCount = 0, polling;
  const requests = [];
  const document = new Element();
  document.hidden = false; document.body = new Element(); document.documentElement = new Element();
  document.getElementById = key => elements[key];
  document.querySelector = () => ({ content: id });
  const window = new Element(), opened = [];
  window.open = url => opened.push(url);
  window.scrollY = 0; window.scrollCalls = 0;
  window.scrollTo = ({ top }) => { window.scrollY = top; window.scrollCalls++; };
  const storage = new Map([['x-article-review-theme', initialTheme]]);
  const context = vm.createContext({ document, window, AbortController, location: { reload() {} },
    matchMedia: () => ({ matches: false }),
    localStorage: { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value) },
    XArticleInteraction: {
      throttleAsync,
      async fetchJSON(url) {
        requests.push(url);
        if (url === 'approve') { postCount++; if (postError) throw postError; result = postReply; }
        return { ok: true, body: result };
      },
      createPoller(fn) { polling = fn; return { start() { void fn(); }, stop() {} }; },
    },
  });
  vm.runInContext(themeSource, context); vm.runInContext(source, context);
  return { elements, document, window, opened, storage, requests, get postCount() { return postCount; },
    setResult(value) { result = value; }, setPost(value) { postReply = value; },
    dropPostReply() { postError = new Error('request timed out'); result = approved('pending'); },
    poll: () => polling(),
  };
}

test('confirm immediately shows durable success, hides the form and blocks duplicate clicks', async () => {
  const a = app(); await flush();
  a.elements.consent.checked = true; a.elements.consent.fire('change');
  a.elements.approve.fire('click'); a.elements.approve.fire('click'); await flush();
  assert.equal(a.postCount, 1);
  assert.equal(a.elements.statusTitle.textContent, '确认已保存');
  assert.equal(a.elements.statusPanel.dataset.kind, 'success');
  assert.equal(a.elements.statusPanel.focused, true);
  assert.equal(a.document.body.dataset.view, 'progress');
  assert.equal(a.elements.approvalForm.hidden, true);
  assert.equal(a.elements.approve.disabled, true);
  assert.match(a.elements.status.textContent, /等待助手接收/);
});

test('lost POST response reconciles by GET without asking for a second confirmation', async () => {
  const a = app(); await flush();
  a.dropPostReply(); a.elements.consent.checked = true;
  a.elements.approve.fire('click'); await flush();
  assert.equal(a.postCount, 1);
  assert.equal(a.elements.statusTitle.textContent, '确认已保存');
  assert.ok(a.elements.statusTitle.history.includes('正在核对确认结果'));
  assert.equal(a.elements.approvalForm.hidden, true);
});

test('an approved page recovers acknowledgement, syncing, completion and draft link', async () => {
  const a = app(approved('pending')); await flush();
  assert.equal(a.postCount, 0);
  assert.equal(a.elements.consent.checked, true);
  a.setResult(approved('received')); await a.poll();
  assert.equal(a.elements.statusTitle.textContent, '助手已接收');
  assert.equal(a.elements.stepReceive.dataset.stage, 'active');
  a.setResult(approved('syncing')); await a.poll();
  assert.equal(a.elements.statusTitle.textContent, '正在保存草稿');
  assert.equal(a.elements.stepSave.dataset.stage, 'active');
  a.setResult({ ...approved('completed'), draft_url: 'https://x.com/compose/articles/edit/123' }); await a.poll();
  assert.equal(a.elements.statusTitle.textContent, '草稿已保存');
  assert.equal(a.elements.draftLink.hidden, false);
  assert.equal(a.elements.stepSave.dataset.stage, 'done');
  a.elements.draftLink.fire('click'); a.elements.draftLink.fire('click'); await flush();
  assert.deepEqual(a.opened, ['https://x.com/compose/articles/edit/123']);
});

test('failure is visible without clearing consent or retrying POST', async () => {
  const a = app({ ...approved('failed'), message: '图片上传失败，请回对话处理。' }); await flush();
  assert.equal(a.elements.statusTitle.textContent, '同步暂未完成');
  assert.match(a.elements.status.textContent, /图片上传失败/);
  assert.equal(a.elements.approvalForm.hidden, true);
  assert.equal(a.elements.stepSave.dataset.stage, 'error');
  assert.equal(a.postCount, 0);
});

test('expired and mismatched versions cannot be mistaken for approval', async () => {
  const a = app({ ...waiting, status: 'expired' }); await flush();
  assert.match(a.elements.statusTitle.textContent, /已失效/);
  assert.equal(a.elements.approvalForm.hidden, true);
  a.setResult({ ...approved('completed'), review_id: 'another-version', draft_url: 'https://x.com/compose/articles/edit/123' }); await a.poll();
  assert.equal(a.elements.draftLink.hidden, true);
  assert.notEqual(a.elements.statusTitle.textContent, '草稿已保存');
});

test('leaving the page prevents stale responses or new approval', async () => {
  const a = app(); await flush();
  const before = a.elements.statusTitle.textContent;
  a.window.fire('pagehide'); a.setResult(approved('received')); await a.poll();
  a.elements.consent.checked = true; a.elements.approve.fire('click'); await flush();
  assert.equal(a.elements.statusTitle.textContent, before);
  assert.equal(a.postCount, 0);
});

test('theme switch preserves approval, view, scroll and progress with no requests', async () => {
  const a = app({ ...approved('completed'), draft_url: 'https://x.com/compose/articles/edit/123' }); await flush();
  const beforeRequests = a.requests.length, beforeScroll = a.window.scrollCalls;
  a.elements.themeToggle.fire('click');
  assert.equal(a.document.documentElement.dataset.theme, 'dark');
  assert.equal(a.storage.get('x-article-review-theme'), 'dark');
  assert.equal(a.document.body.dataset.view, 'progress');
  assert.equal(a.elements.statusTitle.textContent, '草稿已保存');
  assert.equal(a.elements.approvalForm.hidden, true);
  assert.equal(a.requests.length, beforeRequests);
  assert.equal(a.window.scrollCalls, beforeScroll);
  a.elements.themeToggle.fire('click'); await flush();
  assert.equal(a.document.documentElement.dataset.theme, 'dark'); // Rapid repeated activation is throttled.
  assert.equal(a.elements.themeToggle.disabled, false);
  assert.equal(a.postCount, 0);
});

test('saved dark preference is restored before the page starts loading status', async () => {
  const a = app(waiting, 'dark'); await flush();
  assert.equal(a.document.documentElement.dataset.theme, 'dark');
  assert.equal(a.elements.themeToggle.attributes['aria-label'], '切换到浅色主题');
  a.elements.dockAction.fire('click'); await flush();
  assert.equal(a.document.body.dataset.view, 'progress');
  assert.equal(a.elements.approvalForm.hidden, false);
  assert.equal(a.postCount, 0);
});
