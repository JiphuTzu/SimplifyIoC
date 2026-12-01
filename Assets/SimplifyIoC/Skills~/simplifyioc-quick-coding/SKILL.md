---
name: simplifyioc-quick-coding
description: 按 SimplifyIoC 2.2.0（Unity 分层 MVCS / IoC）快速生成业务代码。用户要求新增功能、信号、命令、界面/View、注入绑定、跨 Bootstrap 共享或启动入口，或说「按框架快速编程」「用 SimplifyIoC 实现 X」时使用。默认 View 承接全部逻辑、不生成 Mediator；UI 继承 SimplifyUI；绑定与 UI 调用用链式风格；UI 静态化到 prefab 由助手直接落地；View 之间用 Show<T>() 切换。产出 Bootstrap / Signal / Command / UI / View 与绑定并校验约束。
agent_created: true
---

# SimplifyIoC 快速编程

## 定位

面向框架使用者：把需求翻译成 SimplifyIoC **2.2.0** 的业务代码，不改框架源码。签名疑问以 `Assets/SimplifyIoC/` 源码为准；安装与背景见同目录 `README.md`（生成代码时无需加载）。

## 默认约定（优先级高于框架文档里的通用示例）

1. **View 承接全部逻辑，不使用 Mediator。** 不生成 `Mediator` / `Mediator<TView>`，不写 `BindView<V, M>()`，不覆写 `BindViews()`。框架在 `MediationBinder.Trigger(Awake)` 中即使 View 没有 Mediator 绑定也会注入并执行 `[ListensTo]` 挂载，故 `[Inject]` / `[PostConstruct]` / `[ListensTo]` 在纯 View 下照常生效；但 `[Child]` / `[BindEvent]` / `[BindMethod]` / `[MainThread]` 只有 `SimplifyUI` 首次 `Start` 自动解析，普通 View 需显式跑解析链（见 `references/api.md`）或改用 `[SerializeField]` / `transform.Find`。
2. **UI 以 `SimplifyUI` 为基类**（`SimplifyIoC.UI`），它继承 `View` 并提供 `Show<T>()` / `Signal<T>()` / `uiSettings` / `Init()` / `OnShow()` 等能力；`UISettings` / `UIType` / `IPrefabCreator` 在 `SimplifyIoC.Settings`，声明式特性在 `SimplifyIoC.Utils`。只有非 UI 的场景表现层才直接继承 `View`。
3. **优先链式编程**：绑定写完整 fluent 链，业务侧用 `BindValue` / `BindCommand` / `BindHandler` 便捷方法，UI 配置用返回 `this` 的 `SetXxx()`，避免中间变量分步赋值。
4. **UI 静态化到 prefab，由助手直接编辑落地**：场景与 Prefab 布局由助手直接改文件，不让用户手动搭建，也不在运行时用代码创建 UI。新增 UI 时补齐层级、组件与序列化引用，命名与 `[Child]` 路径一致；代码不做布局修正（补 `sizeDelta`、改 `anchorMin/Max`、`offsetMin/Max` 等）。每个 `SimplifyUI` 都要有对应 `.prefab` 并登记到 `CustomPrefabCreator`（`DefaultPrefabCreator._views`），脚本只用 `[SerializeField]` / `[Child]` 引用，不写 BuildUI 式拼装。prefab 保存位置先询问，未指定则默认与 `UISettings` 资产同目录。
5. **View 之间切换一律 `Show<T>()`，不用信号中转**：A 切 B 写 `Show<B>(); Hide();`，先显示目标 View 再销毁当前 View。不要为“打开某 View”或“通知另一个 View 刷新”新增 `OpenXxxSignal` / `XxxChangedSignal`；共享数据放静态服务或存储，由新 View 在 `Init()` / `OnShow()` 自行读取。`disposeOnHide` 保持默认 `true`，不覆写 `false` 复用实例。

## 工作流

### 第 1 步：读资料

生成前加载 `references/api.md`（API 与签名）和 `references/pitfalls.md`（硬约束与反模式）；需要新增/修改 Prefab 时再加载 `references/prefab-yaml.md` 并使用 `scripts/prefab_yaml.py` 的模板，不去 Unity 安装目录或 `Library/PackageCache` 找 YAML。资源索引见文末。

### 第 2 步：需求映射分层

按需求选最小文件集：

| 需求 | 产出 | 绑定位置 |
| --- | --- | --- |
| 应用/场景启动入口 | `XxxBootstrap : SimplifyBootstrap`（内含私有嵌套类 `StartupCommand`） | 覆写 `Launch()` → `SetStartupCommand<StartupCommand>()` + `base.Launch()` |
| 一个交互或业务事件 | `XxxSignal` + `XxxCommand` | `BindCommands()` → `BindCommand<S, C>()` |
| 纯服务/数据单例 | 接口 + 实现 | `BindValues()` → `BindValue<I, V>()` |
| UI 界面（面板/弹窗/Toast） | `XxxUI : SimplifyUI` | 不绑定视图；只绑它用到的信号与服务 |
| 非 UI 场景表现层 | `XxxView : View` | 同上 |
| UI 基础设施 | `UISettings` 资产 + 一次 `InitRoots(screen, overlay, popup)`（三参） | `BindValues()` → `BindValue(uiSettingsAsset)` |
| 跨场景共享实例 | 无需新增类型 | **链根**一处 `BindValue<I, V>(true)` |
| 事件只需调用一个服务方法 | 无需 Command | `BindCommands()` → `BindHandler<S, TService>(...)`（与 `BindCommand` 互斥） |

判断原则：数据向下走注入绑定，事件横向走 Signal → Command，表现层逻辑留在 View / SimplifyUI。禁止用 `[Inject]` 或绑定值传递一次性事件数据。

### 第 3 步：套模板落地（含链式规范）

1. 用 `assets/templates/` 骨架替换 `{{FEATURE}}`、`{{ROOT_NS}}`（默认 `Aixuma`）、`{{PAYLOAD_*}}`。MonoBehaviour 派生类独占同名 `.cs`；**启动命令例外**，写成 `SimplifyBootstrap` 派生类内的 `private class StartupCommand : Command`，不单独建文件。命名空间按目录：`{ROOT_NS}.Bootstraps` / `.Commands` / `.Signals` / `.Views`（或 `.UI`），框架类型用 `SimplifyIoC.*`。文本一律 **LF**；`.meta` 交由 Unity 自动生成，不手写 GUID。
2. 绑定写 `BindCommand<ScoreSignal, AddScoreCommand>(true)` / `BindValue<IScore, ScoreService>()` / `BindHandler<ScoreChangedSignal, IScoreService, int>((svc, n) => svc.Add(n))`；UI 内派发写 `Signal<ScoreChangedSignal>().Dispatch(score)`。直接操作 binder 时修饰串放尾部：`.To<A>().To<B>().InSequence()` / `.Once()`。注意 `SimplifyUI.Signal<T>()` 是方法、`SimplifyIoC.Signals.Signal<T>` 是类型；信号字段用 `[Inject]` 属性注入，不写 `Signal<T>` 类型成员。
3. UI 生成：`SimplifyUI` 内写 `Show<XxxUI>().SetTitle(title).SetData(data)`；Bootstrap / Command 等没有 `Show<T>()` 的地方写 `uiSettings.CreateView<XxxUI>().SetTitle(title).SetData(data)`。两者返回 T，`SetXxx()` 返回 this；`InitRoots(...)` 也返回 `UISettings`。关界面用 `Hide()`。
4. UI prefab 与脚本一并落地：由助手直接编辑 prefab 并挂上 UI 脚本，用 `scripts/prefab_yaml.py` 生成节点、接好 `m_Children` / `m_Father` / 组件引用，保存前 `verify()` 确认无悬空 fileID，登记到 `CustomPrefabCreator`；其余布局与引用约束按默认约定 4。
5. 覆写生命周期先调 `base`（`SimplifyUI.Start` 内含 `Init()` / `OnShow()`；`SimplifyBootstrap.Start` 只调 `Launch()`）。启动命令按第 2 步映射表在 `Launch()` 中指定。
6. `[Child]` 四重载不要混用：`[Child]` 以自身 transform 为起点（组件须挂在 UI 根物体上）、`[Child("path")]` 走 `transform.Find(path)`、`[Child(true)]` 的 bool 是 `sameAsField`，按字段名（转小写、去前导下划线）递归找同名子物体、`[Child("path", true)]` 的 bool 是 `includeParent`（仅对数组/`List<>` 把路径节点自身并入集合）。两个 bool 语义不同；字段已有值时解析器跳过，完整规则见 `references/api.md` 第 9 节。

### 第 4 步：自检（不可跳过）

- [ ] 无 `Mediator` / `BindView` / `Mediators` 产物；视图逻辑全在 View / SimplifyUI，UI 继承 `SimplifyUI`、非 UI 才继承 `View`。
- [ ] View 切换为 `Show<T>()` + 当前 View `Hide()`，无切换/刷新信号，无 `disposeOnHide => false`。
- [ ] 每个 UI 有 prefab 并登记 `CustomPrefabCreator`，落地方式按默认约定 4 与第 3 步第 4 条；`{fileID: n}` 无悬空、父子双向一致，文本后端按工程实际选 TMP 或回退 uGUI；`[Child]` 重载与对象名匹配按第 3 步第 6 条。
- [ ] 启动命令是 Bootstrap 内 `private class StartupCommand`，按映射表在 `Launch()` 中指定；无独立 `XxxStartupCommand.cs`；覆写 `Start()` 保留 `base.Start()`。
- [ ] 绑定用便捷方法或等价 fluent 链，无中间变量分步赋值；UI 用到的信号已注册（`BindSignal<S>()` 或经 `BindCommand` 隐式注册）。
- [ ] `UISettings` 已 `BindValue(uiSettingsAsset)`，启动路径调用一次 `InitRoots(screen, overlay, popup)`（三参）。
- [ ] 普通 `View` / `Mediator` 无裸用 `[Child]` / `[BindEvent]` / `[BindMethod]` / `[MainThread]`；`[Inject]` 只标**属性**；静态“信号→方法”用 `[ListensTo(typeof(S))]`，运行期/条件订阅及 Command 内订阅用 `subscriptions.Listen(...)` / `subscriptions.Track(signal.AddOnce(...))`，不新增 `[Subscribe]` 特性。
- [ ] 异步 Command 成对 `Retain()` / `Release()`，覆写 `Restore()` 调 `base.Restore()`；跨 Bootstrap 只链根一处 `BindValue<I, V>(true)`。
- [ ] 运行 `python scripts/lint_mvcs.py <目录>`，ERROR 为 0；WARN 逐条人工确认。

### 第 5 步：交付说明

列出新增文件、绑定落在哪个 Bootstrap、prefab/场景由助手直接编辑到哪个 GameObject、UI prefab 保存位置与登记的 `CustomPrefabCreator`，以及手动验证路径。项目不跑自动化测试，验收由用户在 Unity 编辑器完成；不要声称已编译通过。

## 资源索引

- `references/api.md` — 现行 API 速查；`references/pitfalls.md` — 硬约束与反模式。
- `assets/templates/` — Bootstrap / Signal / Command / SimplifyUI / View 五个骨架。
- `references/prefab-yaml.md` + `scripts/prefab_yaml.py` — uGUI/TMP 组件 GUID、裸模板与 Prefab 生成库（fileID 分配、层级接线、悬空引用校验、后端自动探测）。
- `scripts/lint_mvcs.py` — 确定性静态自检：`python scripts/lint_mvcs.py <路径> [路径...]`。
