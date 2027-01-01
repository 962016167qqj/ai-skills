# TwinCAT XAE Automation Skill

面向 Beckhoff TwinCAT 3 (XAE) 的 AI 技能包。让 AI 助手以先备份、可校验、可回退的方式读取和修改 TwinCAT 工程、编辑 WebVisu / TargetVisu 画面、在隔离副本中编译验证，并做 ADS 只读在线监控。

- 当前版本：V2.2
- 开源许可证：MIT
- 仓库：<https://github.com/962016167qqj/ai-skills>

> 仓库内只有技能文档和自动化脚本，不包含任何 TwinCAT 工程、PLC 程序、现场路由、TwinCAT 运行库或安装程序。

## 能力概览

- **工程读取与索引**：解析 `.tsproj` / `.plcproj` / `.TcPOU` / `.TcDUT` / `.TcGVL`，查看设备树、NC 轴、任务、程序、功能块和梯形图网络。
- **安全写入**：给 ST 代码加注释、给梯形图补网络标题、新增 POU；先备份并校验。
- **直接修改当前打开的 XAE 工程**：通过 COM 内存接口读写 `DeclarationText` / `ImplementationText`，只保存目标文档，不关闭当前工程。
- **可视化画面**：编辑 `.TcVIS`、`GlobalTextList.TcGTLO`、`.TcVMO`，支持 TcVIS 元素复制、文字表、按钮/指示灯和页面跳转校验。
- **隔离编译验证**：在临时副本中通过 XAE 构建工程，核对 BuildState、LastBuildInfo 和新生成的 `.app`，记录 SHA256。
- **ADS 只读监控**：按明确提供的 AMS NetId、端口和符号读取少量变量；不写 PLC、不强制变量、不改路由或运行状态。

## 目录结构

```text
.
├── SKILL.md                  # AI 技能入口与工作流程
├── 使用说明.md                # 中文使用说明
├── README.md
├── LICENSE
├── references/               # 文件格式、坑点、COM 编辑、本地 Git 说明
│   └── visu/                 # TcVIS / TcGTLO / TcVMO 画面编辑参考
└── scripts/                  # Python / PowerShell 工具脚本
```

## 环境要求

- Windows
- Beckhoff TwinCAT 3.1.4024.64（XAE Shell 15.0）为实测版本；其他版本请自行验证
- Python 3.9+
- `pywin32`（COM 挂接与编译）
- ADS 监控：Windows PowerShell 5.1 与本机 TwinCAT.Ads 4.x
- 工程的编译依赖需完整位于解决方案目录内

## 安装

将本仓库内容放到所用 AI 客户端的 `skills` 目录下，文件夹建议命名为 `twincat-xae-automation`，并确保下一层直接就是 `SKILL.md`：

```powershell
git clone https://github.com/962016167qqj/ai-skills.git twincat-xae-automation
```

已有同名版本请先备份。新开会话会加载技能。

## 快速开始

以下命令在技能根目录执行；示例里的路径、画面名、变量名均为占位名称，请换成实际值。

```powershell
# ADS 只读脚本自检（不连接设备）
powershell.exe -NoProfile -File .\scripts\tc_watch.ps1 -Check

# 在独立副本中编译（不会下载/激活）
python -B .\scripts\tc_build.py "D:\工程\示例.sln" --config Release --platform "TwinCAT RT (x64)" --port 851

# 校验可视化画面
python .\scripts\tcvis_tool.py validate --plc-dir "D:\示例\PLC"
```

更详细的用法请先读 [使用说明.md](使用说明.md) 和 [SKILL.md](SKILL.md)。

## 安全边界

- 编译只在独立临时副本进行，不下载、不激活、不写 PLC，也不代表现场运行正常。
- ADS 仅支持只读；只有用户明确要求且已核实 AMS NetId、端口和符号时才读取。自检不访问 PLC。
- 修改工程前先备份。目标 POU/Action 已在 XAE 打开时优先走 COM 内存接口，只调用目标文档的 `doc.Save()`，不要 `SaveAll`，不要丢弃用户未保存的修改。
- 遵守项目自身的本地 Git 规范：只暂存指定文件，不推送、不擅自合并 develop/main，不提交许可、口令、缓存、`_Boot` 或编译产物。
- 本技能不包含也无法替代设备安全设计；实际下载、激活和设备动作必须由有权限的人员按现场规程执行。

## 许可

本项目采用 [MIT License](LICENSE) 开源。

Beckhoff、TwinCAT 等名称和商标归其各自权利人所有；本项目为独立工具，与 Beckhoff Automation 无隶属或官方背书关系。
