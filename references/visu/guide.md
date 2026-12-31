以下 <skill> 和 scripts/ 均指 twincat-xae-automation 根目录。指定位置时 --x --y --w --h 四项要一起给。

# TwinCAT 3 TcVIS 可视化画面编辑

## 适用场景

- 给 TwinCAT 3 PLC 工程（WebVisu / TargetVisu）加页面、加/改元素（按钮、数值输入框、显示框、指示灯、文字）。
- 把 BOOL 状态改成指示灯、把文本显示改成数值/格式。
- 做页面跳转（首页 ↔ 第二页）。
- 排查画面问题：整屏白框、点元素报 `Exception during MouseDown: InvalidCastException Int32→String`、`Unknown type: 'Visualization__inp__vis'`、`There is no implementation for method 'GETELEMENTIDARRAY'`、颜色警告等。

画面文件是纯 XML（`.TcVIS`），文字在 `GlobalTextList.TcGTLO`，可在 XAE 外改，但必须守下面的规则，否则编译器/编辑器会报一堆看似莫名其妙的错。

## 核心原则（先记这五条）

1. **先备份、后校验**：动手前备份；每次写完用 `tcvis_tool.py validate` + XML 解析检查。
2. **元素整块复制，不手写**：从同工程已有画面里同类型元素复制，只改值和坐标。
3. **文字进表、编号另起**：元素的 `823443203L` 只是文字编号（必须是带引号字符串），文字/显示格式必须同时写进 `GlobalTextList.TcGTLO` 的 `TextID` + `TextDefault`；新编号避开已有（用 `tcvis_tool.py add-text` 自动分配）。
4. **GUID 全换、不能整块抄生成块**：新画面不要原样复制主画面的 `GeneratedLMMDescriptions`（里面 61 个生成 GUID 与主画面撞车会编译报错）；最好让 XAE 自己新建画面（Add → Visualization）再往里搬元素，或把生成块里所有 GUID 换新。
5. **保护未保存编辑**：只在独立副本改画面。不得丢弃用户未保存内容或用旧内存覆盖磁盘。

## 工作流

### 1. 备份与摸底

```bash
python <skill>/scripts/tcvis_tool.py backup --plc-dir "<RebarMeshPLC 目录>" --tag 20261226
python <skill>/scripts/tcvis_tool.py list --file "<PLC目录>\VISUs\HoistPos.TcVIS"
python <skill>/scripts/tcvis_tool.py validate --plc-dir "<PLC目录>"
```

`list` 输出每个元素的下标、类型、位置、文字、变量、TextId，用来选模板（例如 `VisuFbElemSimple` 显示框、`VisuFbElemButton` 按钮、主画面带状态变量的矩形灯）。

### 2. 选改法

- **新建页面**：优先在 XAE 里 Add → Visualization 生成（得到正确的 Visu Id 与生成数据），再只把元素块搬进去；不要复制另一页的 `GeneratedLMMDescriptions`。
- **已有页面加元素**：用 `clone-element` 从模板画面复制指定元素，自动分配新 GUID / GenElemInst / VisualElementId、写坐标与中心点，并可选分配新文字。
- **只改显示/文字/变量**：直接改对应成员值（成员 ID 见 `tcvis-xml-reference.md`），改完同步文字表。

### 3. 文字与显示格式

- 显示文字/格式由文字表决定：元素 `390574330L` 与 `GlobalTextList` 里对应 `TextDefault` 必须一致。
- 类型约定：BOOL 用 `%s`（在线显示 TRUE/FALSE），INT/UINT 用 `%i`，LREAL 用 `%.3f` / `%.2f`；可输入数值框用 `%s` + `UseTextOutputVariable=true`。
- 新文字用脚本分配编号（自动取未用号段并校验不冲突）：

```bash
python <skill>/scripts/tcvis_tool.py add-text --plc-dir "<PLC目录>" --text "回零频率(Hz)"
```

### 4. 常见控件做法

- **按钮**：复制已有 `VisuFbElemButton`；两处变量都要改成同一变量：`ConfiguredComplexInputs` 里的 `1186196937L` 和 `VisualElemMemberList` 的 `1647042231L`，签名 `Visu_TapInput`（点住为 TRUE）或 `Visu_ToggleInput`。
- **指示灯（BOOL）**：用主画面现有的矩形模式（`VisuFbElemSimple` + `1999528970L` 绑状态变量），普通填充=灰（灭），报警填充/边框=亮灯色；颜色只能用当前样式存在的名字：`Green`/`Red`/`Yellow`/`Gray`/`White`/`Blue`，颜色值为有符号 Int32（绿 `-16711936`、红 `-65536`、黄 `-256`、Gray `-8355712`）。
- **数值输入框**：`VisuFbElemSimple` 显示变量 `2477733581L` + `%s` + `InputActions` 的 `OnMouseClick`（默认模板即可）。
- **页面跳转**：在 `GVL_system` 加 BOOL（如 `visu_goto_hoist` / `visu_goto_main`），按钮 Tap 绑该变量，PLC 中 `IF 变量 THEN 变量:=FALSE; VisuElems.CurrentVisu := '目标画面名'; END_IF`；同时把 `Visualization Manager.TcVMO` 的 `CurrentVisuGlobal` 改为 `true`（Use CurrentVisu variable），画面名与 `.TcVIS` 的 `Name` 完全一致。
- **动态参数**：回零频率/减速距离等放 `DUT_Inverter` 里带初值，画面输入框直接绑 `GVL_AXIS.inverter.xxx`。

### 5. 校验

```bash
python <skill>/scripts/tcvis_tool.py validate --plc-dir "<PLC目录>"
```

检查：XML 是否可解析、BOM/CRLF、TextId 是否带引号且在文字表中且格式一致、元素唯一标识是否重号、各画面 `GeneratedLMMDescriptions` 之间 GUID 是否撞车、新 `.TcVIS` 是否注册进 `.plcproj`。

### 6. 离线验证

先比对改前、改后 validate 的错误、警告及元素数，未发现画面不能当作通过。核对文字表、变量和页面注册。用技能根目录 scripts/tc_build.py 在干净副本验证编译。画面静态校验、编译和实际显示是三种不同结果，不混报。仅离线预览，不操作在线按钮、不激活、不下载。详见 xae-reload-and-build.md。

## 症状速查

| 症状 / 报错 | 原因 | 处理 |
|---|---|---|
| 画面全白 / 文字不显示 | 文字编号在 `GlobalTextList` 无对应行 | 补 `TextID`+`TextDefault`；用 `validate` 核对 |
| 点元素报 `MouseDown InvalidCastException Int32→String` | 元素 `823443203L` 写成纯数字 | 改成带引号字符串 `"1100"` |
| 元素显示成别的文字/主画面也被改 | 新 TextId 与已有冲突（如 503/527） | 换未用号段，改文字表与元素两处 |
| `Unknown type: 'Visualization__inp__vis'` / `GETELEMENTIDARRAY` 缺失 | 复制了别页的 `GeneratedLMMDescriptions` 导致 GUID 撞车 | 生成块 GUID 全换新，或让 XAE 新建页面再搬元素 |
| 颜色警告：`项目 <Silver> 不能通过当前激活的可视化类型进行定义` | 颜色 `CanonicalName` 不是样式里的名字 | 只用 `Green/Red/Yellow/Gray/White/Blue` |
| 改了文件不生效 / 被改回旧版 | XAE 内存里是旧文档，保存覆盖了磁盘 | 另外打开独立副本，先保留原窗口的修改 |
| 编译 0 错误但界面还报旧异常 | 错误列表残留历史异常 | 核对本次副本编译记录和离线预览 |
| 按钮点了没反应 | 只填了 `1186196937L`，没填 `1647042231L` | 两处都填同变量；或签名不对 |
| 跳转不生效 | 没开 Use CurrentVisu variable 或页面名不一致 | VMO `CurrentVisuGlobal=true`；核对画面 `Name` |

## 禁止事项

- 不顺着手写元素 XML（字段默认值可能与编辑器不同）——先复制模板。
- 不在 XAE 打开且未重载时反复编译判断。
- 不覆盖已有文字 ID；不把元素数字编号写成数字类型。
- 不把 `Silver` 等不存在的样式名写进颜色。
- 不用 `git bash heredoc` 写含 `\t` 的 Python（会变成 `/t`，用 `chr(9)`；用脚本工具最稳）。
- 不把定位/跳转逻辑改完不验证就下载。

## 参考与资源

- `pitfalls.md`：22 条踩坑对照表 + 四条铁律 + 验收清单（来自原画面工具记录）。
- `tcvis-xml-reference.md`：元素成员 ID 对照、文字表格式、颜色、按钮输入配置、GUID/生成块结构、VMO 与 plcproj 注册。
- `xae-reload-and-build.md`：副本编译与验证。
- `scripts/tcvis_tool.py`：`backup` / `list` / `validate` / `add-text` / `clone-element`，全部带中文注释、保留 UTF-8 BOM 与 CRLF。