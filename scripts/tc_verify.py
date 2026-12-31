# -*- coding: utf-8 -*-
"""
改动前后的安全校验：证明「只改了文字，没改结构」。

比对项：
  1. XML 是否还能解析
  2. 梯形图结构指纹（BoxType / Operand / Type / Id / LValue / SymbolComment 的完整序列）
  3. 声明区「非注释代码行」
  4. 主实现与各 Action 的「非注释代码行」
  5. rung 数量

用法：
    python tc_verify.py --old "D:\\backup" --new "D:\\proj\\POUs" --files a.TcPOU,b.TcPOU
    python tc_verify.py --old ... --new ... --files a.TcPOU --show-titles
"""
import argparse
import difflib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402

SIG_KEYS = ("BoxType", "Operand", "Type", "Id", "LValue", "SymbolComment",
            "NetworkListComment", "BranchCounter", "CallType")


def lad_signature(root):
    sig = []
    for nwl in root.iter("NWL"):
        for v in nwl.iter("v"):
            k = v.get("n")
            if k in SIG_KEYS:
                sig.append((k, (v.text or "").strip()))
    return sig


def rung_titles(root):
    out = []
    for nwl in root.iter("NWL"):
        vals = [(v.get("n"), v.text or "") for v in nwl.iter("v")]
        for s in tc.rung_starts(vals):
            out.append(tc.strip_quotes(vals[s][1]))
    return out


def st_blocks(root):
    """返回 [(标签, 非注释代码行)]，覆盖声明区、主实现、每个 Action。"""
    res = []
    res.append(("声明区", tc.code_lines(tc.first_text(root, "Declaration"))))
    impl = next(root.iter("Implementation"), None)
    if impl is not None:
        for e in impl.iter("ST"):
            res.append(("主实现 ST", tc.code_lines(e.text or "")))
            break
    for act in root.iter("Action"):
        for e in act.iter("ST"):
            res.append((f"Action {act.get('Name')}", tc.code_lines(e.text or "")))
            break
    return res


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True, help="备份目录")
    ap.add_argument("--new", required=True, help="当前工程目录")
    ap.add_argument("--files", required=True, help="逗号分隔的文件名")
    ap.add_argument("--show-titles", action="store_true", help="打印 rung 标题")
    a = ap.parse_args()

    ok = True
    for f in [x.strip() for x in a.files.split(",") if x.strip()]:
        print("=" * 74)
        print(f)
        print("=" * 74)
        po = os.path.join(a.old, f)
        pn = os.path.join(a.new, f)
        for p, tag in ((po, "旧"), (pn, "新")):
            if not os.path.exists(p):
                print(f"  {tag}文件不存在：{p}")
                ok = False
        if not (os.path.exists(po) and os.path.exists(pn)):
            continue
        try:
            ro, rn = tc.load_root(po), tc.load_root(pn)
            print("  XML 解析：通过")
        except Exception as e:  # noqa: BLE001
            print("  XML 解析失败：", e)
            ok = False
            continue

        so, sn = lad_signature(ro), lad_signature(rn)
        same = so == sn
        print(f"  梯形图结构指纹: {len(so)} -> {len(sn)}", "一致 OK" if same else "不一致 !!")
        ok &= same
        if not same:
            for x, y in zip(so, sn):
                if x != y:
                    print("     首个差异:", x, "->", y)
                    break

        to, tn = rung_titles(ro), rung_titles(rn)
        same = len(to) == len(tn)
        print(f"  rung 数量: {len(to)} -> {len(tn)}", "OK" if same else "不一致 !!")
        ok &= same

        bo, bn = st_blocks(ro), st_blocks(rn)
        if len(bo) != len(bn):
            print(f"  !! 区块数量不同 {len(bo)} -> {len(bn)}")
            ok = False
        else:
            for (lo, co), (ln_, cn) in zip(bo, bn):
                if co == cn:
                    print(f"  {lo:<22} {len(co):>4} 行  一致 OK")
                else:
                    ok = False
                    print(f"  {lo:<22} 不一致 !! 原 {len(co)} 行 / 新 {len(cn)} 行")
                    for d in list(difflib.unified_diff(co, cn, lineterm=""))[:12]:
                        print("     ", d)

        if a.show_titles and tn:
            print("  当前 rung 标题:")
            for i, t in enumerate(tn, 1):
                print(f"    #{i:>2} {t}")

    print()
    print("总体:", "全部通过" if ok else "有问题")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
