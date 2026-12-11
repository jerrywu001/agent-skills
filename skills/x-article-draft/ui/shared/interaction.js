/* Shared UI-entry throttle. Lifecycle/internal refreshes call the original function. */
(function (root) {
  'use strict';
  function throttleAsync(fn, interval = 1200, clock = Date.now) {
    let running = false;
    let nextAllowed = 0;
    let cancelled = false;
    async function invoke(...args) {
      if (cancelled || running || clock() < nextAllowed) return;
      running = true;
      nextAllowed = clock() + interval;
      try { return await fn.apply(this, args); }
      finally { running = false; }
    }
    invoke.cancel = () => { cancelled = true; };
    return invoke;
  }
  async function fetchJSON(url, options = {}, { signal, timeoutMs = 10000 } = {}) {
    const controller = new AbortController();
    let timedOut = false;
    const abort = () => controller.abort();
    if (signal?.aborted) abort();
    else signal?.addEventListener('abort', abort, { once: true });
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
    try {
      const response = await root.fetch(url, { ...options, signal: controller.signal });
      const body = await response.json();
      return { ok: response.ok, status: response.status, body };
    } catch (error) {
      if (timedOut) throw new Error('请求超时，正在重新核对电脑上的确认记录。');
      if (error.name === 'TypeError') throw new Error('暂时无法连接电脑，请检查同一 Wi-Fi、电脑休眠或预览服务是否在线。');
      if (error.name === 'SyntaxError') throw new Error('电脑返回的状态无法识别，正在重新检查，请勿重复确认。');
      throw error;
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
    }
  }
  function createPoller(fn, { delay = 2000, onError = () => {} } = {}) {
    let active = false, running = false, timer, generation = 0;
    async function tick() {
      if (!active || running) return;
      running = true;
      const version = generation;
      try { await fn(); }
      catch (error) { try { onError(error); } catch { /* Keep lifecycle polling recoverable. */ } }
      finally {
        running = false;
        if (active) timer = setTimeout(tick, version === generation ? (typeof delay === 'function' ? delay() : delay) : 0);
      }
    }
    return {
      start() { if (active) return; active = true; generation++; void tick(); },
      stop() { active = false; generation++; clearTimeout(timer); },
    };
  }
  const api = Object.freeze({ throttleAsync, fetchJSON, createPoller });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.XArticleInteraction = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
