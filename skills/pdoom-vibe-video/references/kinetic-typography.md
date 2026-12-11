# Kinetic typography — 文字不仅是字幕

源码依据：`app/src/engine/type.ts` 的字体注册、字形布局、Path2D 轮廓与点采样；`scenes/open.ts` 工程图式字形与文字列；`loss.ts` 曲线路径和层级反转；`prompt.ts` 词/Token 入场；`hook.ts` 全屏重拍字形/字宽实例；`room.ts` 字形碎片、O 的冲击波、空间纸板；`shoggoth-glsl.ts` 世界平面字形及深度遮挡。可用 `stroke.ts` 等时先查当前 checkout。以下是技法，不是要求全部使用。

- Screen typography：完整词组、层级对比、精确字宽。利用真实 glyph bounds、字距和字体文件；依据用户要求计算画面可用区，检查旋转、stretch/overshoot 和 post zoom 的最大包围盒。没有指定 92–95% 等数值时由版式决定，不能将之前案例偏好变为所有项目硬约束。
- Path typography：按弧长分布字形，沿路径切线旋转，遇到急弯处理字距、翻面和可读性。查 `loss.ts` 的曲线、相机投影和绘字逻辑。
- Spatial typography：将字形锚在世界平面或实际几何上，按相机投影；定义哪些字需要被遮挡，哪些是屏幕阅读层。不能简单贴在 3D 背景上就宣称空间排版。
- Glyph transformation：以轮廓、采样点或可控遮罩为输入，变形为能量环、轨迹、几何或碎片；前后形态有匹配关系，粒子身份跨子帧稳定。优先读原 `type.ts` 与 `hook.ts`/`room.ts`。
- Semantic typography：选择与含义一致的动作（下降、翻转、增长、拆解、冻结）；词与动作同一叙事事件，而不只每拍缩放。逐词对齐用真实歌词数据；无歌词可用用户指定时间或事件。

## 实现规则

每段标记 `typography` 的 role（none / screen / path / spatial / glyph / mixed）、内容、字体、锚点、读字时间、预期遮挡与验收（例如词宽、边距、遮挡是设计而非错误）。字体 fallback 或缺字要披露、必要时重新选合法字体。线性 HDR 中的骨白等正常文本不得因无意义 bloom 发糊；按目标风格检查图层、mask 与实际输出，而非套原作配色。必要时安排短暂静止让读者看清。关键帧、最大形变/近裁面/转场前后、连续片段都需检查；有意破碎或遮挡先经过完整可读阶段，或明确说明非阅读型用途。
