/* Local display preference only. Blinds reveal follows the supplied theme-orbit demo. */
(function (root) {
  'use strict';
  const key = 'x-article-review-theme', element = root.document.documentElement;
  let saved;
  try { saved = root.localStorage.getItem(key); } catch { /* Reading works without storage. */ }
  let theme = ['light', 'dark'].includes(saved) ? saved : (root.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  let desired = theme, generation = 0, active = null, animation = null, closed = false;
  const apply = () => { element.dataset.theme = theme; };
  apply();
  function blindsPolygon(progress) {
    const points = [];
    for (let i = 0; i < 8; i++) {
      const middle = (i + .5) * 12.5, half = progress * 6.25;
      points.push(`0% ${middle - half}%`, `100% ${middle - half}%`, `100% ${middle + half}%`, `0% ${middle + half}%`);
    }
    return `polygon(${points.join(',')})`;
  }
  function cancelActive() {
    try { if (animation) { void animation.finished.catch(() => {}); animation.cancel(); } } catch { /* Already discarded. */ }
    try { active?.skipTransition(); } catch { /* Already finished. */ }
    animation = null; active = null;
  }
  async function toggle({ onApplied } = {}) {
    if (closed) return theme;
    const own = ++generation;
    desired = desired === 'light' ? 'dark' : 'light'; const next = desired;
    cancelActive();
    let committed = false;
    function commit() {
      if (closed || own !== generation || committed) return;
      committed = true; theme = next; apply();
      try { root.localStorage.setItem(key, theme); } catch { /* This page can still switch. */ }
      onApplied?.(theme);
    }
    const motion = !root.matchMedia('(prefers-reduced-motion: reduce)').matches
      && typeof root.document.startViewTransition === 'function' && typeof element.animate === 'function'
      && root.CSS?.supports('clip-path', 'polygon(0 0,100% 0,100% 100%,0 100%)');
    if (!motion) { commit(); return theme; }
    element.dataset.themeTransitioning = 'true';
    try {
      const transition = root.document.startViewTransition(commit); active = transition;
      const update = Promise.resolve(transition.updateCallbackDone), finished = Promise.resolve(transition.finished);
      void update.catch(() => {}); void finished.catch(() => {});
      await transition.ready;
      if (closed || own !== generation) return theme;
      animation = element.animate({ clipPath: [blindsPolygon(0), blindsPolygon(1)] }, {
        duration: 760, easing: 'cubic-bezier(.2,.75,.25,1)', fill: 'both', pseudoElement: '::view-transition-new(root)',
      });
      if (animation.effect?.pseudoElement !== '::view-transition-new(root)' || !animation.finished) throw new Error('Snapshot animation unavailable');
      await Promise.all([animation.finished, update, finished]);
    } catch {
      commit();
    } finally {
      if (own === generation) { cancelActive(); delete element.dataset.themeTransitioning; }
    }
    return theme;
  }
  root.XArticleTheme = Object.freeze({
    get: () => theme,
    toggle,
    dispose() { closed = true; generation++; cancelActive(); delete element.dataset.themeTransitioning; },
  });
})(globalThis);
