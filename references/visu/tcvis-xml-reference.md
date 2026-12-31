# TcVIS XML 参考（成员 ID / 结构 / 颜色 / 注册）

> 适用于 TwinCAT 3.1.4024.x（XAE 4024.16）生成的 PLC 可视化 `.TcVIS`、`GlobalTextList.TcGTLO`、`Visualization Manager.TcVMO`。
> 所有文件：UTF-8 **带 BOM**，换行 **CRLF**；ST/CDATA 与 XML 标签之间别混用换行风格。

## 1. 文件骨架

```
<TcPlcObject Version="1.1.0.1" ProductVersion="3.1.4024.16">
  <Visu Name="HoistPos" Id="{画面GUID}">
    <XmlArchive>
      <Data>
        <o xml:space="preserve" t="VisualObject">
          <v n="UniqueIdGenerator">"300"</v>
          <o n="VisualElemList" t="VisualElemList">
            <l n="VisualElementList" t="VisualElemCollection" cet="GenericVisualElem">
              <o> ... 一个元素 ... </o>
            </l>
          </o>
          <v n="BackgroundBitmapId">""</v>
          <v n="BackgroundColor">16777215</v>
          ...
          <o n="GeneratedLMMDescriptions" t="GeneratedLanguageModelEntriesData"> ... </o>
          <v n="LastUsedIdForIdentifier">300</v>
          ...
          <o n="VisuSizeManager" ...>...</o>
        </o>
      </Data>
      <TypeList> ... 类型 GUID 表 ... </TypeList>
    </XmlArchive>
  </Visu>
</TcPlcObject>
```

## 2. 元素块结构

每个元素 `<o>` 内含：
1. `<a n="ConfiguredComplexInputs" et="ComplexInput" />` 或 `<a n="ConfiguredComplexInputs" cet="ComplexInput"><o>...</o></a>`（输入配置：Tap/Toggle/输入框）
2. `<o n="VisualElemMemberList">` → `<l n="VisualElemMemberList" cet="VisualElemMemberCollection"><o><v n="Id">...L</v><v n="Value">...</v></o>...</l>`（所有属性成员）
3. `<v n="VisualElementName">"Rectangle"</v>`
4. `<v n="VisualElementTypeName">"VisuFbElemSimple"</v>`（或 `VisuFbLabel` / `VisuFbElemButton` / `VisuFbElemSlider` / `VisuFbElemGroup`）
5. `<v n="VisualElementIdentifier">"GenElemInst_NNN"</v>`
6. `<d n="VisualElementInputActions" t="Hashtable" />`（新模型下多为空，输入动作在 ConfiguredComplexInputs 里）
7. `<v n="VisualElementIdentification">{新GUID}</v>`（每元素唯一）
8. `<v n="VisualElementOwningObjectGuid">{所属画面 Visu GUID}</v>`（必须等于 `<Visu Id>`）
9. `<v n="VisualElementId">编号</v>`（画面内唯一，通常奇数递增）
10. `<l n="UserManagementAccessRights" t="ArrayList" />`

成员值的写法约定（对比模板确认！）：
- 字符串：`<v n="Value">"文本"</v>`（带双引号，XML 转义用 `&quot;`/`&lt;`）
- 数字：`<v n="Value">123</v>` / `"0U"` / `"4278190080U"`（`U`无符号，`L`长整）
- 带类型的数字：`<v n="Value" t="Int16">12</v>`
- 布尔：`<v n="Value">true</v>`
- 颜色/字体等复杂值：`<l n="Value" t="ArrayList" cet="NamedStyleColor"><o>...</o></l>`

## 3. 常用成员 ID 对照

| 成员 ID | 含义 | 值示例 / 说明 |
|---|---|---|
| `823443203L` | **TextId（文字编号）** | 必须是带引号的字符串如 `"1100"`，对应 `GlobalTextList` 的 `TextID`；纯数字会报 `get_TextId()` Int32→String |
| `390574330L` | 文字 / 显示格式 | `"回零频率(Hz)"` 或格式 `"%s"` `"%i"` `"%.3f"` `"%.2f"`；必须与文字表的 `TextDefault` 一致 |
| `2477733581L` | 显示/输入变量 | `"GVL_AXIS.Axis[4].Position"`（VisuFbElemSimple、输入框、数值显示） |
| `1999528970L` | **状态变量（颜色切换/LED）** | `"GVL_AXIS.inverter.Busy"`：FALSE 用普通填充/边框，TRUE 用报警填充/边框 |
| `1186196937L` | 输入配置变量（ConfiguredComplexInputs 内） | `"GVL_AXIS.Axis[4].Home"`（Tap/Toggle 输入） |
| `1647042231L` | 旧版 toggle/tap 变量（按钮也要填） | 同上变量名（与 1186196937L 成对出现） |
| `1649127785L` | X 坐标 | `"30"`（左上角像素） |
| `357335551L` | Y 坐标 | `"434"` |
| `2422045748L` | 宽 W | `"115"` |
| `2134141914L` | 高 H | `"36"` |
| `550940142L` | 中心 X | `x + w/2`，移动元素必须同步改 |
| `1473355128L` | 中心 Y | `y + h/2`，移动元素必须同步改 |
| `2812299069L` | 普通填充色 | NamedStyleColor 列表，如 `Color -8355712 / CanonicalName "Gray"` |
| `494569607L` | 边框色（普通） | `-16777216` `BasicElement-Frame-Color` |
| `493260384L` | 报警填充色（状态变量 TRUE 时） | 如 `-16711936` `"Green"` |
| `135947015L` | 报警边框色 | 如 `-16711936` `"Green"` |
| `564465120L` | 形状 | `"VISU_ST_RECTANGLE"` |
| `4253639993L` | 字号 | `<v n="Value" t="Int16">12</v>` |
| `571893170L` | 工具提示 | `""` |
| `1603690730L` | 字体名 | `"Arial"` |
| `2340015797L`/`2565699834L` | 水平/垂直对齐 | `"HCENTER"`/`"VCENTER"` 或 `"LEFT"` |
| `3729828405L` | 字体样式列表 | NamedStyleFont（含 `FontName/FontSize/CanonicalName`） |
| `1651471674L` | 按钮标志 | `true`（示例按钮带） |

## 4. 颜色（有符号 Int32）

| 名称（CanonicalName） | Color 值 | 说明 |
|---|---|---|
| `Green` | `-16711936` | 亮绿灯 |
| `Red` | `-65536` | 红灯 |
| `Yellow` | `-256` | 黄灯 |
| `Gray` | `-8355712` | 灰（灭灯底色） |
| `White` | `-1` | 白 |
| `Blue` | `-16776961` | 蓝 |

⚠️ 只用激活样式里存在的名字；`Silver` 会告警 18 条且可能显示错误。颜色字段结构：
```
<l n="Value" t="ArrayList" cet="NamedStyleColor">
  <o><v n="Color">-8355712</v><v n="CanonicalName">"Gray"</v></o>
</l>
```

## 5. 按钮输入配置（Tap / Toggle）

```xml
<a n="ConfiguredComplexInputs" cet="ComplexInput">
  <o>
    <n n="DescriptionTree" />
    <o n="VisualElemMemberList" t="VisualElemMemberList">
      <l n="VisualElemMemberList" t="VisualElemMemberCollection" cet="VisualElemMember">
        <o>
          <v n="Id">1186196937L</v>
          <v n="Value">"GVL_system.visu_goto_hoist"</v>
        </o>
      </l>
    </o>
    <v n="SignatureName">"Visu_TapInput"</v>
    <v n="Name">"Tap"</v>
    <v n="Description">"Configure the tapping of a Boolean variable"</v>
  </o>
</a>
```
同时 `VisualElemMemberList` 里要有 `<v n="Id">1647042231L</v><v n="Value">"同一变量"</v>`。
Toggle：`SignatureName="Visu_ToggleInput"`，`Name="Toggle"`，`Description="Configure the toggling of a Boolean variable"`。

## 6. 指示灯（推荐抄主画面矩形灯）

- 类型 `VisuFbElemSimple`，`VisualElementIsRectangle=true`，`564465120L="VISU_ST_RECTANGLE"`。
- 普通填充 `2812299069L` = Gray `-8355712`；报警填充 `493260384L` + 报警边框 `135947015L` = 亮灯色。
- `1999528970L` = 状态变量；`390574330L=""`，`823443203L` 指向文字表一条 `TextDefault=""` 的空文本行（如 `"1151"`）。
- 尺寸建议 24×24 放在原来数值框所在单元格中心，避免压住标签。

## 7. 数值输入框

`VisuFbElemSimple` + `2477733581L` 绑变量 + `390574330L="%s"` + `VisualElementInputActions` 的 `OnMouseClick`（`InputBoxVariable=""`, `InputType="Default"`, `UseTextOutputVariable=true`, `TextOutputVariableInitialized=true`）。直接复制现成输入框模板改变量、坐标、TextId 即可。

## 8. GlobalTextList.TcGTLO

```xml
<TcPlcObject ...><GlobalTextList Name="GlobalTextList" Id="{...}">
 <XmlArchive><Data><o xml:space="preserve" t="GlobalTextListObject">
   <l n="TextList" t="ArrayList" cet="TextListRow">
     <o>
       <v n="TextID">"1100"</v>
       <v n="TextDefault">"4#卷扬Z 回零与定位"</v>
       <l n="LanguageTexts" t="ArrayList" />
     </o>
     ...
   </l>
   <l n="Languages" t="ArrayList" />
   ...
```
- `TextID` 是带引号字符串；`TextDefault` 就是显示文字或格式串（如 `"%s"`、`"%i"`、`"%.3f"`）。
- 新增文字：取当前最大数字 ID 之后（避开已有），写 `TextID` + `TextDefault` + 空 `LanguageTexts`。
- 元素 `823443203L` 引用的每个 ID 都必须在表里存在；元素 `390574330L` 与该行 `TextDefault` 必须一致（否则改了格式不生效）。

## 9. GeneratedLMMDescriptions（生成数据，最大的坑）

- 块内有三大生成 FB 描述（`GeneratedVisuFbDescription`、`VisuRegDesc`、`InputsPou` 的 `FbGuid`、`FbMethods` 方法 GUID）以及 `GeneratedGlobalVisuVarsGuid`、`GeneratedGlobalTheVisuVarlistGuid`、`GeneratedGlobalVisuConstants`、`VisuRegisterGvl`、`DialogDut` 等 GUID。
- **新建第二个画面不能原样复制另一页的整块**：所有 GUID（带大括号与裸 32 位 GUID 方法 ID，约 61 个）都必须换新；`GeneratedVisuFbDescription/FbGuid` 保持等于本画面 `<Visu Id>`。
- 复制后 GUID 撞车会导致：
  - `Visualization.TcVIS : error: Unknown type: 'Visualization__inp__vis'`
  - `There is no implementation for method 'GETELEMENTIDARRAY' defined in interface 'IVISUALISATION'`
- 最稳做法：在 XAE 里新建 Visualization（生成正确的 Visu Id 与生成数据），再只把 `VisualElementList` 里的元素块搬过去；或把生成块删成 `<n n="GeneratedLMMDescriptions" />` 让 XAE 重建（注意：单纯置空曾经仍报 GETELEMENTIDARRAY，建议整套 GUID 换新或 XAE 新建）。

## 10. 画面注册与全局设置

**plcproj**（RebarMeshPLC.plcproj）：
```xml
<Compile Include="VISUs\HoistPos.TcVIS">
  <SubType>Code</SubType>
  <DependentUpon>Visualization Manager.TcVMO</DependentUpon>
</Compile>
```

**Visualization Manager.TcVMO**：
- `StartVisu33` / `StartVisu` = 启动页名（如 `"Visualization"`）。
- `CurrentVisuGlobal`：`true` = 勾选 “Use CurrentVisu variable”，PLC 里写 `VisuElems.CurrentVisu` 才生效。

## 11. 页面跳转（PLC 变量法）

1. 在 GVL（如 `GVL_system.TcGVL`，`{attribute 'qualified_only'}`）加两个 BOOL：`visu_goto_hoist`、`visu_goto_main`。
2. 两端各放一个 `Visu_TapInput` 按钮绑对应变量。
3. PLC 主程序：
```st
IF GVL_system.visu_goto_hoist THEN
    GVL_system.visu_goto_hoist := FALSE;
    VisuElems.CurrentVisu := 'HoistPos';
END_IF
IF GVL_system.visu_goto_main THEN
    GVL_system.visu_goto_main := FALSE;
    VisuElems.CurrentVisu := 'Visualization';
END_IF
```
4. 画面 `Name` 与字符串必须一字不差（大小写敏感）；按钮按下切页后 PLC 要复位标志（TapInput 在旧页面收不到松开事件会卡 TRUE）。

## 12. 动态画面需要的数据（供参考）

- 参数尽量放 DUT 带初值（如 `DUT_Inverter` 里 `HomeFreq:LREAL:=5.0; DecelArea:LREAL:=50.0;`），画面输入框绑 `GVL_AXIS.inverter.HomeFreq/DecelArea`。
- 状态灯绑 BOOL：`GVL_AXIS.Axis[4].Homing/Homed/AbsDone/moveabs_local/Stop/Ready`、`GVL_AXIS.inverter.SW_PL/SW_NL/Busy`。
- 数值显示：`GVL_AXIS.Axis[4].ActPos/ActVel/Position/Velocity`、`GVL_AXIS.inverter.controlWord/velocity/actVelocity`。
