# -*- coding: utf-8 -*-
"""
导出整个 PLC 工程的可读内容，用于「先看懂再动手」。

产物（写到 --out 目录）：
    <对象名>.txt   每个 POU/DUT/GVL 一份：声明区 + 主实现 ST + 各 Action
    _summary.txt   对象清单（类型 / 声明行数 / ST 行数 / 梯形图网络数 / 动作名）
    _lad_rungs.txt 每个梯形图网络拆成 rung，列出元件类型与操作数

用法：
    python tc_dump_plc.py --plc-dir "D:\\proj\\MyPlc" --out "D:\\dump"
    python tc_dump_plc.py --proj-root "D:\\proj\\MyProject"   # 自动找 plcproj

只读。
"""
import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402

# 操作数里这些是类型名/关键字，不是有意义的变量，统计时跳过
SKIP_OPS = {
    "BOOL", "LREAL", "REAL", "INT", "DINT", "UDINT", "WORD", "DWORD", "TIME",
    "AXIS_REF", "AXIS_REF_SM3", "EN", "ENO", "FunctionBlock", "TRUE", "FALSE",
    "System.Boolean", "System.Int32", "System.Int64", "System.String",
}


def kind_of(name, ext, decl):
    if ext == ".TcDUT":
        return "DUT"
    if ext == ".TcGVL":
        return "GVL"
    if ext == ".TcTTO":
        return "TASK"
    m = re.search(r"^\s*(PROGRAM|FUNCTION_BLOCK|FUNCTION|INTERFACE)\s+\w+",
                  decl, re.M | re.I)
    return m.group(1).upper() if m else "?"


def rungs(root):
    """把一个 NWL 拆成 rung，返回 [(标题, [元件类型], [操作数])]。"""
    result = []
    for nwl in root.iter("NWL"):
        vals = [(v.get("n"), v.text or "") for v in nwl.iter("v")]
        starts = tc.rung_starts(vals)
        for k, s in enumerate(starts):
            end = starts[k + 1] if k + 1 < len(starts) else len(vals)
            seg = vals[s:end]
            title = tc.strip_quotes(vals[s][1])
            boxes = [tc.strip_quotes(t) for n, t in seg if n == "BoxType"]
            ops = []
            for n, t in seg:
                if n != "Operand":
                    continue
                v = tc.strip_quotes(t)
                if v and v not in SKIP_OPS and v not in ops:
                    ops.append(v)
            result.append((title, boxes, ops))
    return result


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--plc-dir", help="含 *.plcproj 的目录")
    ap.add_argument("--proj-root", help="工程根目录，自动定位 PLC 目录")
    ap.add_argument("--out", default="plc_dump", help="输出目录")
    a = ap.parse_args()

    plc = a.plc_dir or (tc.find_plc_dir(a.proj_root) if a.proj_root else None)
    if not plc or not os.path.isdir(plc):
        sys.exit("找不到 PLC 工程目录，请用 --plc-dir 指定")
    os.makedirs(a.out, exist_ok=True)

    files = sorted(
        glob.glob(os.path.join(plc, "**", "*.TcPOU"), recursive=True)
        + glob.glob(os.path.join(plc, "**", "*.TcDUT"), recursive=True)
        + glob.glob(os.path.join(plc, "**", "*.TcGVL"), recursive=True)
        + glob.glob(os.path.join(plc, "**", "*.TcTTO"), recursive=True)
    )

    summary = []
    lad_report = []

    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        ext = os.path.splitext(path)[1]
        try:
            root = tc.load_root(path)
        except Exception as e:  # noqa: BLE001
            summary.append((name, ext, "解析失败", 0, 0, 0, str(e)))
            continue

        decl = tc.first_text(root, "Declaration")
        st = tc.first_text(root, "ST")
        actions = [x.get("Name") for x in root.iter("Action")]
        n_nwl = sum(1 for _ in root.iter("NWL"))
        kind = kind_of(name, ext, decl)

        body = [f"################ {name} ({kind}) ################",
                f"# 梯形图网络数: {n_nwl}   动作: {actions}", ""]
        body.append("========== DECLARATION ==========")
        body.append(decl)
        body.append("")
        body.append("========== IMPLEMENTATION (ST) ==========")
        body.append(st)
        for act in root.iter("Action"):
            an = act.get("Name")
            ast = ""
            for s in act.iter("ST"):
                ast = s.text or ""
            body.append("")
            body.append(f"========== ACTION {an} ==========")
            body.append(ast)
        with open(os.path.join(a.out, name + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(body))

        summary.append((name, kind, ext, decl.count("\n") + 1 if decl.strip() else 0,
                        st.count("\n") + 1 if st.strip() else 0, n_nwl,
                        ", ".join(actions)))

        rs = rungs(root)
        if rs:
            lad_report.append(f"\n{'=' * 70}\n{name}  ({len(rs)} 个 rung)\n{'=' * 70}")
            for i, (title, boxes, ops) in enumerate(rs, 1):
                lad_report.append(f"  #{i}  标题={title!r}")
                lad_report.append(f"      元件: {boxes}")
                lad_report.append(f"      变量: {ops[:24]}")

    # 汇总
    lines = [f"{'名称':<28}{'类型':<14}{'声明':>6}{'ST':>6}{'梯形图':>7}  动作",
             "-" * 96]
    for name, kind, ext, dl, sl, nn, acts in sorted(summary):
        lines.append(f"{name:<28}{kind:<14}{dl:>6}{sl:>6}{nn:>7}  {acts}")
    lines.append("-" * 96)
    lines.append(f"共 {len(summary)} 个对象")
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(a.out, "_summary.txt"), "w", encoding="utf-8") as f:
        f.write(text)

    if lad_report:
        with open(os.path.join(a.out, "_lad_rungs.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lad_report))
        print("\n梯形图 rung 清单 -> _lad_rungs.txt")

    print("\n输出目录:", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
