# bilibili-toy

B站 Toy 的研究、开发适配、打包和安全发布工作流。基于当前官方SDK文档与官方Toy CLI Skill，补充动态安全区、半屏、多端降级、存档和授权边界。不是B站官方产品，也不承诺过审或获得流量。

## 安装与使用

```bash
npx skills add jerrywu001/agent-skills --skill bilibili-toy
```

或将本目录完整放入客户端支持的Skill目录。`SKILL.md`以外的参考、脚本和许可证也要保留。用户级安装需按当前客户端或安装器显式选择全局作用域；活跃会话按客户端规则重新加载。

示例提示词：

```text
使用 bilibili-toy，先检查这个现有项目能否适配B站Toy。
核对当前SDK、安全区和静态包规范；只做本地检查，不上传、不提审、不发布。
```

```text
使用 bilibili-toy，为已有Toy准备更新包。
保留原ID和slug，先预检，再在我授权上传后生成预览；等我明确确认才提交审核。
```

## 关键边界

- Toy SDK需要主动加载，入口`window.toy`；不照搬微信/小红书的SDK接入假设。
- App安全区用SDK `state.safeArea`，单位CSS px，胶囊已计入top；订阅`onContainerChange`更新，不用CSS env自己估宿主占位，也不再叠加一份inset。
- 生产包部署到`/toy/<slug>/`，资源相对路径，SPA优先hash路由；`.mjs/.ts/.py`会被平台过滤，不能当运行资源直接上传。
- 账号整包上限以当次发布页为准；封面/图标、入口HTML限额、总文件数、CSP/精确外域权限分别检查。
- 研究、本地制作、CLI安装/OAuth、上传预览、提交审核、绑定/删除/收费是不同授权。默认不启用云、榜单、AI或付费能力，不读取会话凭据。
- 平台SDK与政策会更新；在线具体条款优先于固定快照，不把未知提交结果直接重发。

## 静态预检与离线测试

```bash
python3 scripts/toy_doctor.py /absolute/path/to/dist --json
# 可按需加 --poster cover.png --slug my-toy
```

辅助脚本仅需Python标准库；本包离线用例在Python3.9验证，不会安装CLI、访问账号、联网、上传或执行应用：

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

ERROR应先修，WARN即使返回`ok:true`也需要说明。该脚本不覆盖完整JS语义、CSP/权限、白名单、ZIP安全、整包额度/文件数、业务回执或App真机，不能把静态通过说成平台过审。不会因安装Skill自动运行任何脚本。

## 文件与来源

- `SKILL.md`：任务分流与预览—确认—提审流程。
- `references/sdk-contracts.md`：SDK、安全区、数据、榜单、媒体/AI/付费边界。
- `references/browser-release.md`：后台操作与发布表单。
- `references/sources.md`：日期、官方URL、固定commit和已知口径差异。
- `references/official-workflow.md`及其他官方参考：带优先级提示的离线快照。
- `scripts/toy_doctor.py`：原样保留的官方预检器。

本包为通用分发版，不附作者的账号、会话、密码、API Key、实名材料或真实游戏包。实际项目、上传文件与验证记录放在独立工作区，不写回Skill目录。

官方参考和脚本来自[bilibili/toy](https://github.com/bilibili/toy)，保留其[MIT许可证](LICENSE)及版权；本库原创补充采用仓库根MIT。官方SDK、平台服务与第三方素材遵循各自条款，静态参考不代表当前客户端能力或账户权益。
