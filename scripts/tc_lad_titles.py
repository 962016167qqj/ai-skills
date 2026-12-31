# -*- coding: utf-8 -*-
"""
读 / 写梯形图网络的「网络标题」（显示在每段 rung 正上方的那行文字）。

TwinCAT 梯形图的注释只有两级，没有独立的「注释元件」：
  1) 网络标题   <v n="Comment">…</v> 后面紧跟 <v n="Title">   ← 本脚本处理这一级
  2) 元件注释   <v n="Comment">…</v> 后面紧跟 <v n="SymbolComment">
只有第 1 级在 XAE 里稳定显示。第 2 级字段存在，但部分版本不渲染。

用法：
    # 列出所有 rung
    python tc_lad_titles.py --list "POUs\\FB_X.TcPOU"

    # 按 JSON 写入（键是 rung 序号，从 1 开始；值是新标题）
    python tc_lad_titles.py --apply "POUs\\FB_X.TcPOU" --titles titles.json
    python tc_lad_titles.py --apply ... --titles titles.json --dry-run

titles.json 示例：
    {"5": "复位：Execute 上升沿触发，Done→reset_done", "6": "停机复位"}
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402

# 只匹配「紧跟 Title 的 Comment」，字符集排除 '<' 防止回溯吞掉后续标签
PAT = re.compile(r'<v n="Comment">([^<]*)</v>(\s*<v n="Title">)')


def list_rungs(path):
    root = tc.load_root(path)
    rows = []
    for nwl in root.iter("NWL"):
        vals = [(v.get("n"), v.text or "") for v in nwl.iter("v")]
        starts = tc.rung_starts(vals)
        for k, s in enumerate(starts):
            end = starts[k + 1] if k + 1 < len(starts) else len(vals)
            seg = vals[s:end]
            title = tc.strip_quotes(vals[s][1])
            boxes = [tc.strip_quotes(t) for n, t in seg if n == "BoxType"]
            ops = [tc.strip_quotes(t) for n, t in seg if n == "Operand"]
            uniq = []
            for o in ops:
                if o and o not in uniq:
                    uniq.append(o)
            rows.append((k + 1, title, boxes, uniq))
    return rows


def apply_titles(path, mapping, dry):
    txt = tc.read_text(path)
    ms = list(PAT.finditer(txt))
    if not ms:
        sys.exit("没找到任何 rung-start Comment，检查文件是否为梯形图 POU")

    edits = []
    for i, m in enumerate(ms, 1):
        new = mapping.get(str(i)) or mapping.get(i)
        if not new:
            continue
        newval = '"' + str(new) + '"'
        if m.group(1) == newval:
            print(f"  #{i:>2} 已是目标值，跳过")
            continue
        print(f"  #{i:>2} 原: {m.group(1)[:60]!r}")
        print(f"       新: {newval!r}")
        edits.append((m.start(1), m.end(1), newval))

    over = [k for k in mapping if int(k) > len(ms)]
    if over:
        print(f"  !! 超出 rung 总数的序号: {over}")

    if not edits:
        print("没有需要修改的项")
        return
    if dry:
        print(f"[dry-run] 待替换 {len(edits)} 处，未写盘")
        return

    for s, e, v in reversed(edits):   # 倒序替换，避免偏移错乱
        txt = txt[:s] + v + txt[e:]
    tc.write_text(path, txt)
    print(f"已写入 {len(edits)} 处")


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", metavar="TCPOU", help="列出 rung")
    ap.add_argument("--apply", metavar="TCPOU", help="写入网络标题")
    ap.add_argument("--titles", help="JSON 文件：rung 序号 -> 标题")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.list:
        for idx, title, boxes, ops in list_rungs(a.list):
            print(f"#{idx:>2}  标题={title!r}")
            print(f"      元件: {boxes}")
            print(f"      变量: {ops[:20]}")
        return

    if not a.apply:
        ap.error("需要 --list 或 --apply")
    if not a.titles:
        ap.error("--apply 需要 --titles")

    with open(a.titles, "r", encoding="utf-8") as f:
        mapping = json.load(f)
    if isinstance(mapping, list):          # 也接受数组形式
        mapping = {str(i + 1): v for i, v in enumerate(mapping) if v}
    apply_titles(a.apply, mapping, a.dry_run)


if __name__ == "__main__":
    main()
