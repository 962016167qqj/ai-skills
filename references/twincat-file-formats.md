# TwinCAT 3 工程文件格式速查

TwinCAT 3（XAE）的工程**全部是 UTF-8 带 BOM 的 XML 文本**，PLC 源码不是二进制。
改写时务必：保留 BOM（`EF BB BF`）、保留 CRLF 行尾。

## 文件职责

| 文件 | 内容 |
|---|---|
| `<Project>.sln` | 解决方案，XAE 打开的入口 |
| `<Project>.tsproj` | TwinCAT 系统配置：任务、NC 轴、I/O 设备树、变量映射 |
| `<PlcName>.plcproj` | PLC 工程清单，决定 XAE 显示哪些对象 |
| `*.TcPOU` | 一个 POU（PROGRAM / FUNCTION_BLOCK / FUNCTION） |
| `*.TcDUT` | 一个数据类型（STRUCT / ENUM） |
| `*.TcGVL` | 一个全局变量表 |
| `*.TcTTO` | 一个任务配置 |
| `*.TcVIS` / `*.TcVMO` / `*.TcGTLO` | 可视化 / 视图管理器 / 全局文本表 |

## TcPOU 结构

```xml
<TcPlcObject Version="1.1.0.1" ProductVersion="3.1.4024.14">
  <POU Name="FB_Xxx" Id="{guid}" SpecialFunc="None">
    <Declaration><![CDATA[FUNCTION_BLOCK FB_Xxx
VAR_INPUT
    ...
END_VAR]]></Declaration>
    <Implementation>
      <ST><![CDATA[... ST 源码 ...]]></ST>          <!-- ST 实现的 POU 走这里 -->
      <NWL><XmlArchive>...</XmlArchive></NWL>      <!-- 梯形图实现的 POU 走这里 -->
    </Implementation>
    <Action Name="ACT_Xxx" Id="{guid}">
      <Implementation><ST><![CDATA[...]]></ST></Implementation>
    </Action>
  </POU>
</TcPlcObject>
```

要点：
- **ST 源码是 CDATA 里的纯文本**，可以直接按文本行操作。
- 根元素是 `TcPlcObject`，`Declaration` / `ST` 在**深层**，不能只在根下 `find`。
- `Declaration` 里第一个 `VAR` 组以上是 `FUNCTION_BLOCK xxx` 头；注释可以写在声明区任意位置（`//` 或 `(* *)`）。
- 一个 POU 可以同时有主实现和多个 `Action`；`Action` 之间互不影响。
- 梯形图的 `NWL` 是**专有序列化格式**，改动风险高，只能改文本字段，不要动结构。

## DUT / GVL

**根元素标签必须是 `DUT` / `GVL`**（写成 `DataType` / `GlobalVars` 会导致 XAE 打不开该对象，树里能看到但双击报错）。

```xml
<TcPlcObject ...>
  <DUT Name="DUT_X" Id="{guid}">
    <Declaration><![CDATA[TYPE DUT_X : STRUCT ... END_STRUCT END_TYPE]]></Declaration>
  </DUT>
</TcPlcObject>
```

```xml
<TcPlcObject ...>
  <GVL Name="GVL_X" Id="{guid}">
    <Declaration><![CDATA[VAR_GLOBAL ... END_VAR]]></Declaration>
  </GVL>
</TcPlcObject>
```

三种对象的根标签对照（已对照真实文件核实）：

| 扩展名 | 根元素 |
|---|---|
| `.TcPOU` | `<POU>` |
| `.TcDUT` | `<DUT>` |
| `.TcGVL` | `<GVL>` |

## plcproj 注册

XAE 只显示在 `<ItemGroup>` 里注册过的对象：

```xml
<Compile Include="POUs\FB_Xxx.TcPOU">
  <SubType>Code</SubType>
</Compile>
```

新增对象 = 写文件 + 在这一组里加一条。清单按名字排序，插入时找第一个比它大的条目插在前面即可。

## 梯形图 NWL 的序列化（关键）

`<NWL><XmlArchive><Data><o ...>` 下面是一长串**平铺的 `<v>` 元素**，靠顺序和嵌套隐式表达结构。
几个有用的键：

| 键 | 含义 |
|---|---|
| `NetworkListComment` | 整页注释（每个 NWL 一个） |
| `Comment` + 紧跟 `Title` | **这段 rung 的标题**（XAE 里显示在 rung 正上方）← 唯一稳定可视的注释位 |
| `Comment` + 紧跟 `SymbolComment` | **元件级注释**（框自己的注释）← 字段存在，部分版本不渲染 |
| `BoxType` | 元件类型：`AND` / `OR` / `TON` / `CTU` / `MOVE` / `MC_*` / `FB_*` |
| `Operand` | 操作数名（变量名、实例名、常量） |
| `Type` | 数据类型或 FB 类型 |
| `Id` | 元件编号（`1234L` 形式） |
| `OutCommented` | 该网络是否被注释掉 |

**分辨两种 Comment 的办法**：看后面紧跟的是 `Title` 还是 `SymbolComment`。这一点搞错会把注释写到随机元件上。

元件本身的实例名/类型不放在具名键里，而是夹在 `<o n="Instance" t="Operand">` 包装内的无名 `<v>` 中；用正则跨元素匹配时要允许中间的 `<o>` 标签存在：

```
<v n="Operand">"MC_Reset_0"</v>[\s\S]{0,600}?<v n="Comment">([^<]*)</v>
```

**没有「注释元件」这种东西**：统计过整台设备的 `BoxType`，只有逻辑/功能块/定时器，没有文本或注释框。所以梯形图最多只能到「网络标题」这一级。

## tsproj 里值得看的地方

| 路径 | 内容 |
|---|---|
| `Project/System/Tasks/Task` | 任务名、`Priority`、`CycleTime`（单位 100ns） |
| `Project/Motion/NC/Axis` | 每个 NC 轴：`Name`、`AxisType`、`Encoder`/`Drive`/`Controller` 参数 |
| `Project/Plc` | PLC 实例 |
| `Project/Io` | EtherCAT 等现场总线设备树；**为空表示一个 I/O 都没配** |
| `Mappings/OwnerA/OwnerB/Link` | 变量链接，`VarA` ↔ `VarB` |
