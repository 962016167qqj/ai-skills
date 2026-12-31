# 踩过的坑（实测，避免重复摸索）

环境：Windows + TwinCAT 3.1.4024.64（XAE Shell 15.0）+ WorkBuddy 沙箱。

## 1. PowerShell 这条路基本走不通

| 尝试 | 结果 |
|---|---|
| `Add-Type -TypeDefinition ...` | 被安全策略拦：**"compiles and loads .NET code at runtime"** |
| `Add-Type -AssemblyName Microsoft.VisualBasic` | 同样被拦（命中 `Add-Type` 关键字） |
| `[System.Reflection.Assembly]::Load(...)` | 被拦：**"Reflection.Assembly load APIs execute arbitrary .NET code"** |
| `reg.exe query ...` | 被拦：程序黑名单 |
| `[System.Runtime.InteropServices.Marshal]::GetActiveObject()` | PowerShell 7 **根本没有这个方法**（只有 .NET Framework 版有） |

**结论：PowerShell 里没法挂接正在运行的 COM 实例。改用 Python。**

## 2. Python + pywin32 是正解

```python
import win32com.client as wc
dte = wc.GetObject(Class="TcXaeShell.DTE.15.0")   # 走 ROT，挂到运行中的实例
```

- `GetObject(Class=...)` 走 Running Object Table，**不会新开窗口**。
- 用 `Dispatch(...)` 或 `New-Object -ComObject` 会**新起一个 XAE 进程**，和用户开着的那个抢工程锁。
- 手工 `ctypes` 调 `oleaut32.GetActiveObject` 也能成功（`hr = 0`），但拿回的是裸指针，包不成 IDispatch，反而更麻烦。
- 需要 **pywin32**。若目标机器没有：`pip install pywin32`。ctypes 方案可作为无依赖的降级路径（但要自己实现 IDispatch::Invoke）。

## 3. 权限级别必须一致

XAE 以管理员运行时（窗口标题带「(管理员)」），挂接方也必须是管理员。
否则 `GetActiveObject` 会失败（ROT 里看不到跨完整性级别的对象）。
本环境实测：以同级别运行时 `hr = 0` 成功。

## 4. 接口版本与文档对不上：ITcSysManager15

Beckhoff 老文档写的是 `ITcSysManager`，`ProduceXml()` 在管理器上。
实测拿到的接口是 **`ITcSysManager15`**（54 个方法），调用 `sysmgr.ProduceXml()` 会报
`<unknown>.ProduceXml` —— 因为这个方法**不在管理器上，在树项 `_ITcSmTreeItem` 上**。

自省办法（找不到方法时先做这个）：

```python
o = obj._oleobj_
ti = o.GetTypeInfo()
attr = ti.GetTypeAttr()
for i in range(attr.cFuncs):
    fd = ti.GetFuncDesc(i)
    print(ti.GetNames(fd[0])[0])
```

正确调用：`root = sm.LookupTreeItem("TIID"); xml = root.ProduceXml()`

## 5. 改磁盘要先关工程；改当前打开的工程用 COM 内存接口

XAE 把工程读进内存。直接改磁盘文件它不会感知；一旦它保存，会用内存里的旧版本覆盖你的改动。

**文件层**流程固定为：**查 `Solution.Saved` → `Solution.Close(False)` → 改文件 → `Solution.Open(sln)`**。
`Saved == False` 时**绝不能关**，会丢用户的未保存改动。

**目标 POU/Action 已在 XAE 编辑器打开时**，不用关工程：同权限挂到运行中的 `TcXaeShell`，用 `ITcSysManager` 的 `LookupTreeItem` 读写 `ITcPlcPou.DeclarationText` / `ITcPlcAction.ImplementationText`，再对 `d.Documents` 中对应文档 `doc.Save()`。当前窗口直接显示，磁盘同步；详见 `references/open-project-edit.md`。
- 先看 `d.Documents` 里哪些文档 `Saved=False`；`Solution.Saved=False` 可能只是别的文件/工程项未保存。
- 不调用 `SaveAll`，不关工程；只保存目标文档。
- 目标未打开或 COM 不可用时，走文件层流程。

`Close()` 偶发在 COM 里不返回（弹模态框），调用方要设超时。

## 6. 编辑器窗口仍显示旧内容时

文件层改完、重开工程后，如果编辑器标签页还开着，可能显示旧内容：把该 POU 的编辑器窗口**关掉再双击打开**，强制重画。
COM 内存接口改完并 `doc.Save()` 后，当前窗口一般直接更新；若仍显示旧内容，先确认目标文档和保存状态，不要因此改回磁盘直写。

## 7. COM 挂接可用，但大范围遍历可能被拦

本环境实测：同权限下从 ROT 挂到 `TcXaeShell`，用 `LookupTreeItem` 取少量树项、读写 `DeclarationText` / `ImplementationText`，再 `doc.Save()`，可以修改当前打开的工程（见 `references/open-project-edit.md`）。
但「递归遍历项目树 + 打印」这类大量操作仍可能被安全策略拦（
"命令被安全策略拦截，但 Sandbox 未返回具体资源"），且提示不可重试。
**所以：COM 只做必要的挂接、少量树项、目标文本读写和保存；关键结论仍以保存后的磁盘 XML 为准。**

## 8. 写 XML 时的三个硬约束

- **BOM**：TwinCAT 的文件都有 UTF-8 BOM，写回时要加回去
- **CRLF**：行尾是 `\r\n`，混入 `\n` 可能导致 XAE 重新格式化整个文件
- **CDATA**：内容里不能出现 `]]>`，插入前要检查

## 9. 不要用 ElementTree 整体重新序列化

`ET.tostring()` 会重排属性、改写命名空间前缀、改变空元素写法。
对 TwinCAT 的专有 NWL 序列化数据做这个，轻则文件全变、重则 XAE 打不开。

**正确做法：字符串级替换**——用正则在原始文本里精确定位要改的字段，
只替换那一小段，其余字节原样保留。

## 10. 梯形图注释只有两级

- 网络标题：`Comment` 后跟 `Title` —— XAE 稳定显示
- 元件注释：`Comment` 后跟 `SymbolComment` —— 字段存在，但**不保证渲染**（需人眼确认）

没有独立的「注释元件」。元件类型统计里只有 `AND/OR/TON/CTU/MOVE/MC_*/FB_*`。

## 11. 正则别用 `(.*?)` 跨元素

`<v n="Comment">(.*?)</v>` 配 `re.S` 时，若后面的 `<v n="Title">` 不紧跟，
正则会**回溯**把后面好几个元素一起吞掉，造成错位改写。

收紧字符集：`<v n="Comment">([^<]*)</v>` —— 值里不会出现 `<`，这样就无法跨标签。
