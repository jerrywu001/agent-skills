# 文章结尾引导初始化器

`/x-article-draft init` 只打开本机设置页，不访问 X、不登录、不上传图片，也不会修改现有文章或草稿。

## 启动

1. 读取并遵守本参考文件及 [脚本说明](scripts.md)。确认没有已有的初始化器实例占用；只管理本轮启动的进程。
2. 用 Python 3 启动 `<skill-dir>/scripts/init_server.py`，默认让系统分配空闲端口。服务只绑定 `127.0.0.1`，启动输出唯一访问地址。不要指定 `0.0.0.0`、局域网地址或公网转发。
3. 记录本轮进程 PID、日志路径与打印出的 URL。优先在用户现有 Chrome 中后台新开该本地 URL，不激活标签、不抢系统焦点、不读取 Cookie/Token；若当前浏览器接口无法后台打开，就把 URL 给用户，不要切前台。
4. 观察页面的设置读取状态。设置损坏或本地服务出错时，停止保存并原样提示；不删除或重置已有配置。

Shell 可采用下面的启动模式（按实际 Skill 目录设置变量；轮询仅用于等待本轮进程的启动标记）：

```bash
SKILL_DIR="$HOME/.agents/skills/x-article-draft"
LOG="$(mktemp /tmp/x-article-draft-init.XXXXXX.log)"
python3 "$SKILL_DIR/scripts/init_server.py" >"$LOG" 2>&1 </dev/null &
PID=$!
for _ in $(seq 1 40); do
  grep -q '^Local initializer ready:' "$LOG" && break
  kill -0 "$PID" 2>/dev/null || break
  sleep 0.1
done
printf 'pid=%s log=%s\n' "$PID" "$LOG"
grep '^Local initializer ready:' "$LOG"
```

若用户完成设置并要求停止，先核对 PID 仍运行且命令行属于此 Skill 的 `scripts/init_server.py`，再停止且只停止本轮进程。不要按端口、名称或模糊进程匹配终止其他本地服务。

## 页面与保存

- 页面默认关闭、文案为空、没有配图；预览中的阳台文章为虚构示例。
- 用户需自行开启、填写文案或选择图片，并点击“保存设置”。启用时至少需要文案或配图之一；文案最多 1000 个 UTF-16 字符。
- 图片只接受 PNG/JPEG/WebP，最多 10 MiB。支持文件选择、拖放，以及先把焦点放在配图上传区，再用 macOS `⌘V` 或其他平台 `Ctrl+V` 粘贴截图。粘贴普通文本不拦截。
- 文件先写入本机短期暂存区，成功保存后才替换正式设置；关闭页面或失败不会自动覆盖配置。移除图片也需保存后才删除旧图片。下一次暂存图片时会清理超过 30 分钟的遗留暂存文件。
- 正式设置写入 `<skill-dir>/data/engagement-hook.json`，图片以受管理的随机文件名保存在同一 `data/` 目录。目录和文件只在本机，默认限制访问权限。服务只处理固定静态资源和 API 路径，要求准确匹配 Host 与同源写入 Origin，并校验内容签名、MIME、长度及摘要。
- 不添加云端/外部上传 API、X API、跨域写入或发布流程。用户明确确认保存前，不替用户点击保存。

## 后续新文章

`prepare_article.py` 在本机读取设置。未配置/关闭时行为与原编译器相同；开启时把配置文案追加到正文末尾，并把配图列入原生 Media 组件清单。只影响后续新编译的文章，不回写 Markdown 源稿，不改已有 X 草稿。若用户本次要求不带结尾引导，使用 `--without-engagement-hook`。

读取到损坏、不支持或校验不匹配的配置/图片时，编译器会报告错误并令 `ready=false`，不得静默忽略、自动修复或覆盖配置。
