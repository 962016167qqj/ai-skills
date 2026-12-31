# -*- coding: utf-8 -*-
"""
安全地开关 TwinCAT 解决方案。

为什么需要它：XAE 会把整个工程读进内存，直接改磁盘文件它不会感知，
下次保存会用内存里的旧版本覆盖掉你的修改。所以写入前必须先关工程，
写完再重新打开。本脚本带 Saved 守卫，绝不在有未保存改动时关闭。

用法：
    python tc_solution.py --status
    python tc_solution.py --close
    python tc_solution.py --open "D:\\proj\\X.sln"
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--progid")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--close", action="store_true")
    ap.add_argument("--open", metavar="SLN")
    a = ap.parse_args()

    dte = tc.attach(a.progid)
    sol = dte.Solution

    if a.status or not (a.close or a.open):
        print("解决方案 :", sol.FullName or "(未打开)")
        print("IsOpen   :", sol.IsOpen)
        try:
            print("Saved    :", sol.Saved)
        except Exception:
            print("Saved    : 取不到")
        return

    if a.close:
        if not sol.IsOpen:
            print("工程本来就没打开")
            return
        if not sol.Saved:
            print("拒绝执行：工程有未保存改动，请先保存或手动关闭")
            sys.exit(1)
        sol.Close(False)
        print("已关闭。IsOpen =", sol.IsOpen)

    if a.open:
        sln = os.path.abspath(a.open)
        if not os.path.exists(sln):
            sys.exit(f"找不到解决方案文件：{sln}")
        sol.Open(sln)
        print("已打开 IsOpen =", sol.IsOpen)
        print("解决方案 :", sol.FullName)


if __name__ == "__main__":
    main()
