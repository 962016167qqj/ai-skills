# TcVIS 画面踩坑对照表（实战记录）

> 来源：2026-12-25/26 在 `卷扬程序简化_20261224_1704/修改后/RebarMesh/RebarMeshPLC` 上新建卷扬回零定位画面、改文字/指示灯/按钮/跳转的实战。

## 22 条对照表

| # | 类别 | 踩的坑 | 现象 / 报错 | 正确做法 / 避坑 |
|---|---|---|---|---|
| 1 | 文字 | 只在元素里写文字，没进文字表 | 画面全白，标签不显示 | 元素只存编号 `823443203L`，文字必须同时写进 `GlobalTextList.TcGTLO`（`TextID` + `TextDefault`） |
| 2 | 文字 | 文字编号写成纯数字 `500` | 点元素报 `MouseDown InvalidCastException: Int32→String` | 编号必须是带引号字符串 `"1100"` |
| 3 | 文字 | 新编号随手取 500~548，跟老表 503/527 撞车 | 显示成别的文字，主画面也受影响 | 先查表里已用 ID，另起空段（这次用 1100~1150），逐条核对 |
| 4 | 文字 | 只改元素的显示格式，没改文字表 | 改了 `%s` 还是按旧格式显示 | 元素 `390574330L` 和文字表 `TextDefault` 两处同时改 |
| 5 | 文字 | BOOL 用了 `%i` | 状态显示 0/1，不直观 | BOOL 用 `%s`；INT/UINT 用 `%i`；LREAL 用 `%.3f` / `%.2f` |
| 6 | 结构 | 自己拼元素 XML | 样式怪、属性缺失 | 从主画面**同类型现有元素整块复制**，只改值 |
| 7 | 结构 | 成员类型跟模板不一致（数字 vs 字符串） | 属性面板/反序列化报错 | 逐成员对比模板的“引号字符串 / 数字 / 布尔 / list”类型 |
| 8 | GUID | 把主画面的 `GeneratedLMMDescriptions` 整块复制 | `Unknown type: 'Visualization__inp__vis'`、`GETELEMENTIDARRAY` 方法缺失 | 里面 61 个生成 GUID 必须全换新；更稳的做法是让 XAE 自己新建画面再搬元素 |
| 9 | GUID | 元素 GUID、`GenElemInst_N`、`VisualElementId` 重号 | 选择异常、编译问题 | 每个元素唯一；`VisualElementOwningObjectGuid` 必须等于所属画面 Visu 的 Id |
| 10 | 注册 | 新 `.TcVIS` 没登记 | XAE 看不到、不参与编译 | 在 `RebarMeshPLC.plcproj` 加 `<Compile Include="VISUs\Xxx.TcVIS">` 三段 |
| 11 | 样式 | 颜色名用了样式里不存在的 `Silver` | 18 条警告：项目 `<Silver>` 不能通过当前激活的可视化类型定义 | 只用现有名：`Green`/`Red`/`Yellow`/`Gray`/`White` 等；颜色值是带符号整数 |
| 12 | 样式 | 自己琢磨圆形/灯的元素类型 | 字段不懂、容易缺成员 | 照主画面现成的矩形灯：`1999528970L` 绑状态变量，灰=灭、绿/红/黄=亮 |
| 13 | 交互 | 按钮只填了 `ConfiguredComplexInputs` 里的变量 | 点了没反应 | 两处都填：`1186196937L` + 旧成员 `1647042231L`；签名用 `Visu_TapInput`/`Visu_ToggleInput` |
| 14 | 交互 | `TapInput` 按钮按下瞬间切页 | 变量卡在 TRUE，之后不好触发 | 切页后 PLC 里把该标志清零（`visu_goto_*` 就是这么做的） |
| 15 | 交互 | 跳转忘了开 “Use CurrentVisu variable” | `VisuElems.CurrentVisu` 写入不生效 | VMO 里 `CurrentVisuGlobal=true`，页面名与 `.TcVIS` 的 Name 完全一致 |
| 16 | 布局 | 移元素只改 x/y/w/h | 点击热区、显示位置错位 | 中心坐标 `550940142L`/`1473355128L` 要一起改；加行时把下方元素整体下移 |
| 17 | 缓存 | 已打开文件又改磁盘 | 旧内容覆盖新文件 | 保留现场编辑，单独用副本 |
| 18 | 操作 | 错误列表残留历史异常 | 修好了还一直报，白追好几轮 | 每次验收前清空错误列表或重开解决方案，看是否**新增**报错 |
| 19 | 工具 | Git Bash heredoc 把 Python 的 `\t` 吞成 `/t` | DUT 字段被写成 `/tHomeFreq`，文件坏 | 脚本里用 `chr(9)`、`chr(13)+chr(10)`，别写反斜杠转义 |
| 20 | 工具 | 切片插入时把 `</l>` 复制多一行 | `mismatched tag` XML 解析失败 | 每次写前备份；写后 `ET.parse` + 核对元素数量 |
| 21 | 结构体 | DUT 变化 | 显示变量可能不匹配 | 核对类型、引用与离线编译结果，不操作现场 |
| 22 | 验收 | 编译 `0 errors` 就以为搞定 | 警告从 3 条变 21 条都没发现 | 与本工程原警告逐条比较；再看画面文字/灯、离线模拟确认不新增报错 |

## 四条铁律

1. **改前备份、改后校验**：备份 → 改 → `ET.parse` + 元素数 → 重载 → 编译（看错误数和警告数）→ 画面实看。
2. **元素整块复制，不手写**：类型、样式、对齐全靠模板带过来，只改业务值。
3. **文字进表、编号另起**：任何新文字都写进 `GlobalTextList`，用没人用过的新号段。
4. **XAE 的旧内存最坑**：磁盘改了不算数，必须关文档/重开，错误列表也要清干净再判断。

## 验收清单

- [ ] 备份了要改的文件（`backup/*.bak_日期`）
- [ ] `ET.parse` 通过，元素数量对，BOM/CRLF 保留
- [ ] 新文字编号不在已有 ID 里，且 `TextDefault` 与元素显示格式一致
- [ ] 新元素 `VisualElementIdentification` / `Identifier` / `Id` 唯一，`OwningObjectGuid` 正确
- [ ] 没复制 `GeneratedLMMDescriptions`（或 GUID 全部换新）
- [ ] 新 `.TcVIS` 已注册进 `.plcproj`
- [ ] 新实例读取独立副本，不覆盖用户编辑
- [ ] Rebuild：`0 errors`，警告数回到基线（3 条）
- [ ] 打开画面文字/指示灯显示正常，离线模拟错误列表不新增
- [ ] 改过 `DUT` 结构体 → 用 Activate Configuration，确认现场允许复位从站
