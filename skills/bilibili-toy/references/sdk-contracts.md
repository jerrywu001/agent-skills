# Toy SDK 契约与适配陷阱

核验：2026-12-22。来源：[当前 SDK 文档](https://www.bilibili.com/toy/publish/sdk)、[安全区专节](https://www.bilibili.com/toy/publish/sdk#safe-area)。这是摘要，不替代每次任务所用 API 的完整在线参数和返回类型。

## 1. SDK 接入、能力与回执

```html
<script src="https://s1.hdslb.com/bfs/seed/toy/app/sdk/toy-sdk.js"></script>
```

入口 `window.toy`，不是 `wx`、`xhs` 或自造 JSB。可按需要取当前官方 `toy.d.ts`，不要用旧自写声明掩盖签名差异。不要把浏览器用户会话或作者 Key 传给 SDK。

- `await toy.isSupport('ability')` 判断环境能力；仍捕获该方法的运行时拒绝。某些版本 `getRankInfo` 即使探测 true 也可能抛 unsupported。
- Web、App、平台上传预览、真实已发布 Toy 不是同一环境。方法存在或本地替身返回成功，不表示真实容器/身份/业务结果可用。
- 具体方法的签名优先于文档顶部泛化摘要。当前 `onContainerChange`、`onPlayerChange`、`onPageClose`、`onChargeUnlockChange` 的具体章节都返回同步取消函数；不能因顶部“其余返回 Promise”的概括就对取消函数调用 `.then()`。
- `unsupported`、未登录、用户拒绝、权限未获批、网络失败、空数据分开处理；失败不是空存档、零分、未付费或检查通过。
- 不在首屏为无关功能调用资料/媒体/AI/付费接口。保持与用户需求匹配的最小权限，游客降级不能偷偷写假账号数据。

## 2. 安全区：App 以 SDK 为准

`ToyContainerState` 中的 `safeArea` 包含 `top/right/bottom/left`，**单位 CSS px**；`viewport` 表示容器报告的可用尺寸。布局和点击坐标用 CSS px，只有 Canvas backing store 才独立考虑 DPR。

1. App 全屏顶部状态栏、胶囊与底部互动区会盖住边缘；直接使用 SDK `state.safeArea` 给正文/HUD留白。
2. 胶囊已经计入 `safeArea.top`。不另加固定胶囊高度、不除 DPR、不把 `env()` 再叠加到 SDK 值。
3. 沉浸态 safeArea 包括宿主占用；非沉浸态通常为0，因为容器已让开。不要强行补成固定44/88像素。
4. `onContainerChange(listener)` 订阅后先给一份当前完整状态，再在变化时回调；`changedFields` 标明变化字段。首屏快照不能替代后续尺寸、旋转和半屏更新。
5. `getContainerState()` 为 Promise 快照，主动读取的 `changedFields` 为 `[]`。若与订阅同时使用，防止晚到旧快照覆盖刚收到的新布局；卸载后不再应用回调。
6. Web 无 App 容器，容器 API 会 unsupported；使用普通浏览器布局。CSS env 只能用于确实需要的浏览器级兜底，**不能拿来估 App 宿主安全区**。
7. 2026-12-22开发最佳实践泛称“结合 CSS env”，但更具体的 SDK safe-area 专节明确不要自行估算。按此专节处理，不做两份 inset 累加。

示意（先确认能力和组件存活；应用到已有工程时不要重复增加布局层）：

```js
const apply = state => {
  const inset = state.safeArea
  for (const side of ['top', 'right', 'bottom', 'left']) {
    const n = inset?.[side]
    stage.style.setProperty(`--toy-safe-${side}`,
      `${Number.isFinite(n) && n >= 0 ? n : 0}px`)
  }
  // 按实际工程更新可用内容尺寸和 Canvas/HUD，避免设置多份 padding。
}

// onContainerChange 初次会报告当前完整状态。
const off = toy.onContainerChange(apply)
// 组件销毁时 off()；异步初始化另设 disposed/revision，拒绝迟到更新。
```

```css
/* 一个安全区所有者即可，别同时给 body、stage、Canvas、HUD 各加一遍。 */
#stage {
  box-sizing: border-box;
  padding: var(--toy-safe-top, 0px) var(--toy-safe-right, 0px)
           var(--toy-safe-bottom, 0px) var(--toy-safe-left, 0px);
}
```

- `setContainerMode({orientation, immersive})` 原子下发；方向取 `portrait/landscape/auto`，未传项保持。**Promise<void> 不是模式生效证明**：先监听，再等匹配状态。横屏切换等场景按当前文档核查是否还需沉浸模式。
- 支持边看边玩时验证半屏、切全屏、旋转、键盘和缩放；相机取景、Canvas、对话框、底部按钮都应在实际可用区。不要改 OS 窗口来假装容器适配。

## 3. 本地数据与平台存储

### 平台云存档

- `setCloudStorage(items)` / `getCloudStorage(keys?)` / `removeCloudStorage(keys)` 按**登录玩家＋当前Toy**隔离，不是全体玩家共享数据库。
- 当前最多128个 key-value；key 仅字母/数字/下划线/短横线，≤128字节，不以 `__` 开头；value 字符串≤1024字节。按 UTF-8 字节评估，不把汉字字符数当字节数。
- 原项目带点号的 key、较大 JSON、整体原子性都不能无脑搬过去。不截断、不默默改 key 造成冲突，不把未知版本/读取拒绝当新档再覆盖。
- `getCloudStorage` 未命中的 key 不返回；请求失败与“成功但没有这个键”不同。
- 先内存中运行，在过关、结算等业务检查点批量落盘；页面关闭通知不可靠，不能作为唯一存档时机。

### 共享存档

`set/get/removeSharedStorage(storageId, ...)` 按**玩家＋存档**隔离。多个获授权作者/Toy可以共享同一玩家的数据，**不是不同玩家读写同一份公共留言板**。key/value限制同上。

- `no_permission` / `not_found` 不靠重试修好；不擅自创建、授权、撤销或删除存档。
- 私有云档不会自动迁到共享档；创建者删除整个存档可能影响所有相关玩家，要独立明确授权。

## 4. 榜单、隐私与限流

- `submitScore` 需要登录，首次提交前平台完成用户数据确认。榜位1–5；分数是**绝对整数**、范围 -16777216…16777215，只保留历史最高，不是增量。
- 排行从高到低，同分先达成者靠前，名次不并列；低值优先的玩法要先确认合法映射设计，不能直接把越高越差的原值送进去。
- `getRankList` / `getRankInfo` 游客可读；`getMyRank` 是否上榜看 `ranked`，不能用 score 判断（允许零和负数）。缓存约数秒，不能承诺强实时；不轮询刷排名。
- `scoreNote` 当前≤200 Unicode码点，随成绩公开，不放标识/隐私；玩家自由输入先按平台要求检测。
- `clearScore` 只清本人指定榜位，各周期一并清。没有用户目标就不调用；客户端上报或名次不是服务端防作弊证明。
- `getUserProfile` 在确认后返回头像、昵称、可选level、当前Toy内假名标识toyOpenId；不是UID，不是匿名数据，也不能用它单独证明登录身份。不记录到公开日志或用来跨Toy追踪。
- 真正后端鉴权需用户批准后接 `getIdentityToken` 与官方标准验证流程，且先获外部服务权限；不能把 toyOpenId 当登录密钥，也不能把Token打进ZIP或URL日志。
- 云档、共享档、榜单、内容检查、付费/身份/站友等接口有 Toy整体和单玩家两层限制。当前 code307044 / type http_error；阈值未公开且可变，不编具体QPS。
- 批量、页面内缓存、结算事件调用、退避与明确失败提示；不要每帧/每键写、不并发逐键查询、不无穷重试。写超时结果未知，先核对再决定补写。

## 5. 分享与导航

- `toy.navigate` 只走B站站内；按具体 `navigate.<type>` 探测新类型，旧App可能不支持。商业页面需对应权限/归属，调用完成不是交易或目标页业务成功。
- `share({path})` / `getQrCode({path?})` 只指向**当前Toy内部相对页面**，不能给任意外站URL或用 `../` 越界；二维码不是任意文本编码器。
- `share`、`sharePicture` 当前仅App；`getQrCode` App/Web可用。分享面板打开不代表已发送/分享成功，不发奖励、不强制分享。
- 不使用 `window.open`、外链表单、跳转代理等绕站外限制。商业跳转、关闭容器、分享/媒体等按各自手势要求从明确用户操作触发。

## 6. 付费、AI、媒体与特别数据

| 能力 | 必须守住的边界 |
| --- | --- |
| `getChargeUnlock` | minPrice单位分，6元是600；只有status=ok才读unlocked，其余不能当确定未付或放行；当前预览不可用 |
| `openChargePanel` | 用户手势；Promise只表示拉起，不是已付款。SDK可通过`onChargeUnlockChange`在返回时重查，按结果原地更新，不整页刷新丢状态，不轮询重复查 |
| App-only | 按UA限制访问，减少绕过风险但不是安全鉴权边界；不把客户端门禁当服务器授权 |
| `llmChat` | 作者后台配置托管Key并开本Toy开关，需玩家登录，预览不可用；输入会审核，**输出不经过平台审核**。不把托管等于免费，不自动配置/读取Key或产生模型费用；按llmCode区分配额/拒绝/厂商错误 |
| `checkInputSafety` | 提交时合并检测，非每键调用；ok/rejected/unavailable分开，unavailable及307044不等于通过；检测通过后仍正常转义展示文本 |
| 摄像头/麦克风 | 当前App与Web公开，但仍受客户端、系统权限和用户手势限制，两项各申请；结束调用stopMedia并释放流；不得无关采集或自动上传 |
| 相册保存 | saveImageToAlbum仅App；新saveMediaToAlbum先探测。格式、体积、权限、取消、写入失败分开，不把调用发出当已保存。当前base64长度限制不同于解码后大小，大文件优先官方支持的URL路径 |
| 作者/视频资料 | 只取接口约定的当前Toy作者与合规视频范围，不当任意账号爬虫。视频区间翻页固定end，按bvid去重，空结果和失败分开 |
| `getTribeeMembership` | member/not_member/anonymous/station_unavailable与reject分开；不把查询失败当非站友，预览不支持；前端状态不作为发实物/权益凭据 |
| `getAnnualReport` | 必须重查当期可用时间/人群/授权。2026文档称12月下旬上线前返回样例，2027-03-31后下线；不能拿样例当真人年报。拒绝会关闭Toy，未满14岁等受限；不用样例兜底冒充用户数据 |
| 播放器状态 | onPlayerChange/getPlayerState仅App，position/duration/timestamp用文档单位（position/duration毫秒）；回调不是逐帧，心跳约10秒，实时进度自行按rate插值；setPlayerState多项原子设置，不每帧seek |
| `onPageClose` | 通知不保证到达、端侧不等待回执，只能尽力收尾，不能唯一依赖它写关键档 |

所有接口需覆盖拒绝、取消、失败、未知、空值、限额与晚到回执。新增接口优先重读在线文档，不根据名称推测能力或把示例账号/视频ID带进成品。
