#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TwinCAT 3 TcVIS 可视化画面工具箱（安全改 XML）。

子命令：
    backup         备份画面/文字表/Visualization Manager/plcproj
    list           列出某个 .TcVIS 的元素（下标、类型、坐标、文字、变量、TextId）
    validate       校验整个 PLC 目录：XML 可解析、BOM/CRLF、TextId 合法且与文字表一致、
                   元素唯一标识未重号、各画面 GeneratedLMMDescriptions GUID 不撞车、
                   新 .TcVIS 已注册进 .plcproj
    add-text       向 GlobalTextList.TcGTLO 追加一条文字，自动分配未用的数字 TextID
    clone-element  从模板画面复制一个元素到目标画面（自动新 GUID / GenElemInst / 元素 Id，
                   自动改坐标+中心点，可选新建文字、改显示变量/状态变量/按钮变量/成员覆盖）

约定：
    - 文件编码 UTF-8 带 BOM，换行 CRLF。
    - 元素里的文字编号成员 823443203L 必须是带引号字符串（如 "1100"），对应 GlobalTextList 的 TextID。
    - 改磁盘文件前请先 backup；改完请 validate；然后按 references/xae-reload-and-build.md 重载 XAE 并编译。
"""

import argparse
import io
import os
import re
import shutil
import sys
import time
import uuid
import xml.etree.ElementTree as ET

NL = "\r\n"
T = "\t"


# ----------------------------------------------------------------------------
# 基础读写
# ----------------------------------------------------------------------------
def read_text(path):
    """读 UTF-8(BOM) 文件，保留 CRLF。"""
    with io.open(path, "r", encoding="utf-8-sig", newline="") as f:
        return f.read()


def write_text(path, text):
    """写回 UTF-8(BOM) 文件，保留 CRLF。"""
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(text)


def raw_file_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def check_encoding(path):
    """检查 BOM 与换行：返回问题列表。"""
    issues = []
    raw = raw_file_bytes(path)
    if raw[:3] != b"\xef\xbb\xbf":
        issues.append("缺少 UTF-8 BOM")
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    if crlf != lf:
        issues.append("换行不是全 CRLF（CRLF=%d, LF=%d）" % (crlf, lf))
    return issues


# ----------------------------------------------------------------------------
# TcVIS 元素列表切分 / 成员读写
# ----------------------------------------------------------------------------
def split_elements(text):
    """
    把 TcVIS 的 VisualElementList 切成 (head, blocks, tail)。
    head  = 到 <l n="VisualElementList" ...> 的 '>' 为止
    blocks = 每个 '<o>\\r\\n ... \\r\\n</o>' 元素块（不含外层缩进以外的内容）
    tail  = 从 '</l>'（包括前面的 CRLF）开始到文件结尾
    """
    a = text.index('            <l n="VisualElementList"')
    gt = text.index('>', a) + 1
    b = text.index(NL + '            </l>', gt)
    blocks = re.findall(r'              <o>' + NL + r'.*?' + NL + r'              </o>', text[gt:b], re.S)
    return text[:gt], blocks, text[b:]


def join_elements(head, blocks, tail):
    return head + NL + NL.join(blocks) + tail


def members(block):
    """{成员ID: 原始值文本(含引号)}"""
    return {m.group(1): m.group(2) for m in re.finditer(r'<v n="Id">(\d+L)</v>\s*<v n="Value">([^<]*)</v>', block)}


def meta(block, name):
    m = re.search(r'<v n="' + re.escape(name) + r'">([^<]*)</v>', block)
    return m.group(1) if m else None


def unquote(v):
    if v is None:
        return ""
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1].replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
    return v


def set_member(block, mid, raw_value):
    """把成员 mid 的值改为 raw_value（原样写入，字符串请自行带引号）。"""
    pat = r'(<v n="Id">' + mid + r'</v>\s*<v n="Value")([^>]*>)([^<]*)(</v>)'
    out, n = re.subn(pat, lambda m: m.group(1) + m.group(2) + raw_value + m.group(4), block, count=1)
    if n != 1:
        raise ValueError("成员 %s 不存在或无法唯一匹配（n=%d）" % (mid, n))
    return out


def set_meta(block, name, raw_value):
    pat = r'(<v n="' + re.escape(name) + r'">)([^<]*)(</v>)'
    out, n = re.subn(pat, lambda m: m.group(1) + raw_value + m.group(3), block, count=1)
    if n != 1:
        raise ValueError("元字段 %s 未找到（n=%d）" % (name, n))
    return out


def set_named_color(block, mid, color_int, canonical_name):
    """改 NamedStyleColor 成员（填充色/报警色等）的 Color + CanonicalName。"""
    pat = (r'(<v n="Id">' + mid + r'</v>\s*<l n="Value" t="ArrayList" cet="NamedStyleColor">\s*<o>\s*<v n="Color">)'
           r'-?\d+(</v>\s*<v n="CanonicalName">")[^"]*("</v>)')
    out, n = re.subn(pat, lambda m: m.group(1) + str(color_int) + m.group(2) + canonical_name + m.group(3), block, count=1)
    if n != 1:
        raise ValueError("颜色成员 %s 不存在或结构不同（n=%d）" % (mid, n))
    return out


def visu_name_and_id(text):
    m = re.search(r'<Visu\s+Name="([^"]+)"\s+Id="(\{[^"]+\})"', text)
    if not m:
        raise ValueError("找不到 <Visu Name=... Id=...>")
    return m.group(1), m.group(2)


def find_visu(plc_dir, name_or_file):
    """按文件名 / 不含扩展名 / 画面 Name 查找 .TcVIS 的路径。"""
    vis_dir = os.path.join(plc_dir, "VISUs")
    cands = [name_or_file, name_or_file + ".TcVIS"]
    for c in cands:
        p = os.path.join(vis_dir, c)
        if os.path.isfile(p):
            return p
    # 再按画面 Name 找
    for fn in os.listdir(vis_dir):
        if fn.lower().endswith(".tcvis"):
            p = os.path.join(vis_dir, fn)
            try:
                nm, _ = visu_name_and_id(read_text(p))
            except Exception:
                continue
            if nm.lower() == name_or_file.lower() or os.path.splitext(fn)[0].lower() == name_or_file.lower():
                return p
    raise FileNotFoundError("在 %s 里找不到画面 %s" % (vis_dir, name_or_file))


# ----------------------------------------------------------------------------
# GlobalTextList
# ----------------------------------------------------------------------------
def gtl_path_of(plc_dir):
    return os.path.join(plc_dir, "GlobalTextList.TcGTLO")


def load_gtl(plc_dir):
    """返回 (text, rows)  rows: {TextID字符串: 原始带引号的TextDefault}"""
    p = gtl_path_of(plc_dir)
    s = read_text(p)
    rows = {}
    for m in re.finditer(r'<v n="TextID">"([^"]*)"</v>\s*<v n="TextDefault">("[^"]*")</v>', s):
        rows[m.group(1)] = m.group(2)
    return s, rows


def append_gtl_row(plc_dir, text_id, text_default):
    """在 TextList 末尾追加一行文字行。text_default 传显示文字（自动加引号并转义）。"""
    p = gtl_path_of(plc_dir)
    s = read_text(p)
    if re.search(r'<v n="TextID">"' + re.escape(str(text_id)) + r'"</v>', s):
        raise ValueError("TextID %s 已存在" % text_id)
    esc = text_default.replace('"', "&quot;")
    k = s.index('<l n="Languages"')
    end = s.rindex(NL + '            </l>', 0, k) if False else s.rindex(NL + '          </l>', 0, k)
    row = NL.join([
        '            <o>',
        '              <v n="TextID">"' + str(text_id) + '"</v>',
        '              <v n="TextDefault">"' + esc + '"</v>',
        '              <l n="LanguageTexts" t="ArrayList" />',
        '            </o>',
    ])
    s = s[:end] + NL + row + s[end:]
    write_text(p, s)
    return text_id


def next_text_id(rows):
    nums = [int(k) for k in rows if str(k).isdigit()]
    n = (max(nums) + 1) if nums else 1100
    # 建议使用 1100 以上，避免和项目里旧 0~999 号段撞
    if n < 1100:
        n = 1100
    used = set(str(x) for x in nums)
    while str(n) in used:
        n += 1
    return n


# ----------------------------------------------------------------------------
# 子命令：backup
# ----------------------------------------------------------------------------
def cmd_backup(args):
    plc = os.path.abspath(args.plc_dir)
    tag = args.tag or time.strftime("%Y%m%d_%H%M%S")
    out = args.out or os.path.join(os.path.dirname(plc), "backup_visu_" + tag)
    os.makedirs(out, exist_ok=True)
    files = []
    vis_dir = os.path.join(plc, "VISUs")
    if os.path.isdir(vis_dir):
        for fn in os.listdir(vis_dir):
            if fn.lower().endswith(".tcvis"):
                files.append(os.path.join(vis_dir, fn))
    for fn in ("GlobalTextList.TcGTLO", "Visualization Manager.TcVMO"):
        p = os.path.join(plc, fn)
        if os.path.isfile(p):
            files.append(p)
    for fn in os.listdir(plc):
        if fn.lower().endswith(".plcproj"):
            files.append(os.path.join(plc, fn))
    for p in files:
        dst = os.path.join(out, os.path.basename(p) + ".bak_" + tag)
        shutil.copy2(p, dst)
        print("备份", p, "->", dst)
    print("完成，共 %d 个文件，目录：%s" % (len(files), out))


# ----------------------------------------------------------------------------
# 子命令：list
# ----------------------------------------------------------------------------
def cmd_list(args):
    path = args.file
    if not os.path.isfile(path):
        path = find_visu(args.plc_dir or os.path.dirname(os.path.dirname(os.path.abspath(args.file))), args.file)
    s = read_text(path)
    nm, vid = visu_name_and_id(s)
    _, blocks, _ = split_elements(s)
    _, grows = load_gtl(os.path.dirname(os.path.dirname(path)))
    print("画面 %s  Id=%s  元素数=%d" % (nm, vid, len(blocks)))
    print("%-4s %-6s %-16s %-7s %-22s %-30s %-8s %s" % ("idx", "eid", "type", "xywh", "text", "var", "TextId", "stateVar"))
    for i, blk in enumerate(blocks):
        mem = members(blk)
        tn = (meta(blk, "VisualElementTypeName") or "").strip('"')
        eid = meta(blk, "VisualElementId")
        try:
            xywh = "%s,%s,%s,%s" % tuple(mem.get(k, "").strip('"') for k in ("1649127785L", "357335551L", "2422045748L", "2134141914L"))
        except Exception:
            xywh = ""
        txt = mem.get("390574330L", "")
        var = mem.get("2477733581L", "")
        stv = mem.get("1999528970L", "")
        tid = mem.get("823443203L", "").strip('"')
        print("%-4d %-6s %-16s %-7s %-22s %-30s %-8s %s" % (
            i, eid, tn[:16], xywh, unquote(txt)[:22], unquote(var)[:30], tid, unquote(stv)[:30]))


# ----------------------------------------------------------------------------
# 子命令：validate
# ----------------------------------------------------------------------------
def cmd_validate(args):
    plc = os.path.abspath(args.plc_dir)
    errors = []
    warns = []
    gpath = gtl_path_of(plc)
    if not os.path.isfile(gpath):
        print("找不到 GlobalTextList.TcGTLO：", gpath)
        return 2
    gtext, grows = load_gtl(plc)
    for w in check_encoding(gpath):
        warns.append("GlobalTextList.TcGTLO: " + w)
    try:
        ET.parse(gpath)
    except Exception as e:
        errors.append("GlobalTextList.TcGTLO XML 解析失败: %s" % e)

    vis_dir = os.path.join(plc, "VISUs")
    vis_files = [os.path.join(vis_dir, f) for f in sorted(os.listdir(vis_dir)) if f.lower().endswith(".tcvis")] if os.path.isdir(vis_dir) else []
    if not vis_files:
        errors.append("VISUs 目录下没有 .TcVIS")

    # plcproj
    plcproj_txt = ""
    for fn in os.listdir(plc):
        if fn.lower().endswith(".plcproj"):
            plcproj_txt = read_text(os.path.join(plc, fn))
            break

    gen_guids = {}   # visu name -> set(guids)
    for path in vis_files:
        fn = os.path.basename(path)
        s = read_text(path)
        for w in check_encoding(path):
            warns.append("%s: %s" % (fn, w))
        try:
            ET.parse(path)
        except Exception as e:
            errors.append("%s XML 解析失败: %s" % (fn, e))
            continue
        nm, vid = visu_name_and_id(s)
        _, blocks, _ = split_elements(s)
        seen = {"ident": {}, "guid": {}, "eid": {}}
        for i, blk in enumerate(blocks):
            mem = members(blk)
            # TextId 类型与文字表
            if "823443203L" in mem:
                raw = mem["823443203L"].strip()
                if not (raw.startswith('"') and raw.endswith('"')):
                    errors.append("%s 元素#%d: 823443203L(TextId) 不是带引号字符串: %s" % (fn, i, raw))
                else:
                    tid = raw[1:-1]
                    if tid not in grows:
                        errors.append("%s 元素#%d: TextId \"%s\" 不在 GlobalTextList" % (fn, i, tid))
                    else:
                        fmt_elem = mem.get("390574330L", '""')
                        if fmt_elem != grows[tid]:
                            if fmt_elem == '""':
                                # 原工程里有的按钮元素 Text 为空、文字存在文字表里按 TextId 显示，视为正常
                                warns.append("%s 元素#%d: 元素 Text 为空，TextId %s 在文字表=%s（显示以文字表为准）" % (fn, i, tid, grows[tid]))
                            else:
                                errors.append("%s 元素#%d: 元素 Text=%s 与文字表 TextID %s 的 TextDefault=%s 不一致" % (fn, i, fmt_elem, tid, grows[tid]))
            # 唯一性
            for key, field in (("guid", meta(blk, "VisualElementIdentification")),
                               ("ident", meta(blk, "VisualElementIdentifier")),
                               ("eid", meta(blk, "VisualElementId"))):
                if field in seen[key]:
                    errors.append("%s: %s 重号 %s（元素#%d 与 #%d）" % (fn, key, field, seen[key][field], i))
                else:
                    seen[key][field] = i
            # OwningObjectGuid
            own = meta(blk, "VisualElementOwningObjectGuid")
            if own and own != vid:
                errors.append("%s 元素#%d: VisualElementOwningObjectGuid=%s 不等于画面 Id=%s" % (fn, i, own, vid))
        # GeneratedLMMDescriptions GUID
        try:
            a = s.index('<o n="GeneratedLMMDescriptions"')
            b = s.index('<v n="LastUsedIdForIdentifier">', a)
            block = s[a:b]
            gs = set(g.upper() for g in re.findall(r'\{?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}?', block))
            gs = set(g.strip("{}") for g in gs)
            gs.discard(vid.strip("{}").upper())
            gen_guids[nm] = gs
        except ValueError:
            warns.append("%s: 没有生成块 GeneratedLMMDescriptions（若由 XAE 新建可忽略）" % fn)
        # 注册检查
        if plcproj_txt and ("VISUs\\" + fn) not in plcproj_txt and ("VISUs/" + fn) not in plcproj_txt:
            errors.append("%s 未注册进 .plcproj" % fn)
        print("检查画面 %s: %d 个元素" % (nm, len(blocks)))

    names = list(gen_guids.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            common = gen_guids[names[i]] & gen_guids[names[j]]
            if common:
                errors.append("画面 %s 与 %s 的 GeneratedLMMDescriptions 有 %d 个 GUID 重复（会报 Unknown type / GETELEMENTIDARRAY）: %s" % (
                    names[i], names[j], len(common), ", ".join(sorted(common)[:5])))

    vmo = os.path.join(plc, "Visualization Manager.TcVMO")
    if os.path.isfile(vmo):
        vm = read_text(vmo)
        if '<v n="CurrentVisuGlobal">false</v>' in vm:
            warns.append("TcVMO: CurrentVisuGlobal=false（若用 VisuElems.CurrentVisu 跳转需改 true）")
    for w in warns:
        print("警告:", w)
    if errors:
        print("\n发现问题 %d 条：" % len(errors))
        for e in errors:
            print("  [X]", e)
        return 1
    print("\n校验通过：0 个错误。")
    return 0


# ----------------------------------------------------------------------------
# 子命令：add-text
# ----------------------------------------------------------------------------
def cmd_add_text(args):
    plc = os.path.abspath(args.plc_dir)
    _, rows = load_gtl(plc)
    if args.id:
        tid = str(args.id)
        if tid in rows:
            print("错误：TextID %s 已存在" % tid)
            return 1
    else:
        tid = str(next_text_id(rows))
    append_gtl_row(plc, tid, args.text)
    print("已新增文字行 TextID=%s TextDefault=%s" % (tid, args.text))
    print("在元素里把 823443203L 设为 \"%s\"，把 390574330L 设为 \"%s\"（若为显示文字）" % (tid, args.text))
    return 0


# ----------------------------------------------------------------------------
# 子命令：clone-element
# ----------------------------------------------------------------------------
COLOR_MAP = {
    "Green": -16711936, "Red": -65536, "Yellow": -256, "Gray": -8355712,
    "White": -1, "Blue": -16776961,
}


def cmd_clone_element(args):
    plc = os.path.abspath(args.plc_dir)
    tgt_path = find_visu(plc, args.visu)
    src_path = find_visu(plc, args.from_visu)
    tgt_s = read_text(tgt_path)
    src_s = read_text(src_path)
    tgt_nm, tgt_vid = visu_name_and_id(tgt_s)
    _, src_blocks, _ = split_elements(src_s)
    if not (0 <= args.from_index < len(src_blocks)):
        print("错误：--from-index 越界（源画面共 %d 个元素）" % len(src_blocks))
        return 1
    blk = src_blocks[args.from_index]

    # 先做参数和模板成员检查，避免改写到一半留下半成品（如已写入文字表）
    if args.fill and args.fill not in COLOR_MAP:
        print("错误：--fill 只支持", ", ".join(COLOR_MAP))
        return 1
    if args.alarm and args.alarm not in COLOR_MAP:
        print("错误：--alarm 只支持", ", ".join(COLOR_MAP))
        return 1
    if args.fill and ('<v n="Id">2812299069L</v>' not in blk):
        print("错误：模板元素里没有普通填充色成员 2812299069L")
        return 1
    if args.alarm and ('<v n="Id">493260384L</v>' not in blk or '<v n="Id">135947015L</v>' not in blk):
        print("错误：模板元素里没有报警色成员 493260384L/135947015L")
        return 1
    if args.button_var and '<a n="ConfiguredComplexInputs" et="ComplexInput" />' in blk:
        print("错误：模板元素的 ConfiguredComplexInputs 是空的（没有 Tap/Toggle 输入配置），请换一个已有输入配置的按钮模板。")
        return 1

    # 文字：--text 暂存，等所有校验通过后再写入文字表（避免失败留下垃圾行）
    _, grows = load_gtl(plc)
    pending_text_row = None
    if args.text is not None:
        tid = str(args.text_id) if args.text_id else str(next_text_id(grows))
        if tid in grows:
            print("错误：TextID %s 已存在" % tid)
            return 1
        pending_text_row = (tid, args.text)
        blk = set_member(blk, "823443203L", '"' + tid + '"')
        blk = set_member(blk, "390574330L", '"' + args.text.replace('"', "&quot;") + '"')
    elif args.text_id:
        if str(args.text_id) not in grows:
            print("错误：TextID %s 不在文字表中" % args.text_id)
            return 1
        blk = set_member(blk, "823443203L", '"' + str(args.text_id) + '"')

    # 变量类替换
    if args.var:
        blk = set_member(blk, "2477733581L", '"' + args.var + '"')
    if args.state_var:
        blk = set_member(blk, "1999528970L", '"' + args.state_var + '"')
    if args.button_var:
        if '<a n="ConfiguredComplexInputs" et="ComplexInput" />' in blk:
            print("错误：模板元素的 ConfiguredComplexInputs 是空的（没有 Tap/Toggle 输入配置），请换一个已有输入配置的按钮模板。")
            return 1
        blk = set_member(blk, "1647042231L", '"' + args.button_var + '"')
        # ConfiguredComplexInputs 里的变量成员
        blk, n = re.subn(r'(<a n="ConfiguredComplexInputs".*?<v n="Id">1186196937L</v>\s*<v n="Value">)("[^"]*")(</v>)',
                         lambda m: m.group(1) + '"' + args.button_var + '"' + m.group(3), blk, count=1, flags=re.S)
        if n != 1:
            print("错误：模板里没找到 ConfiguredComplexInputs 的 1186196937L 变量")
            return 1

    # 颜色快捷参数：--fill / --alarm（名字已在校验段检查过）
    if args.fill:
        blk = set_named_color(blk, "2812299069L", COLOR_MAP[args.fill], args.fill)
    if args.alarm:
        blk = set_named_color(blk, "493260384L", COLOR_MAP[args.alarm], args.alarm)
        blk = set_named_color(blk, "135947015L", COLOR_MAP[args.alarm], args.alarm)

    # 原始成员覆盖：--set 390574330L="值" （字符串请自带双引号，注意 shell 转义）
    for kv in (args.set or []):
        if "=" not in kv:
            print("错误：--set 格式为 ID=VALUE，例如 390574330L=\"%s\"（字符串要带引号）")
            return 1
        mid, raw = kv.split("=", 1)
        blk = set_member(blk, mid, raw)

    # 坐标与中心点
    if args.x is not None:
        x, y, w, h = args.x, args.y, args.w, args.h
        if None in (x, y, w, h):
            print("错误：--x/--y/--w/--h 要么全给，要么全不给（不给则沿用模板位置）")
            return 1
        blk = set_member(blk, "1649127785L", str(x))
        blk = set_member(blk, "357335551L", str(y))
        blk = set_member(blk, "2422045748L", str(w))
        blk = set_member(blk, "2134141914L", str(h))
        if "550940142L" in members(blk):
            blk = set_member(blk, "550940142L", str(x + w // 2))
        if "1473355128L" in members(blk):
            blk = set_member(blk, "1473355128L", str(y + h // 2))

    # 新元素标识
    head, tgt_blocks, tail = split_elements(tgt_s)
    max_ident = 0
    max_eid = 0
    for b in tgt_blocks:
        ident = meta(b, "VisualElementIdentifier") or ""
        m = re.search(r"GenElemInst_(\d+)", ident)
        if m:
            max_ident = max(max_ident, int(m.group(1)))
        eid = meta(b, "VisualElementId") or "0"
        try:
            max_eid = max(max_eid, int(eid))
        except ValueError:
            pass
    new_ident = "\"GenElemInst_%d\"" % (max_ident + 1)
    new_eid = str(max_eid + 1)
    blk = set_meta(blk, "VisualElementIdentification", "{" + str(uuid.uuid4()).upper() + "}")
    blk = set_meta(blk, "VisualElementIdentifier", new_ident)
    blk = set_meta(blk, "VisualElementId", new_eid)
    blk = set_meta(blk, "VisualElementOwningObjectGuid", tgt_vid)
    # 若模板来自另一画面，统一把旧画面 GUID 也替换成目标画面 GUID（部分成员里可能带 OwningObjectGuid）
    src_nm, src_vid = visu_name_and_id(src_s)
    if src_vid != tgt_vid:
        blk = blk.replace(src_vid, tgt_vid)

    if args.after_index is not None:
        idx = args.after_index + 1
        if not (0 <= idx <= len(tgt_blocks)):
            print("错误：--after-index 越界")
            return 1
        tgt_blocks.insert(idx, blk)
    else:
        tgt_blocks.append(blk)
    # 所有校验和修改都完成后，才真正写文字表与目标画面文件
    if pending_text_row:
        append_gtl_row(plc, pending_text_row[0], pending_text_row[1])
        print("  新增文字 TextID=%s: %s" % pending_text_row)
    write_text(tgt_path, join_elements(head, tgt_blocks, tail))
    print("已向 %s 复制元素（来自 %s[%d]），新标识 %s / Id=%s / 建议位置更新完成。"
          % (os.path.basename(tgt_path), os.path.basename(src_path), args.from_index, new_ident, new_eid))
    print("请运行 validate 校验，再按 xae-reload-and-build.md 重载 XAE 并编译。")
    return 0


# ----------------------------------------------------------------------------
# 入口
# ----------------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="TwinCAT 3 TcVIS 可视化画面工具（安全改 XML）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("backup", help="备份画面/文字表/VMO/plcproj")
    p.add_argument("--plc-dir", required=True)
    p.add_argument("--tag", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_backup)

    p = sub.add_parser("list", help="列出画面元素")
    p.add_argument("--file", required=True, help=".TcVIS 文件路径（或配合 --plc-dir 传画面名）")
    p.add_argument("--plc-dir", default=None)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("validate", help="校验 PLC 工程里的所有画面")
    p.add_argument("--plc-dir", required=True)
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("add-text", help="向 GlobalTextList 追加一条文字，自动分配 TextID")
    p.add_argument("--plc-dir", required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--id", default=None, help="手动指定 TextID（默认自动取未用号段）")
    p.set_defaults(func=cmd_add_text)

    p = sub.add_parser("clone-element", help="从模板画面复制一个元素到目标画面")
    p.add_argument("--plc-dir", required=True)
    p.add_argument("--visu", required=True, help="目标画面文件名或画面 Name，如 MainVisu")
    p.add_argument("--from-visu", required=True, help="模板所在画面，如 Visualization")
    p.add_argument("--from-index", type=int, required=True, help="模板元素下标（用 list 子命令查看）")
    p.add_argument("--x", type=int); p.add_argument("--y", type=int)
    p.add_argument("--w", type=int); p.add_argument("--h", type=int)
    p.add_argument("--text", default=None, help="新文字/格式（会自动新建文字表行）")
    p.add_argument("--text-id", default=None, help="沿用/指定已有文字表 ID")
    p.add_argument("--var", default=None, help="设 2477733581L 显示变量")
    p.add_argument("--state-var", default=None, help="设 1999528970L 状态变量（灯色/报警色切换）")
    p.add_argument("--button-var", default=None, help="设按钮变量（同时写 1186196937L 与 1647042231L）")
    p.add_argument("--fill", default=None, help="普通填充色名 Green/Red/Yellow/Gray/White/Blue")
    p.add_argument("--alarm", default=None, help="报警色名（状态变量 TRUE 时）")
    p.add_argument("--set", action="append", default=[], help="原始成员覆盖 ID=VALUE（字符串含引号）")
    p.add_argument("--after-index", type=int, default=None, help="插到该下标元素之后（默认追加到末尾）")
    p.set_defaults(func=cmd_clone_element)

    args = ap.parse_args()
    try:
        rc = args.func(args)
    except Exception as e:
        print("错误：", e)
        rc = 1
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
