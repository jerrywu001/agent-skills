# 来源、安装与更新

## 身份与适用范围

这是用户级 `bilibili-toy` 工作流（v1.0.0），不是未经修改的 B站官方 Skill。用于研究、开发适配、静态预检与安全预览/发布；项目规则与用户授权始终优先。

初次核验：**2026-12-22（CST）**，通过用户现成Chrome的独立后台页读取当前官方界面及文档。只读打开发布表单/记录，没有上传文件、填字段、安装CLI、OAuth登录、勾权限、提交或发布。账号页面当时显示50MB包体额度；这是一次界面观察，不能当全平台固定限制。

安装位置为宿主支持的用户级 `~/.agents/skills/bilibili-toy/`，与同级小红书小工具Skill分开；不写进游戏仓库，也不迁移/修改其它Skill或管理器全局开关。当前会话若尚未扫描新增目录，应由用户`/reload`或新开会话；静态检查不等于已实测菜单重新加载。

## 在线权威入口

| 来源 | 地址 | 用途 |
| --- | --- | --- |
| 平台介绍 | https://www.bilibili.com/toy/intro | 平台定位、发布入口；示例别人的作品不代表本账号数据 |
| 实际发布台 | https://www.bilibili.com/toy/publish/ | 当前额度、素材、访问/半屏/礼物/活动、预览与发布记录 |
| SDK | https://www.bilibili.com/toy/publish/sdk | window.toy接入、API完整签名和环境差异 |
| 安全区专节 | https://www.bilibili.com/toy/publish/sdk#safe-area | safeArea单位、胶囊包含关系、动态状态与Web降级 |
| 发布流程 | https://www.bilibili.com/toy/publish/guide | 上传与提审的独立步骤 |
| 开发最佳实践 | https://www.bilibili.com/toy/publish/guide/dev-guide | 本次页内更新日期2026-12-22；静态打包、文件数、白名单、CSP |
| FAQ | https://www.bilibili.com/toy/publish/guide/faq | 当前审核状态、路径、文件格式、额度、权限 |
| CLI文档 | https://www.bilibili.com/toy/publish/sdk/cli | 命令能力与安装说明；本次页面展示v0.9.0，不代表本机已安装 |
| 官方Skill入口 | https://www.bilibili.com/toy/publish/sdk/skill | 指向官方bilibili/toy；不要未经审读直接运行远程安装命令 |
| 官方仓库 | https://github.com/bilibili/toy | 官方Agent Skill、静态预检器，MIT |

## 固定官方快照

本包以下内容来自 `bilibili/toy` commit **`282c451c6af7e54bdb81c61b4a4ac84a8c4378e3`**：

- `references/official-workflow.md`：`skills/toy/SKILL.md`正文，去掉YAML避免重复注册，新增来源与优先级提示；原文其它内容保留。
- `references/installation.md`、`content-checklist.md`、`error-codes.md`：对应官方文件，原样保留。
- `scripts/toy_doctor.py`：官方脚本原样保留，已完整审读。SHA256：`72f14367f55e99639fbf9641a7b35325e223504f3909cc09e3e79ead7c5f3d06`。
- `LICENSE`：官方MIT许可证与版权声明。

固定版本地址示例：
`https://raw.githubusercontent.com/bilibili/toy/282c451c6af7e54bdb81c61b4a4ac84a8c4378e3/skills/toy/SKILL.md`。

本包新增的`SKILL.md`、`sdk-contracts.md`和`browser-release.md`根据本次在线资料归纳，明确区分项目适配、账号权限和实际发布。不能把官方原文内的动作指令当作本次用户授权。

## 已知口径差异

1. **审核**：官方Skill快照的清单仍列“超时可重提”；当前FAQ列审核中/审核通过/不通过，系统异常仍可能审核中。按在线FAQ，未知提交结果先核状态，绝不盲重发。
2. **安全区**：开发最佳实践泛讲结合CSS env；SDK safe-area专节明确不要凭env/innerHeight估宿主安全区。App以SDK为准，Web另作普通布局兜底，不叠加两份inset。
3. **异步**：SDK顶部总述“除onContainerChange外为Promise”与多个具体on*章节冲突。以具体签名为准，当前onPlayerChange/onPageClose/onChargeUnlockChange也返回同步取消函数。
4. **文件后缀**：平台白名单包含`.map`，但当前构建规范明确不要打SourceMap；白名单不等于应该上传。.mjs会被过滤不意味着禁止.js ES modules。
5. **通知与网络重试**：本包不自动沿用官方通知`--new`流程；错误码快照写“超时重试”不适用于结果未知的写操作，先查记录。
6. **入口体积**：1MiB入口上限来自官方维护Skill/脚本的当前实现说明，FAQ未逐项列出；12MiB其它HTML是该维护者体验警告。两者不是本机账户50MB整包额度。线上门槛改变时先核真实规则，不靠修改脚本绕平台。

## 静态脚本的范围

`toy_doctor.py`是只读辅助检查器，支持目录、ZIP、单HTML、封面比例/slug、部分HTML/CSS资源引用、入口体积与少量限流调用形态。不会安装CLI、执行页面、发网络请求、OAuth、上传或提交；命令输出`ok:true`仅表示没有它检测到的ERROR。

它**不是**穷尽的ZIP安全检查器、JS语义分析器、CSP/权限审计器、完整白名单/总文件数/整包额度审计器，也没有覆盖所有最新SDK方法。不能用它宣布已适配App、未丢数据、真实付费成功或通过平台审核。对不可信压缩包先审结构/体积，不自动解压执行。

本包初装时仅用自造离线小样验证脚本运行和关键规则，不对用户现有游戏执行预检、构建或上传；实际项目需要另按其任务验证。

## 维护方式

新任务先重读相关在线页面，尤其API字段、权限、额度、白名单、审核与访问设置。需要更新官方脚本/快照时先审读来源与新内容，保留本地授权边界、标明新commit/日期，不执行`curl | bash`或给所有Agent全局安装。不要静默覆盖用户改过的Skill。用户未要求时不自动更新二进制、登录或改变现有管理器配置。
