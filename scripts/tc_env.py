# -*- coding: utf-8 -*-
"""
探测 TwinCAT 环境：安装版本、运行实例、当前解决方案、目标与设备树概况。

用法：
    python tc_env.py                 # 全部信息
    python tc_env.py --no-com        # 只看安装信息，不碰 COM
    python tc_env.py --progid TcXaeShell.DTE.17.0

只读，不修改任何东西。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402


def registry_info():
    out = {}
    try:
        import winreg
    except ImportError:
        return out
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Beckhoff\TwinCAT3\3.1"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Beckhoff\TwinCAT3\3.1"),
    ]
    for hive, path in keys:
        try:
            with winreg.OpenKey(hive, path) as k:
                for name in ("InstallDir", "BootDir", "ConfigDir", "CurrentProject"):
                    try:
                        out[name] = winreg.QueryValueEx(k, name)[0]
                    except OSError:
                        pass
                if out:
                    break
        except OSError:
            continue
    # 版本号直接从 TcSysUI.exe 读文件版本
    exe = r"C:\TwinCAT\3.1\System\TcSysUI.exe"
    if os.path.exists(exe):
        try:
            import win32api
            info = win32api.GetFileVersionInfo(exe, "\\")
            ms, ls = info["FileVersionMS"], info["FileVersionLS"]
            out["Version"] = "%d.%d.%d.%d" % (
                ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)
        except Exception:
            pass
    return out


def com_info(progid):
    print("\n=== COM 挂接 ===")
    try:
        dte = tc.attach(progid)
    except Exception as e:
        print("挂接失败：", e)
        return
    sol = dte.Solution
    print("DTE 版本      :", dte.Version)
    print("解决方案      :", sol.FullName or "(未打开)")
    print("IsOpen        :", sol.IsOpen)
    try:
        print("Saved         :", sol.Saved)
    except Exception:
        pass

    if not sol.IsOpen:
        print("工程未打开，跳过树结构读取")
        return

    try:
        sm = tc.sysmanager(dte)
    except Exception as e:
        print("取 ITcSysManager 失败：", e)
        return

    for label, fn in (
        ("目标 NetId", lambda: sm.GetTargetNetId()),
        ("TwinCAT 已启动", lambda: sm.IsTwinCATStarted()),
    ):
        try:
            print(f"{label:<14}:", fn())
        except Exception as e:
            print(f"{label:<14}: 取不到（{e}）")

    print("\n--- 顶层树 ---")
    for path in ("TIID", "TIPC"):
        try:
            item = tc.lookup(sm, path)
            print(f"{path}  {item.Name}  children={item.ChildCount}")
            for i in range(1, min(item.ChildCount, 30) + 1):
                c = item.Child(i)
                print(f"    [{i}] {c.Name}   path={c.PathName}   type={c.ItemType}")
        except Exception as e:
            print(f"{path} 读取失败：{e}")


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--progid", default=None, help="DTE ProgID，默认自动尝试")
    ap.add_argument("--no-com", action="store_true", help="不调用 COM，只读注册表")
    a = ap.parse_args()

    print("=== 安装信息 ===")
    info = registry_info()
    if not info:
        print("未在注册表找到 TwinCAT 3.1 安装信息（可能未安装或路径不同）")
    for k, v in info.items():
        print(f"{k:<15}: {v}")

    if not a.no_com:
        com_info(a.progid)


if __name__ == "__main__":
    main()
