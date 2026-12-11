(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const reviewId = document.querySelector('meta[name="review-id"]').content;
  const consent = $('consent'), approveButton = $('approve'), panel = $('statusPanel');
  const options = { cache: 'no-store', credentials: 'omit' };
  let state = 'loading', phase = null, busy = false, closed = false, firstState = true;
  let sequence = 0, statusFlight = null, statusController, postController;
  let view = 'reading', readingScroll = 0, concealed = false, requestedChanges = false;
  function message(title, description, kind = 'info') {
    $('statusTitle').textContent = title;
    $('status').textContent = description;
    panel.dataset.kind = kind;
  }
  function renderView() {
    document.body.dataset.view = view;
    document.body.dataset.state = state;
    $('reading').hidden = concealed;
    $('concealed').hidden = !concealed;
    $('articlePage').hidden = view !== 'reading';
    $('decision').hidden = view !== 'progress';
    $('dock').hidden = concealed || view !== 'reading';
    $('backButton').hidden = view === 'reading';
    $('viewButton').textContent = view === 'reading' ? '进度' : '正文';
    $('pageLabel').textContent = view === 'reading' ? '文章预览' : '审稿进度';
    $('hideArticle').setAttribute('aria-expanded', String(!concealed));
    $('hideArticle').setAttribute('aria-label', concealed ? '恢复文章显示' : '临时收起文章');
  }
  function goView(next) {
    if (closed || next === view) return;
    if (view === 'reading') readingScroll = window.scrollY || 0;
    view = next;
    renderView();
    if (!concealed) window.scrollTo({ top: view === 'reading' ? readingScroll : 0, behavior: 'auto' });
  }
  function revealFeedback() {
    goView('progress');
    if (!concealed) panel.focus({ preventScroll: true });
  }
  function controls() {
    const waiting = state === 'waiting';
    $('approvalForm').hidden = !waiting;
    approveButton.disabled = busy || !waiting || !consent.checked;
    approveButton.textContent = busy ? '正在保存确认…' : '确认这版文章';
    consent.disabled = busy || !waiting;
    $('needsChanges').disabled = busy || !waiting;
    $('retry').disabled = busy;
    for (const id of ['backButton', 'viewButton', 'dockAction', 'endReview', 'readAgain']) $(id).disabled = busy;
    panel.setAttribute('aria-busy', String(busy));
    renderView();
  }
  function renderSteps() {
    $('syncSteps').hidden = state !== 'approved';
    const stages = phase === 'completed' ? ['done', 'done', 'done']
      : phase === 'pending' ? ['done', 'future', 'future']
      : phase === 'received' ? ['done', 'active', 'future']
      : phase === 'syncing' ? ['done', 'done', 'active']
      : phase === 'failed' ? ['done', 'done', 'error'] : ['done', 'future', 'future'];
    ['stepConfirm', 'stepReceive', 'stepSave'].forEach((id, index) => {
      const item = $(id);
      item.className = stages[index]; item.dataset.stage = stages[index];
      if (stages[index] === 'active') item.setAttribute('aria-current', 'step');
      else item.removeAttribute('aria-current');
    });
    $('saveStepTitle').textContent = phase === 'completed' ? 'X 草稿已保存' : '保存到 X 草稿';
    $('saveStepNote').textContent = phase === 'completed' ? '可以打开继续编辑，尚未发布' : phase === 'failed' ? '未完成，请回原对话处理' : '完成后在这里查看结果';
  }
  function applyState(result) {
    if (!result || result.review_id !== reviewId || result.mode !== 'draft-only') throw new Error('预览版本不匹配，请回到原对话核对。');
    if (!['waiting', 'approved', 'expired', 'stale'].includes(result.status) || (result.status === 'approved' && result.approved !== true)) throw new Error('确认状态无法核实，请重新检查连接。');
    const incoming = result.status === 'approved' ? result.sync_phase : null;
    if (result.status === 'approved' && !['pending', 'received', 'syncing', 'completed', 'failed', 'unknown'].includes(incoming)) throw new Error('同步进度无法核实，请重新检查连接。');
    if (incoming === 'completed' && (typeof result.draft_url !== 'string' || !/^https:\/\/x\.com\/compose\/articles\/edit\/[0-9]+$/.test(result.draft_url))) throw new Error('完成信息缺少有效草稿链接，请回原对话核实。');
    const initial = firstState; firstState = false;
    state = result.status; phase = incoming;
    $('retry').hidden = true; $('connectionStatus').textContent = ''; $('draftLink').hidden = true;
    if (state === 'approved') {
      consent.checked = true;
      const labels = {
        pending: ['确认已保存', '等待助手接收，不用再点一次', 'success'],
        received: ['助手已接收', '接下来保存到 X 草稿，不会发布', 'success'],
        syncing: ['正在保存草稿', result.message || '正在处理正文和配图，完成后这里会更新', 'info'],
        completed: ['草稿已保存', '尚未发布，可以打开草稿继续编辑', 'success'],
        failed: ['同步暂未完成', result.message || '确认仍然保留，请回到原对话处理', 'error'],
        unknown: ['确认已保存', '进度暂时无法核实，请回原对话查看', 'error'],
      };
      message(...labels[phase]);
      $('notice').textContent = phase === 'completed' ? '本机预览 · 已保存草稿，未发布' : '本机预览 · 本版已确认';
      $('dockLabel').textContent = labels[phase][0]; $('dockAction').textContent = '查看进度';
      if (['completed', 'failed'].includes(phase) && typeof result.draft_url === 'string' && /^https:\/\/x\.com\/compose\/articles\/edit\/[0-9]+$/.test(result.draft_url)) {
        $('draftLink').href = result.draft_url; $('draftLink').hidden = false;
        $('draftLink').textContent = phase === 'completed' ? '打开 X 草稿' : '查看已有的部分草稿';
      }
    } else if (state === 'waiting') {
      message(requestedChanges ? '还未授权同步' : '读完后，确认这一版', requestedChanges ? '请回到原对话告诉助手需要改哪里' : '确认后只保存 X 草稿，发布仍由你决定');
      $('notice').textContent = '本机预览 · 只存草稿，不发布';
      $('dockLabel').textContent = '待你确认'; $('dockAction').textContent = '去确认';
    } else {
      message('这个版本已失效', '文章、配图已变动或链接到期，请回原对话处理', 'error');
      $('notice').textContent = '本机预览 · 当前版本已失效';
      $('dockLabel').textContent = '版本已失效'; $('dockAction').textContent = '查看说明';
    }
    renderSteps(); controls();
    if (initial && state === 'approved') revealFeedback();
  }
  function connectionError(error, uncertain = false) {
    if (closed) return;
    $('retry').hidden = false;
    $('connectionStatus').textContent = error.message || '连接中断，请检查手机与电脑是否仍在同一局域网';
    if (state !== 'approved') {
      state = 'error';
      message(uncertain ? '正在核对确认结果' : '暂时无法连接电脑', uncertain ? '回复没收到，不代表确认没保存。正在查询电脑记录，请勿重复提交' : '会自动重连，也可以重新检查连接', 'error');
      $('dockLabel').textContent = uncertain ? '正在核对确认' : '连接中断'; $('dockAction').textContent = '查看状态';
    }
    controls();
  }
  function checkStatus() {
    if (closed || busy || document.hidden || concealed) return Promise.resolve();
    if (statusFlight) return statusFlight;
    const requestId = ++sequence;
    statusController = new AbortController(); const signal = statusController.signal;
    statusFlight = (async () => {
      try {
        const response = await XArticleInteraction.fetchJSON('status', options, { signal });
        if (!response.ok) throw new Error(response.body.error || '本机预览服务暂不可用');
        if (!closed && requestId === sequence) applyState(response.body);
      } catch (error) {
        if (!closed && requestId === sequence && !signal.aborted) connectionError(error);
      } finally { statusFlight = null; }
    })();
    return statusFlight;
  }
  const monitor = XArticleInteraction.createPoller(checkStatus, {
    delay: () => state === 'approved' && !['completed', 'failed'].includes(phase) ? 1500 : 5000,
    onError: connectionError,
  });
  async function approve() {
    if (closed || busy || state !== 'waiting' || !consent.checked) return;
    monitor.stop(); statusController?.abort(); busy = true;
    const requestId = ++sequence; postController = new AbortController();
    controls(); message('正在保存确认', '正在将你确认的版本写入电脑，请稍候'); revealFeedback();
    try {
      const response = await XArticleInteraction.fetchJSON('approve', {
        ...options, method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'approve-draft-only', review_id: reviewId }),
      }, { signal: postController.signal });
      if (closed || requestId !== sequence) return;
      if (!response.ok) {
        if (response.body.review_id === reviewId && ['expired', 'stale'].includes(response.body.status)) applyState(response.body);
        else throw new Error(response.body.error || '确认未能保存，请重新检查连接');
      } else {
        if (response.body.approved !== true) throw new Error('尚未取得保存回执，正在重新检查');
        applyState(response.body);
      }
      revealFeedback();
    } catch (error) {
      if (!closed && requestId === sequence) { connectionError(error, true); revealFeedback(); }
    } finally {
      busy = false;
      if (!closed) { controls(); if (!document.hidden && !concealed) monitor.start(); }
    }
  }
  function themeLabel() {
    const dark = XArticleTheme.get() === 'dark';
    $('themeToggle').setAttribute('aria-label', dark ? '切换到浅色主题' : '切换到深色主题');
    $('themeToggle').setAttribute('aria-pressed', String(dark));
  }
  const onApprove = XArticleInteraction.throttleAsync(approve);
  const onRetry = XArticleInteraction.throttleAsync(checkStatus);
  const onOpenDraft = XArticleInteraction.throttleAsync(() => {
    const url = $('draftLink').href;
    if (/^https:\/\/x\.com\/compose\/articles\/edit\/[0-9]+$/.test(url)) window.open(url, '_blank', 'noopener,noreferrer');
  });
  const onTheme = XArticleInteraction.throttleAsync(async () => {
    if (closed) return;
    const button = $('themeToggle'); button.disabled = true; button.setAttribute('aria-busy', 'true');
    try { await XArticleTheme.toggle({ onApplied: themeLabel }); }
    finally { if (!closed) { button.disabled = false; button.setAttribute('aria-busy', 'false'); } }
  }, 800);
  const onView = XArticleInteraction.throttleAsync(() => goView(view === 'reading' ? 'progress' : 'reading'), 300);
  const onProgress = XArticleInteraction.throttleAsync(() => goView('progress'), 300);
  const onReading = XArticleInteraction.throttleAsync(() => goView('reading'), 300);
  $('themeToggle').addEventListener('click', () => { void onTheme(); });
  $('viewButton').addEventListener('click', () => { void onView(); });
  for (const id of ['dockAction', 'endReview']) $(id).addEventListener('click', () => { void onProgress(); });
  for (const id of ['backButton', 'readAgain']) $(id).addEventListener('click', () => { void onReading(); });
  $('draftLink').addEventListener('click', event => { event.preventDefault(); void onOpenDraft(); });
  approveButton.addEventListener('click', () => { void onApprove(); });
  $('retry').addEventListener('click', () => { void onRetry(); });
  consent.addEventListener('change', () => { requestedChanges = false; controls(); });
  $('needsChanges').addEventListener('click', () => {
    requestedChanges = true; consent.checked = false;
    message('还未授权同步', '请回到原对话告诉助手需要改哪里'); controls();
  });
  $('hideArticle').addEventListener('click', () => {
    concealed = !concealed; renderView();
    if (concealed) { monitor.stop(); statusController?.abort(); }
    else if (!closed && !busy && !document.hidden) monitor.start();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { monitor.stop(); statusController?.abort(); }
    else if (!closed && !busy && !concealed) monitor.start();
  });
  window.addEventListener('pagehide', () => {
    closed = true; sequence++; monitor.stop(); statusController?.abort(); postController?.abort();
    for (const action of [onApprove, onRetry, onOpenDraft, onTheme, onView, onProgress, onReading]) action.cancel();
    XArticleTheme.dispose();
  });
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
  themeLabel(); controls(); monitor.start();
})();
