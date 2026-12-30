<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), use CodeGraph before grep/find or reading code to understand or locate symbols:

- MCP: `codegraph_explore`, passing the actual project root as `projectPath`.
- Shell: `codegraph explore "<symbols or question>"`.

If there is no `.codegraph/`, skip CodeGraph. Do not initialize or refresh an index without the user's request or confirmation.
<!-- CODEGRAPH_END -->

# NoteGen 开发与 AI 交接说明

更新于 2026-12-30。新对话先读本文件及 [HTML Embed 模块说明](src/extensions/html-embed/README.md)，再检查实际 Git 状态；不要仅凭交接文字假定功能已经发布或平台已验收。

## 仓库与工作方式

- 项目是 NoteGen：本地 Markdown 笔记、信息记录、AI 辅助整理，前端 Next.js 16 / React 19 / TypeScript，桌面与手机基于 Tauri 2。
- fork：<https://github.com/TheFBplus/note-gen>，远端 `origin`。
- 上游：<https://github.com/codexu/note-gen>，远端 `upstream`。
- 本机目录：`/Volumes/Projects/Projects/Typescript/note-gen`；其他机器应以实际仓库根目录为准。这与 Unity TitanGame 无关。
- 当前功能分支：`codex/html-embed`，开发基线已合并至上游 `dev` 的 `f91758b8`（NoteGen 0.43.0，含发布后的代码块折叠修复）。提交、推送及领先/落后情况以实际 Git 为准。
- `dev` 用于同步上游；功能分支保存扩展。升级时先更新 `dev`，再合并到功能分支，解决冲突并验证。不要用覆盖目录、强制重置或强制推送替代正常合并。
- 开工必查 `git status --short --branch`、`git branch -vv`、`git remote -v`，保留现有改动。用户已授权本次实现的提交与推送，不代表未来可以自动提交、推送、合并或发布。
- `AGENTS.md` 已作为项目交接文件纳入版本控制；更新关键设计、实现和验证结果时同步维护。不要写入凭据或完整个人设置。

## 已确认的产品要求

1. 在笔记正文的段落之间显示可操作的 HTML，包括按钮、输入框、表单交互和图表；不是静态图片或单独插件面板。
2. 尽量通过独立模块扩展，减少上游源码改动和升级冲突。
3. 桌面、iOS、Android 共用功能实现；手机需适配触摸、布局、软键盘并单独验收。
4. 支持把长 HTML 放到独立文件，笔记只保存相对路径引用，使源码模式保持清爽。

## 当前实现

功能集中在 `src/extensions/html-embed/`，是随应用编译的扩展，不是可安装的社区插件。

- `htmlEmbed` 是 Tiptap 块级原子节点，Node View 使用 `sandbox="allow-scripts"` 的 iframe 和 `srcDoc`。
- 桌面 `/html` 插入；手机写作工具栏 → 块级 → HTML 嵌入。
- 编辑界面支持内联 HTML 或引用 HTML 文件，以及标题、高度、运行、停止、重新加载、展开、删除和返回正文。
- 笔记重新打开默认暂停；点击运行后执行。按钮、输入值、JavaScript 变量及 Canvas 等运行状态不写入 Markdown。
- 普通正文输入、选区、高度变化及展开不会重建 iframe；应用源码或显式重新运行会重置状态。
- 文件读取异步结果绑定当前节点与文档上下文，停止、切换笔记/工作区、销毁节点后丢弃过期结果。
- v1 内联、v2 文件引用均支持 Markdown 往返及惰性 HTML 剪贴板恢复。未知版本、错误元数据或 v2 混入非空正文时回退普通代码块，避免丢失原文。

### 存储格式

v1 内联（元数据可省略）：

````markdown
```html-embed {"version":1,"height":360,"title":"示例"}
<button onclick="this.textContent='Clicked'">Click</button>
```
````

v2 文件引用（围栏正文为空）：

````markdown
```html-embed {"version":2,"file":"./embeds/demo.html","height":360,"title":"示例"}

```
````

- 文件路径相对当前 Markdown 笔记的目录，必须仍在当前工作区内。支持中文文件名、`.html` 和 `.htm`；不接受绝对路径、URL、查询参数和片段。
- 文件必须已在本机同步且可读取，为自包含 UTF-8 HTML，最多 512 KiB 且不超过 262,144 字符；高度 120–1200 像素。
- 宿主复用原有原生命令 `plugin_read_preview_chunk` 有界读取；它已在桌面、iOS、Android 注册，检查 canonical 工作区边界并拒绝符号链接。不依赖社区插件运行时。
- 加载结果仅存内存，不把文件源码塞回笔记。文件外部修改后需要点击重新加载。
- 手机需同步 HTML 文件本体及相对目录结构。现有同步有静态资源入口，但不能假定只同步一篇 Markdown 就包含引用文件。本扩展不自动下载或改变同步策略。

### 隔离、导出与未实现范围

- CSP 在用户源码之前建立，限制外部脚本、子资源、fetch、子 frame、worker、表单目标；允许内联脚本/事件、CSS、data/blob 图片。
- 不给 iframe 同源、Tauri、本地文件、插件权限桥、弹窗或顶层导航能力；就绪/错误消息检查 frame 来源及运行 token。
- 沙箱不是进程隔离或 CPU 配额，也不保证完整网络隔离；恶意脚本仍可能耗尽 CPU 或尝试导航自身 frame。只运行可信内容。
- HTML/PDF 导出保持上游清理规则：v1 显示源码，v2 经独立 remark 插件显示引用文本。不会运行、读取或打包引用 HTML。
- 未实现：外部网页 `src`、HTML 内的多文件本地资源映射、远程脚本加载、运行状态持久化、自动刷新、移动/重命名后自动修复引用、自动将内联内容写入 HTML 文件、附件打包导出。
- 移动笔记、HTML 或把引用粘贴到其他目录后，需要手动调整路径。

## 模块入口与升级检查点

| 文件 | 职责 |
| --- | --- |
| `src/extensions/html-embed/node.ts` | 节点 Schema、Markdown/剪贴板持久化 |
| `src/extensions/html-embed/markdown.ts` | v1/v2 tokenizer、序列化、动态围栏长度 |
| `src/extensions/html-embed/extension.tsx` | Node View、编辑界面、异步生命周期及宿主选项 |
| `src/extensions/html-embed/file-path.ts` | 相对路径验证、工作区解析、选择器路径转换 |
| `src/extensions/html-embed/file-source.ts` | 有界原生读取、UTF-8/大小检查 |
| `src/extensions/html-embed/sandbox.ts` | CSP、iframe 文档、就绪/错误桥 |
| `src/extensions/html-embed/remark.ts` | 只读视图及 HTML/PDF 的文件引用降级 |
| `src/app/core/main/editor/markdown/tiptap-editor.tsx` | 注册扩展、提供笔记路径/来源上下文、手机插入动作 |
| `src/app/core/main/editor/markdown/markdown-tokenizers.ts` | 主线程及后台 lexer 的相同 tokenizer 注册顺序 |
| `src/app/core/main/editor/markdown/markdown-lexer-protocol.ts` | worker 缓存协议版本，目前为 11 |
| `src/app/core/main/editor/markdown/slash-command/` | 插入菜单及翻译接入 |
| `src/app/core/main/editor/markdown/mobile-writing-toolbar.tsx` | 手机触屏插入入口 |
| `src/components/markdown/streamdown-renderer.tsx` | 注册惰性的文件引用 remark 插件 |
| `src/extensions/locales/` | 独立 HTML Embed/定制更新文案及根布局 Provider |

后续修改优先留在独立模块。没有为本功能修改 Rust、能力配置、全局导出清理、同步模块、依赖版本或锁文件。

### 必须保留的实现约束

- Markdown 是持久化来源。主编辑器通过 `getMarkdown()` 保存，不能只修改可视化 DOM。
- 项目使用 Tiptap 3（锁文件为 3.35.3），不能直接套用依赖 Tiptap 2 的 iframe 插件。
- Tiptap 的 options getter 每次生成对象，更新时 extension 代理也可能变化。Node View 必须固定初始选项引用，不能以这些对象身份变化触发文件重读；已有 React 回归测试覆盖首次高度更新。
- 新增 tokenizer 必须兼顾主线程、后台 lexer 及注册顺序，并在协议变化时提升 worker 版本。
- 现有插件沙箱可参考，但不能将插件权限桥暴露给正文。现有代码块渲染协议仅 SVG/PNG，不应为此改成任意活动 HTML。
- 继续使用 pnpm，不混入其他锁文件或无关升级。复杂逻辑补充简体中文说明，沿用现有组件、样式和国际化约定。

## 开发与验证命令

本机验证环境为 Node 22.16.0、pnpm 10.33.0、Rust 1.100.1。仓库 `rust-toolchain.toml` 固定 1.100.1；本机已安装该工具链。旧 stable/1.88 不再适用于当前依赖，不要用 RUSTUP_TOOLCHAIN=stable 绕过仓库工具链。

```bash
COREPACK_ENABLE_AUTO_PIN=0 pnpm install --frozen-lockfile
node scripts/html-embed-fixture.mjs
node --experimental-strip-types scripts/round-trip-fixture.mjs
COREPACK_ENABLE_AUTO_PIN=0 pnpm exec tsc --noEmit --incremental false
COREPACK_ENABLE_AUTO_PIN=0 pnpm exec eslint src/extensions/html-embed scripts/html-embed-*.ts scripts/html-embed-*.tsx
COREPACK_ENABLE_AUTO_PIN=0 pnpm build
COREPACK_ENABLE_AUTO_PIN=0 pnpm tauri dev
COREPACK_ENABLE_AUTO_PIN=0 pnpm tauri build --debug --bundles app --no-sign
```

- `COREPACK_ENABLE_AUTO_PIN=0` 防止 Corepack 自动给 `package.json` 添加无关版本字段。
- `pnpm dev` 自带插件 runtime 与 Markdown worker 生成步骤，端口 3456；不要绕过后误判运行失败。
- 普通 fixture 覆盖真实 MarkdownManager、后台 lexer、v1/v2、嵌套围栏、路径边界、编码、大小和读取失败。附加 DOM/React 检查需要 jsdom，可在仓库外安装，避免改变应用依赖：

```bash
embed_test_dir=$(mktemp -d)
COREPACK_ENABLE_AUTO_PIN=0 pnpm --dir "$embed_test_dir" add jsdom@26 --ignore-scripts
HTML_EMBED_DOM_MODULE="$embed_test_dir/node_modules/jsdom/lib/api.js" node scripts/html-embed-fixture.mjs
```

附加测试覆盖真实 Editor 插入、Markdown 重开、剪贴板恢复、删除、撤销重做，以及 Node View 状态保留、重载、读取失败、回到内联模式和取消旧请求。修改后按影响范围选择检查；通过后不要无故重复全量构建。

## 已验证结果与后续优先事项

2026-10-30 已验证：

- 类型检查、相关 ESLint、全部 HTML Embed fixture、原有普通代码块往返 fixture。
- 最新前端生产构建及 macOS 调试 `.app` 打包。
- 浏览器按钮/输入、图表、390 像素布局、正文/尺寸变化时状态保留、文件更新后手动重载、HTML 导出惰性源码/引用。
- macOS Tauri 真实读取接口：正常 HTML、符号链接拦截、缺失文件、无效 UTF-8、超限、路径越界共六项。
- 打包后的真实桌面应用打开独立文件引用笔记，名字输入和计数按钮可操作。

优先待验收：iOS/Android 真机的文件同步/读取、系统选择器、触摸/软键盘与切后台恢复；各平台 Tauri 内 iframe 的宿主权限隔离专项验证。浏览器窄屏和文件读取测试不能替代这些验收。后续功能范围需用户另行确认。

## 本机演示与构建产物

- 调试应用：`src-tauri/target/debug/bundle/macos/NoteGen.app`，是未签名的本地调试包，未发布或替换 `/Applications` 中的安装版。
- 示例笔记 `HTML文件引用演示.md` 引用工作区的 `embeds/灵感实验室.html`；另有旧的 `测试html.md`。这些属于用户笔记工作区，在代码仓库之外，不纳入 Git 提交。
- 如需定位用户工作区，只读取应用设置中必要的 `workspacePath` 等字段，不要输出或提交完整 `store.json`（其中可能有凭据）。不要假定其他机器存在本机演示文件。
- 已删除所有临时验证路由、临时原生测试入口和测试 HTML。生成的 worker、构建产物、截图、应用设置、个人笔记和测试用第三方依赖均不入库。

## 2026-11-25 Todo 子任务兼容

独立 Todo Adapter 和 Chrome 扩展新增子任务字段，子任务保存在 Todo 内容 JSON 的 `subtasks` 数组中，旧 Todo 缺少该字段时按空数组处理。主 NoteGen 的 Todo 解析、桌面编辑、移动编辑和插件 records 写回必须保留该字段，避免编辑标题、描述或完成状态时丢失子任务。当前主应用显示子任务完成进度，子任务的新增、编辑和删除由 Chrome 扩展详情弹窗提供。


## 定制版云端构建（2026-10-30 配置）

2026-11-03 通知补齐：上游新 Release Issue 明确提及通知账号；构建失败使用故障 Issue 的带提及评论通知，成功在固定 `[Custom dev builds] Successful releases` Issue 记录版本/下载入口并提及账号，同时关闭故障 Issue。同一 run ID 同类结果去重；失败转成功仍通知，无变化/跳过构建不发报告，历史 Release 不补发。默认 `@TheFBplus`，可用 Repository Variable `CUSTOM_NOTIFICATION_USER` 指定单个用户；沿用 GitHub 提及邮件，不增加 SMTP、不改变个人全局通知设置。已通过 23 项控制面与 7 项提醒回归及 actionlint；没有运行云端构建或主动补发历史邮件。


2026-11-03 上游兼容合并：正常合并 `5dd1eae8`，保留上游 Wiki 元数据、Markdown 列表/AI 编辑修复及来源链接，同时注册 HTML Embed；编辑器和主/后台 lexer 的 tokenizer 顺序一致，协议升至 5，拒绝原上游 3 与定制 4 的缓存。顺应上游语言插件迁移删除德/日/葡/繁中整份旧语言文件，保留中英扩展文案；已安装其他语言插件缺自定义文案时通过上游机制回退英文。不恢复旧语言文件，不额外引入语言加载补丁。

新增 `scripts/html-embed-upstream-schema.ts` 使用与生产相同的解析扩展顺序；普通 fixture 改用该组合配置。可选 DOM fixture 自动执行 Wiki/嵌套有序列表与内联/v2 文件嵌入往返、真正 worker 入口与主线程一致性、协议/注册顺序拒绝、AI 编辑前后嵌入与 Wiki 身份保留、切换文档清除旧标记、语言插件回退。`html-embed-export-cases.ts` 执行真实 HTML/PDF 共用导出渲染并验证源码/路径惰性，以及来源上下文变化时真实 Streamdown 链接刷新；仅测试环境隔离路由和 CSS，不改生产导出清理。已通过全量 Embed 普通/DOM/React/组合/导出回归、普通 Markdown fixture、33 项云端控制面/更新渠道/上游提醒测试、更新 store 原生边界模拟、类型检查、相关 ESLint、actionlint 与定制前端生产构建。手机真机、跨版本自动安装和新版 Wiki 业务流程仍需另行验收；本轮不启动云端打包。


2026-10-31 上游合并：将 `upstream/dev` 的 `20c50087` 正常合并到功能分支，解决 `mobile-me-sheet.tsx` 冲突；保留上游的 `active` 参数、`usePathname`、同步状态与返回恢复逻辑，以及定制更新提醒。`IS_CUSTOM_BUILD` 导入移入导入区，避免紧邻函数声明产生无谓冲突。已通过冻结依赖安装、类型检查、相关 ESLint、HTML Embed 普通/DOM/React 与原 Markdown 回归、19+7+7 项云端控制面/渠道/提醒测试、更新 store 模拟原生边界检查、actionlint 和定制前端生产构建；没有通过覆盖文件、强制重置或强制推送处理。此次更新不启动新的云端打包。


2026-10-31 定制更新实现：`src/extensions/custom-updates/` 新增协议校验、检查/忽略/安装 store、桌面/手机卡片与全局更新进度阻挡层。定制构建启动查独立渠道；桌面复用现有 native updater 和 NSIS 安装检测，下载后刷盘、安装、重启，Android 打开确定版本 APK 由系统确认安装。普通构建仍走上游策略。CI 额外产出 macOS 更新归档，在独立可信任务中签名/验证 Windows/macOS 更新包；发布成功后独立 `promote-channel` 才更新 `codex/custom-update-channel/latest.json`，失败可重试该任务。签名私钥在仓库外、密码在钥匙串，两个 CUSTOM_UPDATER Secrets 已按用户确认配置；只有公钥提交。详见 `scripts/custom-release/README.md`，下方早期“仅手动下载/不生成 latest.json”描述为历史行为。旧包需一次手动过渡安装；本轮本地验证：19 项控制面、7 项桌面签名/渠道、7 项上游提醒回归及前端原生边界模拟更新测试、类型检查、相关 ESLint、actionlint、定制前端生产构建通过；真实固定私钥签名与 Ed25519 验签/篡改拒绝也通过。未进行真实跨版本自动安装验收，不应据模拟测试声称已通过各平台安装。


2026-10-31 macOS 产物修复：首次运行 attempt 2 的原生编译与 DMG 打包成功，但仅指定 dmg 导致 Tauri 清理中间 `.app`，后续架构校验报 `Expected exactly one artifact, found 0`。现改为 `bundle: app,dmg` 保留 app，仍校验主程序及 OCR helper 为 arm64，且只发布 DMG。新增保留配置/收集及错误架构拒绝的回归；本地 19 项控制面测试、7 项提醒测试与 actionlint 通过，云端修复结果需新建手动构建验证，旧任务重试仍用旧配置。

2026-10-31：macOS 构建 runner 切换为 `macos-15`，目标仍为 `aarch64-apple-darwin`。GitHub 将于 2026-11-02 停用 `macos-14`，退役前会缩容/阶段性停机；首次运行的 macOS 任务未取得 runner，Windows 和 Android 构建及 Android 签名已成功。配置变更只对新启动的运行生效，已有运行及其重试仍使用旧配置；不自动取消已有任务。

2026-10-31 调整：`custom-dev-build.yml` 已移除 schedule，仅手动构建最新 dev。新增 `upstream-release-watch.yml` 每日北京时间 11:17 或手动检查上游正式 Releases；首次建立历史基线，后续按 Release ID 创建一次提醒 Issue，不打包、不合并、不访问签名密钥。去重状态位于独立分支 `codex/upstream-release-state` 的 JSON 文件中，包含已关闭 Issue 的故障重试去重；不要删除状态分支。详见 `scripts/custom-release/README.md`。本地新增 7 项提醒回归及原 17 项控制面回归、两个工作流 actionlint 通过。下列 2026-10-30 的每日打包说明为历史配置，以本段为准。

新增 `.github/workflows/custom-dev-build.yml`，与上游 `release.yml` 独立。详情见 `scripts/custom-release/README.md`。

- 固定目标：Windows x64 NSIS、Apple Silicon DMG、Android ARM64 APK；公开仓库标准 runner，不使用付费大规格机器。
- 每日 UTC 03:17 或手动检查上游 dev，将其合并到功能分支来源的临时候选；不改写 dev/功能分支。相同来源已有已发布包时跳过，冲突或测试失败中止。
- 三平台全部成功后才公开定制 Prerelease，附来源及 SHA256。失败维护同一个 Issue，成功恢复后关闭；清理临时分支和已发布包的重复 Artifact。
- Android 使用固定的 CUSTOM_ANDROID_KEYSTORE_BASE64 / CUSTOM_ANDROID_KEYSTORE_PASSWORD / CUSTOM_ANDROID_KEY_PASSWORD Secrets，别名 Variable 可选；编译任务不接触私钥。已于 2026-10-30 在本机仓库外生成固定 PKCS12/RSA 3072 密钥（别名 notegen-custom，有效期 10000 天），密码存于 macOS 钥匙串 NoteGen Android signing password；三个 Secrets 已配置，不可每次生成临时签名替代。
- 定制 CI 设置 NEXT_PUBLIC_NOTEGEN_CUSTOM_BUILD=1：独立 custom-updates 模块停用官方渠道，查询本 fork 的定制签名更新清单，桌面按用户点击下载安装、Android 打开 APK 链接；普通本地构建不受影响，详见本节最新实现。
- 2026-10-30 已推送配置提交 f8788e80，将 GitHub 默认分支设为 codex/html-embed 并开启 Issues；Actions 页面已显示可手动运行的 Custom dev packages。Android 签名 Secrets 已配置，首次云端构建已启动，运行链接见下方。
- 配置文件与账号设置分开记录；提交、推送、云端启用状态以实际结果为准。首次三平台云端构建和安装仍需查看实际结果。
- 本轮本地验证已通过 actionlint、17 项云端控制面回归、定制/普通更新渠道回归、类型检查、相关 ESLint 和定制标志下的前端生产构建。三平台云端首轮已启动，最终产物及签名结果须查看 Actions。用户已明确授权并已完成本轮配置的提交推送、默认分支切换和 Issues 启用；命令行无 GitHub 凭据，推送通过已登录的 GitHub Desktop 完成，远端提交及仓库状态已核对。

- 首次运行：https://github.com/TheFBplus/note-gen/actions/runs/41078996240 。2026-10-30 启动后已确认 prepare 和 credentials 成功，validate 进行中；这不等于三平台打包或 APK 签名验证已通过。密钥文件与公钥证书信息保存在本机 `~/.config/notegen-signing/`（目录 700、文件 600），密码未写入仓库或明文文件。请通过钥匙串访问读取并备份密码，不要在聊天或日志中输出。

## 2026-11-03 扩展独立化

HTML Embed 插入逻辑集中到 `commands.ts`，桌面/手机菜单集中到 `menus.tsx`，宿主只拼接和调度。扩展翻译移到 `src/extensions/locales/{en,zh}.json`，根布局内的 Provider 跟随上游语言刷新、保留语言插件覆盖并补齐缺失文案；不再修改上游 messages 字典及 suggestion.tsx。定制更新 `host.ts` 统一同步兼容字段，手机个人面板恢复上游实现；面板组件不再反向写入宿主状态。普通构建不连接此适配器。必须保留官方更新隔离、编辑器注册/上下文、worker 和导出接入；此重构减少冲突，不能保证未来无需人工合并。

本轮验证：正常合并最新 `upstream/dev`（8601685c）无冲突，包含上游 Agent 差异导航；上游 en/zh 字典、suggestion.tsx 和 mobile-me-sheet.tsx 与该基线完全一致。类型检查、相关 ESLint、普通/DOM/React/worker/导出及新增宿主集成回归、原代码块往返、37 项云端控制面/签名渠道/提醒回归、更新 store 原生边界模拟、actionlint、定制模式前端生产构建均通过。本轮未启动云端打包，未执行移动真机或跨版本安装验收。

## 2026-11-03 发布安全与 macOS 签名修复

定制 CI 的 macOS 覆盖配置设 `signingIdentity: "-"`，仅 Windows 保留 `--no-sign`；收集时严格校验应用签名、只读挂载 DMG 后校验镜像内签名并比较内容，再生成更新归档。普通构建配置未修改。`sign-packages` 合并原两种签名任务，等待三平台完成并引用 `custom-release` Environment；只有该任务使用新名称 `RELEASE_ANDROID_*` / `RELEASE_UPDATER_*` 的五个环境 Secrets。不执行候选源码，不向编译任务传签名私钥。安装仍由用户点击。

GitHub 环境规则必须实际配置；`check-environment` 会提前核验 TheFBplus 审阅、自审允许、禁止管理员绕过及仅允许 codex/html-embed 分支，否则停止。迁移环境密钥后须删除旧的五个 Repository Secrets，保留本机固定密钥及加密离线备份，不能重新生成替代。此处“自审允许”是单人仓库可用性选择，不代表审批可抵御账号本身失陷。Artifact 保留七天供审批，超期需重新运行。详见 custom-release README。本轮不自动启动云端构建；配置、远端保护与密钥迁移结果须分别核对，不可仅凭 YAML 声称全部生效。

本轮本地验证：26 项控制面、7 项桌面签名/渠道、7 项上游提醒及更新 store 原生边界模拟、actionlint 均通过；用已有本地调试应用的临时副本完成真实 ad-hoc 签名、只读 DMG 挂载校验/内容比对，并验证篡改拒绝。未修改或放行已安装应用，未执行云端新构建、真实跨版本安装或移动真机验收。GitHub 已创建 custom-release 环境（ID 26115599419）；已通过公开 API 核对 TheFBplus 为必需审阅者、自审允许、管理员不可绕过。设置页再次空白，分支限制与五个 Secrets 的环境迁移暂未完成；旧仓库级 Secrets 未删除，新流程会在保护规则预检查停止。不能声称已完成全部云端保护或密钥隔离。

## 2026-11-03 定制更新代理修复

新增 `src/extensions/custom-updates/network.ts`，统一读取常规设置 `systemProxy` / `proxy`，规范化手动代理并分类网络/代理错误；清单 fetch 与桌面 updater 使用相同代理。系统模式使用原生客户端发现，不保证浏览器专用代理或 Android 系统代理可发现；不改 Rust、上游设置 UI、能力或依赖。桌面 Update 保留代理供下载；检查后改变代理则复查同一个展示版本，渠道变化不静默换版本。Android 外部浏览器下载不受应用代理控制。当前版本读到后立即写入状态，联网挂起/失败均可显示；签名验证与安装前刷盘保持原有约束。新增文案仅修改独立扩展字典。

本轮已通过更新 store 原生边界模拟（含网络挂起/失败、系统/手动代理、代理变更、渠道变更与签名拒绝）、TypeScript、相关 ESLint 及定制模式前端生产构建。Windows/Android 实际代理及跨版本安装未验收，本轮不启动云端构建。补充云端状态：此前已核对 custom-release 的完整审批/分支规则及五个 RELEASE_* 环境 Secrets，后续第 8 次构建已成功发布 0.39.2-custom.8；上段环境迁移未完成是当时状态，旧仓库级 Secrets 是否清理仍须另核对。本轮源码需要新包发布后才会生效，不能据本地验证声称旧安装版已修复。

## 2026-11-03 自有服务器更新渠道

主站 files.cheapface.top/notegen-updates，GitHub Raw/Release 备用；客户端校验仅放行该服务器版本目录与原 fork Release。定制 CI 覆盖 updater 同时配置主/备清单；普通构建配置未改。手动下载页由部署脚本生成，Android APK 同样使用服务器链接。

`server_deploy.py` 通过固定主机公钥的 SFTP-only 账号向 /pub 上传，不执行远端 shell。版本目录不可覆盖、HTTPS SHA256 校验、远端发布锁及 POSIX 原子切换清单；拒绝降级和同版本变更。私钥位于仓库外 ~/.config/notegen-signing/notegen-deploy-ed25519，新增环境 Secret RELEASE_DEPLOY_SSH_KEY；公钥不是签名密钥，不能替换现有 APK/Tauri 私钥。`sign-packages` 经一次审批完成签名/GitHub发布/服务器上传/备用渠道推进，编译隔离保持；server_only_release 输入用于恢复现有 Release，不执行编译/重新签名，recover_release.py 校验 GitHub 资产摘要和固定桌面公钥。流程仍只有两个工作流，构建仍手动。

本轮结果：53 项 Python 控制面/签名渠道/服务器事务与恢复/提醒测试、更新 store 原生边界回归、类型检查、相关 ESLint、actionlint、定制模式前端构建通过。真实 SFTP 初次拒绝公钥，经用户让宝塔修复后通过固定主机密钥登录、chroot 检查、临时文件上传、HTTPS SHA256、POSIX 覆盖式 rename；根目录及 .ssh 写入被拒绝。临时测试文件已删除，正式 latest.json 未触碰。GitHub custom-release 已核对第六个环境 Secret RELEASE_DEPLOY_SSH_KEY 存在；GitHub 不回显值，云端实际使用仍需首轮验证。未启动构建、未上传正式安装包/切换清单；旧包仍需一次过渡安装。只测本机上传不能代替 GitHub runner 到服务器连通性或三平台实际更新验收。

## 2026-11-04 发布目录混入 Android v4 辅助签名修复

运行 41659867898 第三次尝试中，prepare/validate/三平台原生包/两种签名成功，发布步骤报 Publication requires all three installers and signed desktop update files，SFTP 上传未执行。合并签名发布任务后复用 packages 目录，apksigner 默认生成的 .apk.idsig 可混入严格六文件集合。本轮将签名输出改为 android-signed，新增可信控制面 assemble 子命令，从三个中间目录按版本精确复制六个非空常规文件到空发布目录；不删除/放宽签名机制，不忽略发布校验。错误输出新增实际文件名供定位。

回归覆盖旧路径六包加 .idsig 的七文件拒绝、新组装忽略辅助文件且逐字节保留产物、缺失签名和非空目的目录拒绝；28 项控制面 + 7 项桌面渠道 + 13 项服务器发布/恢复 + 7 项提醒与 actionlint 通过。本轮未运行无关前端构建，未启动云端构建、未发布安装包或修改服务器清单。旧运行及其重试固定旧工作流，修复后需新建手动运行，server_only_release 留空；本次未成功创建 Release，不能用已有 Release 恢复模式代替构建。

2026-11-04 服务器发布超时修复：run 41758458084 的三平台编译、签名和 Release 0.39.2-custom.11 均成功，上传约 44 分钟触发旧任务 45 分钟上限。发布任务现上限 330 分钟，上传步骤 315 分钟、脚本期限 300 分钟，增加保活与无缓冲进度；隐藏暂存目录按版本保留，续传前逐字节核对前缀，最终仍完整 HTTPS 摘要校验后原子切换清单。确认无活动发布后，已清理该次遗留空锁并保留约 37 MB 暂存数据；未切换清单或启动新构建。恢复应手动填写 server_only_release=custom-dev-ub9620287bd84-s4bd39a1ce7e9，不重新签名或覆盖已有 Release。

## 2026-12-29 上游 0.43.0 合并与兼容适配

先将未提交 Todo 子任务改动（含原有 packageManager 字段）保存到 b62d4d27，在独立 worktree 的 codex/upstream-dev-043-integration 正常合并 upstream/dev f91758b8；不覆盖目录、不强制重置或推送。完成后将验证通过的合并快进到 codex/html-embed，dev 仅快进同步上游。本轮不启动云端构建或安装更新。

- 保留上游 Next.js 16 / ClientProviders、移动记录工作区、Wiki 引用、Markdown 解析及新菜单逻辑。扩展翻译和定制更新阻挡层移到 ClientProviders 的 NextIntlProvider 内；官方根布局保持原样。
- HtmlEmbed 与 WikiCitations 同时注册，主线程与 worker 使用相同 tokenizer 顺序；协议升至 11，拒绝旧定制 5 和上游 10 缓存。跟进新版 SchemaMarkdown 的 parseEditorMarkdown 和 MarkdownTaskList；组合测试必须断言实际 tokenizer 名称/顺序一致，避免只验证回退解析。
- NodeView 按输入变化重置本地读取/就绪状态以兼容新版 React lint；继续固定 options 引用，保留不重读、手动重载和过期异步取消约束。HTML/PDF 导出仍惰性处理源码和文件引用，上游预览不可导航来源的行为保持。
- 子任务规范化/双语进度独立到 src/extensions/todo-subtasks。主解析器返回子任务；桌面/手机共用 TodoRecordDetails、useRecordDetailSave 的字段级补丁与最新记录写回；旧 TodoEditDialog 也使用同一保存器，避免陈旧快照覆盖外部子任务。保留原始子任务 JSON 和未知字段，不从规范化后的展示值重建整个 Todo。插件 records 原有展开写回不丢子任务，已有真实 API 边界测试。
- 修复 Marked 18 的代码块末尾空行兼容：完整围栏从 raw 提取正文，避免每次保存多出空行。12 项代码块往返无丢失、无重复保存漂移，诊断脚本现在遇到回归返回失败。
- 新增 scripts/todo-subtasks-fixture.mjs / cases.tsx，模拟原生数据库边界并执行真实解析、共享保存 hook、插件 records API 和两种语言进度。GitHub 手动构建的 validate 中增加该回归，不增加自动触发条件，不改变签名/审批/服务器发布策略。

本轮验证：冻结依赖安装、TypeScript、相关 ESLint、HTML Embed 全量普通/DOM/React/worker/组合 schema/导出回归、12 项代码块往返、Todo 子任务真实保存/插件边界回归、61 项云端控制面/渠道/服务器/提醒测试、定制更新原生边界模拟、两个定制工作流 actionlint、定制模式前端生产构建和 Rust 1.100.1 的 cargo check --locked 通过。没有启动云端构建、签名发布或替换已安装应用；Windows/Android/iOS 真机和跨版本安装仍未验收。

## 2026-12-30 Mac runner 容量问题

第 13 次三平台构建两次尝试均通过合并、回归、Windows x64 和 Android ARM64，macos-15 因 ARM64 容量不足未取得 runner（runner_id=0、无步骤），签名发布跳过。本轮将定制 macOS runner 改为 macos-15-intel，仍指定 aarch64-apple-darwin、app,dmg。上游 build.rs 已按 TARGET 给 Swift OCR 指定 arm64-apple-macosx11.0，无需改 Rust；保持主程序/OCR helper 的严格 arm64 校验、ad-hoc 签名/DMG 内容核验和受保护发布。新增单独 helper 错架构拒绝回归。当前新运行仍重建三平台并使用新的同一版本号，不混用旧运行产物；旧运行 Re-run 不读取新配置。用户授权验证后提交推送并手动启动一次新的三平台构建；云端分配、交叉编译和最终产物结果需看实际运行，不因本地测试通过就宣称完成。

本轮本地验证：62 项发布流程/渠道/服务器/提醒回归和两个定制工作流 actionlint 通过；未修改应用运行代码，未重复前端构建。
