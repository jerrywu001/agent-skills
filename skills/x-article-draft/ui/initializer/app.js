(() => {
  'use strict';

  const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
  const MAX_COPY_UTF16 = 1000;
  const MIME_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp']);
  const $ = (selector) => document.querySelector(selector);

  const form = $('#settingsForm');
  const enabledSwitch = $('#enabledSwitch');
  const switchState = $('#switchState');
  const copyInput = $('#hookCopy');
  const charCount = $('#charCount');
  const copyPreview = $('#copyPreview');
  const hookPreview = $('#hookPreview');
  const imagePreview = $('#imagePreview');
  const imageThumb = $('#imageThumb');
  const imageName = $('#imageName');
  const dropZone = $('#dropZone');
  const fileInput = $('#imageFile');
  const chooseImage = $('#chooseImage');
  const removeImage = $('#removeImage');
  const saveButton = $('#saveSettings');
  const saveStatus = $('#saveStatus');

  let ready = false;
  let busy = false;
  let stagedToken = null;
  let stagedObjectUrl = null;
  let imageRemovalRequested = false;
  let currentConfig = { enabled: false, copy: '', image: null };

  function status(message, kind = '') {
    saveStatus.textContent = message;
    if (kind) saveStatus.dataset.kind = kind;
    else delete saveStatus.dataset.kind;
  }

  function setBusy(value) {
    busy = value;
    enabledSwitch.disabled = !ready || busy;
    copyInput.disabled = !ready || busy;
    chooseImage.disabled = !ready || busy;
    fileInput.disabled = !ready || busy;
    removeImage.disabled = !ready || busy || (!stagedToken && !currentConfig.image);
    saveButton.disabled = !ready || busy;
    dropZone.setAttribute('aria-disabled', String(!ready || busy));
  }

  function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
  }

  function imageMime(file) {
    if (MIME_TYPES.has(file.type)) return file.type;
    const match = /\.([a-z0-9]+)$/i.exec(file.name || '');
    if (!match) return '';
    const ext = match[1].toLowerCase();
    if (ext === 'png') return 'image/png';
    if (ext === 'jpg' || ext === 'jpeg') return 'image/jpeg';
    if (ext === 'webp') return 'image/webp';
    return '';
  }

  async function validateImageDecode(file) {
    if (typeof createImageBitmap !== 'function') throw new Error('当前浏览器无法安全预检图片。');
    const bitmap = await createImageBitmap(file);
    try {
      if (!bitmap.width || !bitmap.height) throw new Error('图片尺寸无效。');
    } finally {
      bitmap.close();
    }
  }

  function makePlaceholder() {
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', '0 0 64 52');
    svg.setAttribute('aria-hidden', 'true');
    const rect = document.createElementNS(svgNs, 'rect');
    rect.setAttribute('x', '7'); rect.setAttribute('y', '7'); rect.setAttribute('width', '50');
    rect.setAttribute('height', '38'); rect.setAttribute('rx', '4'); rect.setAttribute('fill', 'none');
    rect.setAttribute('stroke', 'currentColor'); rect.setAttribute('stroke-width', '1.5');
    const circle = document.createElementNS(svgNs, 'circle');
    circle.setAttribute('cx', '22'); circle.setAttribute('cy', '20'); circle.setAttribute('r', '4');
    circle.setAttribute('fill', 'none'); circle.setAttribute('stroke', 'currentColor'); circle.setAttribute('stroke-width', '1.5');
    const path = document.createElementNS(svgNs, 'path');
    path.setAttribute('d', 'm12 39 13-12 8 7 8-10 11 15'); path.setAttribute('fill', 'none');
    path.setAttribute('stroke', 'currentColor'); path.setAttribute('stroke-width', '1.5');
    path.setAttribute('stroke-linecap', 'round'); path.setAttribute('stroke-linejoin', 'round');
    svg.append(rect, circle, path);
    const label = document.createElement('span');
    label.textContent = '配图预览';
    imagePreview.replaceChildren(svg, label);
    imagePreview.classList.remove('has-image');
    imagePreview.setAttribute('aria-label', '暂无配图');
    imageThumb.textContent = '暂无图片';
  }

  function renderImage(url, label) {
    if (!url) {
      makePlaceholder();
      return;
    }
    const previewImg = document.createElement('img');
    previewImg.src = url;
    previewImg.alt = '文章结尾配图预览';
    const thumbImg = document.createElement('img');
    thumbImg.src = url;
    thumbImg.alt = '已选择配图缩略图';
    imagePreview.replaceChildren(previewImg);
    imagePreview.classList.add('has-image');
    imagePreview.setAttribute('aria-label', '已选择配图：' + label);
    imageThumb.replaceChildren(thumbImg);
  }

  function renderPreview() {
    const copy = copyInput.value;
    if (copy.trim()) {
      copyPreview.textContent = copy;
      copyPreview.classList.remove('is-empty');
    } else {
      copyPreview.textContent = '填入引导文案后，会显示在这里。';
      copyPreview.classList.add('is-empty');
    }
    charCount.textContent = `${copy.length} / ${MAX_COPY_UTF16}`;
    charCount.dataset.kind = copy.length > MAX_COPY_UTF16 ? 'error' : '';
    const enabled = enabledSwitch.getAttribute('aria-checked') === 'true';
    switchState.textContent = enabled ? '已启用' : '未启用';
    hookPreview.classList.toggle('is-off', !enabled);
  }

  function setImageName(name, detail) {
    imageName.textContent = name;
    const hint = $('#pasteHint');
    if (detail) hint.textContent = detail;
    else hint.textContent = '点击“选择图片”、拖放文件，或先聚焦此区域再按 ⌘V / Ctrl+V 粘贴截图。';
  }

  async function deleteStage(token) {
    if (!token) return;
    try {
      await fetch(`/api/stage/${encodeURIComponent(token)}`, { method: 'DELETE', credentials: 'same-origin', cache: 'no-store' });
    } catch (_) {
      // Old staging data is removed automatically after the local expiry window.
    }
  }

  function releaseStagedPreview() {
    if (stagedObjectUrl) URL.revokeObjectURL(stagedObjectUrl);
    stagedObjectUrl = null;
  }

  async function stageFile(file) {
    if (!ready || busy || !file) return;
    const mime = imageMime(file);
    if (!mime) {
      status('格式不支持；请选择 PNG、JPG 或 WebP 图片。', 'error');
      return;
    }
    if (file.size <= 0 || file.size > MAX_IMAGE_BYTES) {
      status('图片大小不符合要求；最大为 10 MiB。', 'error');
      return;
    }
    try {
      await validateImageDecode(file);
    } catch (_) {
      status('图片内容无法解码；请选择有效的 PNG、JPG 或 WebP 图片。', 'error');
      return;
    }

    setBusy(true);
    status('正在将图片暂存到本机…');
    try {
      const response = await fetch('/api/stage', {
        method: 'POST',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'Content-Type': mime },
        body: file,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || '本机暂存失败。');

      const oldToken = stagedToken;
      stagedToken = result.token;
      imageRemovalRequested = false;
      releaseStagedPreview();
      stagedObjectUrl = URL.createObjectURL(file);
      renderImage(stagedObjectUrl, file.name || '剪贴板截图');
      removeImage.hidden = false;
      setImageName(file.name || '剪贴板截图', `${result.mime_type.replace('image/', '').toUpperCase()} · ${formatSize(result.bytes)} · 尚未保存`);
      if (oldToken) void deleteStage(oldToken);
      status('图片已暂存；点击“保存设置”后才会替换本机配图。', 'success');
    } catch (error) {
      status(`图片未能暂存：${error.message || '本机服务暂不可用。'}`, 'error');
    } finally {
      setBusy(false);
    }
  }

  function pasteImage(event) {
    const transfer = event.clipboardData;
    if (!transfer) return;
    const items = Array.from(transfer.items || []);
    let imageFile = null;
    for (const item of items) {
      if (item.kind === 'file' && MIME_TYPES.has(item.type)) {
        imageFile = item.getAsFile();
        if (imageFile) break;
      }
    }
    if (!imageFile) {
      const files = Array.from(transfer.files || []);
      imageFile = files.find((file) => MIME_TYPES.has(imageMime(file))) || null;
    }
    if (imageFile) {
      event.preventDefault();
      void stageFile(imageFile);
    }
  }

  async function loadConfig() {
    try {
      const response = await fetch('/api/config', { credentials: 'same-origin', cache: 'no-store' });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || '读取本机设置失败。');
      currentConfig = result;
      copyInput.value = result.copy || '';
      enabledSwitch.setAttribute('aria-checked', String(result.enabled === true));
      if (result.image) {
        const src = `/api/image/current?v=${encodeURIComponent(result.image.sha256)}`;
        renderImage(src, '已保存配图');
        setImageName(result.image.filename, `${result.image.mime_type.replace('image/', '').toUpperCase()} · ${formatSize(result.image.bytes)} · 已保存`);
      } else {
        makePlaceholder();
        setImageName('还没有选择配图');
      }
      ready = true;
      setBusy(false);
      removeImage.hidden = !result.image;
      removeImage.disabled = !result.image;
      status(result.saved ? '已读取本机设置。' : '尚无已保存设置，当前默认关闭。');
      renderPreview();
    } catch (error) {
      ready = false;
      setBusy(false);
      status(`读取失败，未更改任何内容：${error.message || '请检查本机服务。'}`, 'error');
      dropZone.setAttribute('aria-disabled', 'true');
      setImageName('本机设置不可用', '为避免覆盖已有配置，当前不能保存。');
    }
  }

  function currentHasImage() {
    if (imageRemovalRequested) return false;
    return Boolean(stagedToken || currentConfig.image);
  }

  async function saveSettings(event) {
    event.preventDefault();
    if (!ready || busy) return;
    const copy = copyInput.value;
    if (copy.length > MAX_COPY_UTF16) {
      status('引导文案超过 1000 个 UTF-16 字符，请缩短后再保存。', 'error');
      return;
    }
    const enabled = enabledSwitch.getAttribute('aria-checked') === 'true';
    if (enabled && !copy.trim() && !currentHasImage()) {
      status('启用前请填写引导文案或选择一张配图。', 'error');
      return;
    }

    setBusy(true);
    status('正在保存到本机 Skill 目录…');
    try {
      const response = await fetch('/api/save', {
        method: 'POST',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          enabled,
          copy,
          image_token: stagedToken,
          remove_image: imageRemovalRequested,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || '本机保存失败。');
      currentConfig = result;
      stagedToken = null;
      imageRemovalRequested = false;
      releaseStagedPreview();
      if (result.image) {
        const src = `/api/image/current?v=${encodeURIComponent(result.image.sha256)}`;
        renderImage(src, '已保存配图');
        setImageName(result.image.filename, `${result.image.mime_type.replace('image/', '').toUpperCase()} · ${formatSize(result.image.bytes)} · 已保存`);
        removeImage.hidden = false;
      } else {
        makePlaceholder();
        setImageName('还没有选择配图');
        removeImage.hidden = true;
      }
      removeImage.disabled = !result.image;
      status('已保存。设置只会用于之后新建的文章。', 'success');
      renderPreview();
    } catch (error) {
      status(`保存失败，现有设置未被替换：${error.message || '请确认本机服务仍在运行。'}`, 'error');
    } finally {
      setBusy(false);
    }
  }

  enabledSwitch.addEventListener('click', () => {
    const enabled = enabledSwitch.getAttribute('aria-checked') !== 'true';
    enabledSwitch.setAttribute('aria-checked', String(enabled));
    renderPreview();
  });
  copyInput.addEventListener('input', renderPreview);
  chooseImage.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => {
    const file = fileInput.files && fileInput.files[0];
    if (file) void stageFile(file);
    fileInput.value = '';
  });
  dropZone.addEventListener('paste', pasteImage);
  dropZone.addEventListener('dragover', (event) => {
    if (!ready || busy) return;
    event.preventDefault();
    dropZone.classList.add('is-dragging');
  });
  dropZone.addEventListener('dragleave', (event) => {
    if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('is-dragging');
  });
  dropZone.addEventListener('drop', (event) => {
    if (!ready || busy) return;
    event.preventDefault();
    dropZone.classList.remove('is-dragging');
    const file = Array.from(event.dataTransfer?.files || []).find((candidate) => MIME_TYPES.has(imageMime(candidate)));
    if (file) void stageFile(file);
    else status('没有找到可用图片；请选择 PNG、JPG 或 WebP。', 'error');
  });
  removeImage.addEventListener('click', async () => {
    if (!ready || busy) return;
    const token = stagedToken;
    const hasSavedImage = Boolean(currentConfig.image);
    stagedToken = null;
    imageRemovalRequested = hasSavedImage;
    releaseStagedPreview();
    if (token) await deleteStage(token);
    makePlaceholder();
    if (hasSavedImage) {
      setImageName('配图将在保存后移除', '已保存配图会在保存后从本机删除。');
      status('配图移除待保存；当前已保存图片仍保留。');
    } else {
      setImageName('还没有选择配图', '未保存配图已从本机暂存区移除。');
      status('已移除未保存配图；没有更改已保存设置。');
    }
    removeImage.hidden = true;
    renderPreview();
  });
  form.addEventListener('submit', saveSettings);
  window.addEventListener('beforeunload', releaseStagedPreview);

  makePlaceholder();
  loadConfig();
})();
