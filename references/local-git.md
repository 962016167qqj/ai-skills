# TwinCAT 本地 Git 操作

适用于已纳入本地 Git 的工程。钢网吊装先看 D:/QQJ工程/2026/03广州钢网搬运/钢网吊装_Git/打开工程.md。原版本库只读，不上传代码。

1. 在实际解决方案目录执行 git rev-parse --show-toplevel、git worktree list、git status --short --branch、git log -1 --oneline。比对 XAE 正在打开的完整路径和用户指定基点，不能仅凭工程标题选版本。
2. Codex 使用 codex，WorkBuddy 使用 workbuddy。若需从 develop 起步，先用 git rev-list --left-right --count HEAD...develop 看分叉。干净且只落后时可按任务 git merge --ff-only develop。已分叉先审查各自改动。
3. 检查 git diff、git diff --cached 及新增文件。未保存的编辑器内容不会进入 Git。现场修改先备份，明确属于任务的已保存改动单独提交为恢复点，保留其他暂存内容。禁止强制切换、清理、重置或擅自关闭编辑器。
4. 记录起点提交号、需求和验收条件。改动时写清中文注释，保留现场确认过的接口。不要跟踪许可、口令、缓存、_Boot 或编译产物。仅 git add -- 指定文件。
5. 用 git diff --cached --check 和 git diff --cached 核对。按 code-review 对照基点检查规范及需求，包含新增文件。按本技能在隔离副本执行 tc_verify.py、tc_build.py，检查本次构建记录和新产物。失败或未测如实记录，不把命令退出码当成通过。**改完立即按本条提交，不要让用户提醒；只 git add -- 本次指定文件，无关的未提交/未跟踪文件不要带入；提交说明写清中文用途、测试结果和未测项。**
6. 按功能中文提交，注明验证范围和剩余问题，交付分支、提交号、路径及未测项。检查通过后按任务在 develop 整合并重新验证。TwinCAT XML、硬件映射和画面冲突逐处检查。现场确认后才更新 main，记录确认范围，创建不重名的版本标签。禁止挪动旧标签。
7. 查旧版用 git diff 旧标签 新标签 -- 文件路径。恢复旧工程优先用 git worktree add --detach 新目录 旧标签。定期 git bundle create 新文件.bundle --all 并 git bundle verify 新文件.bundle，另盘备份。仓库提交不代表 PLC 现场运行版本，不自动下载、激活或在线写入。
