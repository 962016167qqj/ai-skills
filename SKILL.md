---
name: twincat-xae-automation
description: TwinCAT 3 WebVisu / TargetVisu 画面编辑、TcVIS 元素复制、TcGTLO 文字表、TcVMO 页面跳转与校验， 倍福自动编译验证、ADS 只读在线监控、PLC 变量采样记录。Read and modify Beckhoff TwinCAT 3 (XAE) projects directly. Parses .tsproj / .plcproj / .TcPOU / .TcDUT / .TcGVL to explain device trees, NC axes, tasks, PLC programs, function blocks and individual ladder rungs, and writes changes back safely (ST comments, ladder network titles, new POUs). Also attaches to a running TcXaeShell instance through the COM Automation Interface for tree inspection, in-memory POU/action text editing, and deterministic project open/close. Use when the user asks to understand, annotate, document, review or extend a TwinCAT / Beckhoff PLC project, or mentions TcXaeShell, TwinCAT Automation Interface, .sln / .tsproj / .plcproj / .TcPOU, ST or ladder code from Beckhoff, TwinCAT NC axes, or EtherCAT PDO mapping in a TwinCAT project.
agent_created: true
---

已采用 Git 的工程，读写前先按 [本地 Git 工作流](references/local-git.md) 核对目录、基点和现场改动，交付前完成差异审查和隔离验证。改完**直接本地提交本次指定文件**（中文写清用途、测试结果和未测项），不要让用户再提醒；只提交指定文件，不推送、不擅自合并 develop/main。

# TwinCAT 3 (XAE) 工程读写、自动编译与只读监控 V2.2

## 可视化画面

遇到画面、按钮、指示灯、数值输入、文字表或页面跳转，先读 references/visu/guide.md。命令以技能根目录为准。使用 scripts/tcvis_tool.py 的 list 和 validate 核实页面与基线。仅在有修改要求时对副本先 backup，再 add-text 或 clone-element。先核对模板、坐标、变量方向和按钮绑定。逐次验证 XML、文字表和元素变化，再按下方入口编译。不要丢弃用户编辑，不在线触发动作。画面工具仅改离线文件，ADS 保持只读。

## 新入口

先读同目录《使用说明.md》，命令均相对于本技能目录。当前只做用户要求的环节，不因编译而连接设备。
- 改当前打开的 POU/Action：优先用 COM 内存接口（挂运行中的 TcXaeShell → `LookupTreeItem` → 读写 `DeclarationText` / `ImplementationText` → 对目标文档 `doc.Save()`），不关工程；详见 `references/open-project-edit.md` 和三-B。直接改磁盘文件仍须先保存并关闭。
- 编译已保存的可信工程用 python -B scripts/tc_build.py "完整路径.sln"。先查构建事件、外部引用、平台和端口。独立 COM 实例只构建干净副本。只在退出码为 0 且本次 verified.json、BuildState=3、LastBuildInfo=0 和新产物都已核对时报告通过，提供日志和产物路径。不能只看命令行返回码。绝不激活配置或下载。
- 在线读数用 powershell.exe -NoProfile -File scripts/tc_watch.ps1 -Check 做离线自检。只有明确要求且已核实目标 AMS Net ID、PLC 端口和变量后才读，先一次，再按需有限轮次记录。说明读数时间与目标，不以旧截图或模拟数据充当实时值。只读，不写变量、不强制、不改路由或运行状态。自检不证明现场可达。
- 监控诊断先看源码里请求、许可、执行和反馈的实际变量，再选最少量标量做对照。不要靠触发设备动作来验证读数。

## 用途

直接读写 Beckhoff TwinCAT 3 工程，用来：摸清一个陌生工程的结构、给代码加中文注释、
给梯形图补网络标题、往工程里新增 POU、直接修改当前打开的 XAE 工程（不关工程），
以及在不打开界面的情况下核对改动是否安全。

核心认知：**TwinCAT 3 的 PLC 工程是纯文本 XML**，ST 源码就在 `<![CDATA[...]]>` 里。
源码分析可离线进行。独立编译和 ADS 只读监控见上方入口。

## 前置条件

- Windows，已安装 TwinCAT 3（XAE 或 TcXaeShell）
- Python 3 + `pywin32`（`pip install pywin32`）；仅做文件读写时不需要 pywin32
- 挂接现有工程时，XAE 必须先打开（独立编译可自动启动），且**与调用进程同一权限级别**（XAE 是管理员，调用方也要管理员）

## 工程读写通道

| 通道 | 能做什么 | 工具 |
|---|---|---|
| 文件层 | 读全部语义、改文本字段、新增对象 | 标准库 + 本 skill 脚本 |
| COM 接口 | 读项目树/目标 NetId、读写当前打开的 POU/Action 文本并保存、开/关工程 | pywin32 `GetObject` / `GetRunningObjectTable` |

COM 的 ProgID 是 `TcXaeShell.DTE.15.0`（VS 2017 内核）。老文档里的
`ITcSysManager.ProduceXml()` 调不通——实际接口是 `ITcSysManager15`，
`ProduceXml` 在树项上。详见 `references/pitfalls.md`。

## 工作流

### 一、先摸清环境

```bash
python scripts/tc_env.py            # 版本 / 运行实例 / 当前解决方案 / 目标 / 顶层树
python scripts/tc_env.py --no-com   # 只读注册表，不碰 COM
```

若 COM 被拦或权限对不上，跳过它，直接用文件层——明确标注仅做静态分析，不能据此确认构建或在线状态。

### 二、读懂工程（读操作，无风险）

```bash
python scripts/tc_dump_plc.py --proj-root "D:\proj\MyProject" --out "D:\dump"
```

产出：
- `<对象名>.txt`：每个 POU/DUT/GVL 的声明区、主实现、各 Action 的完整源码
- `_summary.txt`：对象清单（类型 / 声明行数 / ST 行数 / 梯形图网络数 / 动作名）
- `_lad_rungs.txt`：每个梯形图网络拆成 rung，列出元件类型与操作数

同时读 `.tsproj`（用 `tc_common.find_tsproj` + ElementTree）拿：
任务与周期、NC 轴清单、`<Io>` 是否为空、`Mappings` 里的变量链接。

**判断工程健康度的几个快捷信号**（实测很有效）：
- `<Io>` 无子项 → 一个现场总线设备都没配，下载跑不起来
- 梯形图 `BoxType` 里出现 POUs 清单中没有的 FB 名 → 缺库，编译必失败
- 声明了但全工程只有读、没有赋值的变量 → 流程会卡死在该判断上
- 梯形图里 `CASE` 分支只有注释没有代码 → 空壳步骤

### 三、直接改磁盘：先备份并关工程（文件层）

```bash
python scripts/tc_solution.py --status
python scripts/tc_solution.py --close     # Saved 为 False 时会拒绝执行
```

**直接改磁盘时顺序不能反**：XAE 把工程读进内存，先改文件会被它保存时覆盖。
如果目标 POU/动作已在 XAE 编辑器中打开，优先用下一节的 COM 内存接口，不关工程。

### 三-B、直接修改当前打开的 XAE 工程（COM 内存接口）

目标 POU 或 Action 已在 XAE 编辑器中打开时，可挂到运行中的 `TcXaeShell`，通过 `ITcSysManager` 的树项读写 `DeclarationText` / `ImplementationText`，再用 `d.Documents` 里对应文档的 `doc.Save()` 保存。XAE 不关，当前窗口直接更新，磁盘同步。

- 先核对 `Solution.FullName`；列出 `d.Documents` 中 `Saved=False` 的文档。目标文档有用户的未保存修改时，直接改内存文本可保留它们；不要 `Solution.Close(False)`，也不要 `SaveAll`。
- 先备份磁盘文件和内存 `DeclarationText` / `ImplementationText`。
- 树项示例：`s = d.Solution.Projects.Item(1).Object`；`p = s.LookupTreeItem('TIPC^<PLC>^<PLC Project>^POUs^<POU>')`；`a = s.LookupTreeItem(p.PathName + '^<Action>')`。
- 动作文档在 `d.Documents` 中的名字通常是 `<POU>.TcPOU;<POU>.<Action>`；POU 本身是 `<POU>.TcPOU`。先列出实际名称再匹配，不要猜。
- 设置文本后 `doc.Save()`，并重新比较内存文本与磁盘 XML 的 CDATA；`Solution.Saved` 可能因别的文件仍为 False，不要因此关/存整个工程。
- XAE 保存会刷新 `<LineId>` 元数据；随改动保留。改完仍按独立副本编译和本地 Git 提交。
- 目标文档没有打开、或 COM 不可用时，改回上面的文件层流程（保存 → 关闭 → 改文件 → 重开）。

完整脚本和实测注意事项见 [references/open-project-edit.md](references/open-project-edit.md)。

### 四、写入

给 ST 加注释（只插入 `//` 行，不改任何代码行）：

```bash
python scripts/tc_annotate_st.py --file "POUs\FB_X.TcPOU" --rules rules.json --dry-run
python scripts/tc_annotate_st.py --file "POUs\FB_X.TcPOU" --rules rules.json
```

规则文件格式见 `scripts/tc_annotate_st.py` 顶部注释。要点：用「锚点行」定位，
优先挑唯一且语义明确的整行（如 `error[1]:=enable_err;`），用 `contains` / `nth`
处理行尾带注释或重复出现的情况。脚本写盘前会**自动比对非注释代码行是否一字未变**，
不一致直接中止。

给梯形图补网络标题：

```bash
python scripts/tc_lad_titles.py --list "POUs\FB_X.TcPOU"
python scripts/tc_lad_titles.py --apply "POUs\FB_X.TcPOU" --titles titles.json --dry-run
```

`titles.json` 是 `{"5": "复位：...", "6": "..."}`，键为 rung 序号（从 1 起）。
写之前先用 `--list` 看清每个 rung 的元件和操作数，据此写标题——不要凭空猜。

新增 POU：

```bash
python scripts/tc_pou_add.py --plc-dir "D:\proj\MyPlc" --name FB_Xxx --src src.txt
```

源文件用 `<<<DECL>>>` / `<<<IMPL>>>` 分隔声明与实现。脚本会生成带新 GUID 的
`.TcPOU` 并注册进 `.plcproj`（不注册 XAE 里看不到）。

### 五、校验（文件层重开后校验；COM 内存接口直接校验）

```bash
python scripts/tc_solution.py --open "D:\proj\MyProject.sln"   # 仅文件层改动需要
python scripts/tc_verify.py --old "D:\backup" --new "D:\proj\MyPlc\POUs" --files FB_X.TcPOU
```

`tc_verify.py` 会比对：XML 可解析、梯形图结构指纹（`BoxType/Operand/Type/Id/SymbolComment`
完整序列）、各区块的非注释代码行、rung 数量。纯注释改动时这四项全过才算改干净；有意改逻辑时，逐条核对差异是否都是本次代码改动，再以独立副本编译结果为准。
COM 内存接口改完的工程保持打开，不需要重开；编译仍用 `tc_build.py` 在独立副本跑。

## 铁律

1. **只改文本，不动结构**。梯形图 NWL 是专有序列化格式，只能替换文本字段值，
   绝不增删元素、绝不整体重新序列化。
2. **绝不用 ElementTree 回写整个文件**。`ET.tostring` 会重排属性与命名空间，
   轻则文件全变、重则 XAE 打不开。一律用正则做字符串级定点替换。
3. **保留 BOM（`EF BB BF`）与 CRLF**，否则 XAE 可能重新格式化整个文件。
4. **`Solution.Saved == False` 时绝不关工程**，会丢用户的未保存改动；也不要 `SaveAll`。只保存目标文档时用 COM 内存接口的 `doc.Save()`。
5. **改前必备份**，改后必跑 `tc_verify.py`。
6. **看不见界面就不要假装看得见**。梯形图的图形布局、连线位置无法从文件推断；
   凡是需要「看起来对不对」的判断，交给用户确认。
7. **不要硬编码 `%I*` / `%Q*` 地址或总线从站编号**——这些属于用户的现场配置，
   写成参数或由外层映射决定。
8. **改当前打开的工程用 COM 内存接口；改磁盘文件先关工程，别混用。** 直接改磁盘文件 XAE 不感知，保存时会覆盖；COM 改内存并 `doc.Save()` 才保留打开状态。
9. **改完直接本地提交**：按 `references/local-git.md` 只 `git add --` 本次文件，中文写清用途、测试结果和未测项；无关的未提交/未跟踪文件不要带入；不推送、不擅自合并 develop/main，不等用户提醒。

## 参考

- `references/twincat-file-formats.md`：各文件/元素的结构、NWL 序列化键表、
  两种 `Comment` 的区分方法、tsproj 关键路径
- `references/open-project-edit.md`：COM 内存接口改当前打开的 XAE 工程（读写 DeclarationText/ImplementationText + doc.Save，不关工程）
- `references/pitfalls.md`：PowerShell 为何走不通、pywin32 挂接细节、
  ITcSysManager15 接口坑、沙箱拦截、正则回溯陷阱
