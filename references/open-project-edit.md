# 直接修改当前打开的 XAE 工程（COM 内存接口）

**适用**：XAE 已打开目标工程，目标 POU（声明/主实现）或某个 Action 的文本已在编辑器打开；不想关闭/重新打开工程。已在本机 TcXaeShell 15.0 + TwinCAT 3.1.4024.64 实测：修改 `PRG_Example` 的 `DeclarationText` / `ACT_Main` 的 `ImplementationText`，`doc.Save()` 后当前窗口直接更新、磁盘同步，XAE 不关；编译另用独立副本。

**前提**：pywin32；XAE 与调用进程同一权限级别；目标 POU/Action 已在编辑器打开（`d.Documents` 能看到对应文档）。`Solution.Saved=False` 不一定代表目标文档未保存，先检查 `d.Documents` 里每个文档的 `Saved`。

## 脚本骨架

```python
import pythoncom, win32com.client as w
from pathlib import Path
import xml.etree.ElementTree as ET
import shutil

SOLUTION = Path(r"D:\proj\MyProject.sln")
POU_TREE = r"TIPC^<PLC名>^<PLC Project>^POUs^PRG_Example"
ACTION = "ACT_Main"
POU_FILE = Path(r"D:\proj\MyProject\...\PRG_Example.TcPOU")

# 1) 挂到正在运行的、打开目标解决方案的 XAE
r = pythoncom.GetRunningObjectTable()
d = None
for x in r:
    try:
        if "DTE" not in x.GetDisplayName(pythoncom.CreateBindCtx(0), None):
            continue
        cand = w.Dispatch(r.GetObject(x).QueryInterface(pythoncom.IID_IDispatch))
        if cand.Solution.IsOpen and Path(cand.Solution.FullName).resolve() == SOLUTION.resolve():
            d = cand
            break
    except Exception:
        pass
assert d is not None, "没有找到打开目标解决方案的 TcXaeShell"

print("未保存文档:", [i.Name for i in d.Documents if not i.Saved])

# 2) 取项目树项
s = d.Solution.Projects.Item(1).Object
p = s.LookupTreeItem(POU_TREE)
a = s.LookupTreeItem(p.PathName + "^" + ACTION)

# 3) 备份当前磁盘 + 内存文本（路径按需改）
backup = POU_FILE.parent / (POU_FILE.stem + "_backup")
backup.mkdir(exist_ok=False)
shutil.copy2(POU_FILE, backup / POU_FILE.name)
(backup / "Declaration.txt").write_bytes(p.DeclarationText.encode("utf-8"))
(backup / (ACTION + ".txt")).write_bytes(a.ImplementationText.encode("utf-8"))

# 4) 在内存文本上改（保留用户已有的未保存修改）
impl = a.ImplementationText
new_impl = impl.replace("OLD", "NEW")
assert new_impl != impl
a.ImplementationText = new_impl

decl = p.DeclarationText
new_decl = decl.replace("OLD", "NEW")
p.DeclarationText = new_decl

# 5) 找到对应文档并保存（动作是 <POU>.TcPOU;<POU>.<Action>）
doc = next(i for i in d.Documents if i.Name.endswith(";PRG_Example.ACT_Main"))
print(doc.Save(), doc.Saved)

# 6) 读回磁盘 XML 核对
disk = ET.parse(POU_FILE).find('.//Action[@Name="ACT_Main"]/Implementation/ST').text
assert disk.splitlines() == a.ImplementationText.splitlines()
```

## 文档名与树项

- `d.Documents` 里：POU 本身名称形如 `PRG_Example.TcPOU`；Action 名称形如 `PRG_Example.TcPOU;PRG_Example.ACT_Main`。先列出 `[(i.Name, i.Saved) for i in d.Documents]` 再匹配，不要猜。
- 树项路径从 XAE 项目树取；本机实测 `Solution.Projects.Item(1).Object` 是 `ITcSysManager15`，`LookupTreeItem` 可返回 POU/Action 树项，`.DeclarationText` / `.ImplementationText` 可读写。
- 目标文档没打开时 `d.Documents` 找不到它；不要硬造文档对象。让用户在 XAE 打开该 POU/Action，或改走文件层流程（保存 → 关闭 → 改文件 → 重开）。

## 安全边界

- 不要 `Solution.Close(False)`；不要 `SaveAll`（会把别的未保存文档一起保存）。只 `doc.Save()` 目标文档。
- 如果目标文档本身有用户未保存修改，直接在内存文本上改会保留它们；保存会把它们一并落盘，提交前要按 Git 流程确认这些修改是否属于本次任务，必要时单独存档/提交。
- `Solution.Saved` 可能因为别的工程文件/未保存文档仍为 False；不要据此关/存整个工程。
- 直接改磁盘文件不会刷新打开的 XAE；XAE 保存时会用内存旧版本覆盖。改打开的工程必须走 COM。
- XAE 保存会刷新 `<LineId>` 元数据；正常，随本次改动保留。
- 改完仍按项目的本地 Git 流程直接提交本次指定文件；编译用 `scripts/tc_build.py` 或项目构建脚本在独立副本跑，不下载/激活/写 PLC。
- 修改声明/代码后，`tc_verify.py` 会出现预期差异；逐条核对是否都是本次改动，以独立副本编译结果作为构建验证。

## 相关

- `references/pitfalls.md` 第 5/7 节
- `references/local-git.md`
