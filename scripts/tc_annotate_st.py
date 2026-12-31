# -*- coding: utf-8 -*-
"""
给 ST 代码「插入」中文注释行（声明区 / 主实现 / 各 Action 均可）。

设计要点：**只插入 // 行，绝不改动任何原有代码行**。
    改完会自动比对「非注释代码行」是否与原文件完全一致，不一致就报警。

用法：
    python tc_annotate_st.py --file "POUs\\FB_X.TcPOU" --rules rules.json
    python tc_annotate_st.py --file ... --rules rules.json --dry-run

rules.json 示例：
{
  "rules": [
    {"scope": "decl", "anchor": "VAR_IN_OUT",
     "comments": ["// 轴接口（引用，不是拷贝）"]},

    {"scope": "action", "action": "ACT_ERROR",
     "anchor": "error[1]:=enable_err;",
     "comments": ["// 14 类错误汇总表", "// 1 使能错  2 复位错 ..."]},

    {"scope": "impl",
     "anchor": "CASE step OF",
     "comments": ["// 状态机"],
     "after": true}
  ]
}

anchor 默认要求「整行去空白后完全相等」；设 "contains": true 则改成包含匹配。
"nth": 2 表示匹配第 2 次出现（默认 1）。
"after": true 表示插在该行之后，默认插在之前。
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402

# 三个可编辑区域：声明区（整个 CDATA）、主实现 ST、某个 Action 的 ST
PAT_DECL = r"(<Declaration><!\[CDATA\[)(.*?)(\]\]></Declaration>)"


def pat_impl():
    return r"(<Implementation>\s*<ST><!\[CDATA\[)(.*?)(\]\]></ST>)"


def pat_action(name):
    return (r'(<Action Name="' + re.escape(name) +
            r'"[^>]*>(?:(?!</Action>).)*?<ST><!\[CDATA\[)(.*?)(\]\]></ST>)')


def annotate(text, rules, label):
    """在 text 里按 rules 插注释，返回新 text。"""
    lines = text.split("\n")
    out = []
    used = [0] * len(rules)
    for ln in lines:
        s = ln.strip()
        eol = "\r" if ln.endswith("\r") else ""
        before, after = [], []
        if s:
            for i, r in enumerate(rules):
                if used[i] >= r.get("nth", 1):
                    continue
                a = r["anchor"]
                ok = (a in s) if r.get("contains") else (s == a)
                if not ok:
                    continue
                used[i] += 1
                (after if r.get("after") else before).append(r)
        indent = ln[: len(ln) - len(ln.lstrip("\t "))] if s else ""
        for r in before:
            for c in r["comments"]:
                out.append((indent + c + eol) if c else eol)
        out.append(ln)
        for r in after:
            for c in r["comments"]:
                out.append((indent + c + eol) if c else eol)

    miss = [rules[i]["anchor"] for i in range(len(rules)) if used[i] == 0]
    print(f"  [{label}] 规则 {len(rules)} 条，命中 {sum(1 for u in used if u)} 条")
    for m in miss:
        print(f"      !! 未命中锚点: {m!r}")
    return "\n".join(out)


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help=".TcPOU 路径")
    ap.add_argument("--rules", required=True, help="规则 JSON")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    with open(a.rules, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    rules = cfg.get("rules", cfg if isinstance(cfg, list) else [])

    by_scope = {}
    for r in rules:
        scope = r.get("scope", "decl")
        if scope == "action":
            key = ("action", r.get("action"))
        else:
            key = (scope, None)
        by_scope.setdefault(key, []).append(r)

    txt = tc.read_text(a.file)
    original = txt

    # --- 声明区 ---
    if ("decl", None) in by_scope:
        m = re.search(PAT_DECL, txt, re.S)
        if not m:
            sys.exit("找不到 Declaration 区")
        body = annotate(m.group(2), by_scope[("decl", None)], "Declaration")
        txt = txt[: m.start(2)] + body + txt[m.end(2):]

    # --- 主实现 ST ---
    if ("impl", None) in by_scope:
        m = re.search(pat_impl(), txt, re.S)
        if not m:
            sys.exit("找不到 Implementation/ST 区")
        body = annotate(m.group(2), by_scope[("impl", None)], "Implementation")
        txt = txt[: m.start(2)] + body + txt[m.end(2):]

    # --- 各 Action ---
    for (scope, act), rs in by_scope.items():
        if scope != "action":
            continue
        m = re.search(pat_action(act), txt, re.S)
        if not m:
            print(f"  !! 找不到 Action {act}，跳过")
            continue
        body = annotate(m.group(2), rs, f"Action {act}")
        txt = txt[: m.start(2)] + body + txt[m.end(2):]

    # --- 安全校验：非注释代码行必须一字未变 ---
    import difflib

    before = tc.code_lines(original)
    after = tc.code_lines(txt)
    if before == after:
        print(f"  代码行 {len(after)} 行 —— 与原文完全一致 OK")
    else:
        print("  !! 代码行发生变化，已中止写入：")
        for d in list(difflib.unified_diff(before, after, lineterm=""))[:20]:
            print("    ", d)
        sys.exit(2)

    if a.dry_run:
        print("[dry-run] 未写盘")
        return

    bak = a.file + ".bak"
    with open(bak, "wb") as f:
        f.write(b"\xef\xbb\xbf" + original.encode("utf-8"))
    tc.write_text(a.file, txt)
    print(f"已写入。原文件备份: {bak}")


if __name__ == "__main__":
    main()
