# -*- coding: utf-8 -*-
"""
新增一个 POU/DUT/GVL 到 PLC 工程，并注册进 .plcproj。

原理：TwinCAT 3 的 PLC 对象就是一个 XML 文件；XAE 是否显示它，
      取决于 .plcproj 里有没有对应的 <Compile Include="...">。
      所以「加对象」= 写文件 + 注册一行。

源文件格式（--src）：用一个文本文件，两段之间用 <<<IMPL>>> 分隔：
    <<<DECL>>>
    FUNCTION_BLOCK FB_Xxx
    VAR_INPUT
    ...
    END_VAR
    <<<IMPL>>>
    // 实现代码
    ...
    （DUT / GVL 没有实现部分，<<<IMPL>>> 后面留空即可）

用法：
    python tc_pou_add.py --plc-dir "D:\\proj\\MyPlc" --name FB_Xxx --src src.txt
    python tc_pou_add.py ... --ext .TcDUT --no-register
"""
import argparse
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tc_common as tc  # noqa: E402

# 各扩展名对应的 XML 根元素标签（标签名写错 XAE 会打不开该对象）
# 已对照真实工程文件核实：TcPOU -> POU，TcDUT -> DUT，TcGVL -> GVL
ROOT_TAG = {".TcPOU": "POU", ".TcDUT": "DUT", ".TcGVL": "GVL"}
# 各扩展名在 plcproj 里的 Include 子目录（默认都在 POUs）
SUBDIR = {".TcPOU": "POUs", ".TcDUT": "DUTs", ".TcGVL": "GVLs"}


def build_xml(ext, name, decl, impl):
    guid = "{" + str(uuid.uuid4()) + "}"
    tag = ROOT_TAG[ext]
    parts = ['<?xml version="1.0" encoding="utf-8"?>',
             '<TcPlcObject Version="1.1.0.1" ProductVersion="3.1.4024.14">',
             f'  <{tag} Name="{name}" Id="{guid}">',
             "    <Declaration><![CDATA[" + decl + "]]></Declaration>"]
    if impl.strip():
        parts += ["    <Implementation>",
                  "      <ST><![CDATA[" + impl + "]]></ST>",
                  "    </Implementation>"]
    parts += [f"  </{tag}>", "</TcPlcObject>", ""]
    xm = "\r\n".join(parts)
    return xm, guid


def main():
    tc.force_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--plc-dir", required=True)
    ap.add_argument("--name", required=True, help="对象名，例如 FB_MD520")
    ap.add_argument("--src", required=True, help="源码文本文件")
    ap.add_argument("--ext", default=".TcPOU",
                    choices=[".TcPOU", ".TcDUT", ".TcGVL"])
    ap.add_argument("--no-register", action="store_true")
    a = ap.parse_args()

    path_src = a.src
    if not os.path.exists(path_src):
        sys.exit(f"找不到源码文件 {path_src}")
    raw = open(path_src, "r", encoding="utf-8").read()

    if "<<<IMPL>>>" in raw:
        decl, impl = raw.split("<<<IMPL>>>", 1)
    else:
        decl, impl = raw, ""
    decl = decl.replace("<<<DECL>>>", "").strip("\n")
    impl = impl.strip("\n")
    decl = decl.replace("\r\n", "\n").replace("\n", "\r\n")
    impl = impl.replace("\r\n", "\n").replace("\n", "\r\n")

    if "]]>" in decl or "]]>" in impl:
        sys.exit("内容里含 ]]>，会破坏 CDATA，请改写")

    xm, guid = build_xml(a.ext, a.name, decl, impl)
    out_dir = os.path.join(a.plc_dir, SUBDIR[a.ext])
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, a.name + a.ext)
    with open(out_path, "wb") as f:
        f.write(b"\xef\xbb\xbf" + xm.encode("utf-8"))
    print(f"已写 {out_path}")
    print(f"   Id={guid}  声明 {decl.count(chr(13)) + 1} 行 / 实现 {impl.count(chr(13)) + 1} 行")

    if a.no_register:
        print("--no-register：未注册进 plcproj")
        return

    projs = [p for p in os.listdir(a.plc_dir) if p.lower().endswith(".plcproj")]
    if not projs:
        sys.exit("PLC 目录下找不到 .plcproj")
    proj = os.path.join(a.plc_dir, projs[0])
    txt = tc.read_text(proj)
    rel = f'{SUBDIR[a.ext]}\\{a.name}{a.ext}'
    if f'Include="{rel}"' in txt:
        print("plcproj 里已存在，跳过注册")
        return

    # 插到「同一子目录内」按名字排序的下一个 Compile 之前，保持清单有序。
    # 注意必须只跟同目录的条目比较——plcproj 里 DUTs / GVLs / POUs 各组是连续排布的，
    # 拿全表按文件名找锚点会把 POU 插到 DUT 区去（功能不受影响，但看着乱）。
    folder = SUBDIR[a.ext]
    entries = [e for e in re.findall(r'<Compile Include="([^"]+)"', txt)
               if e.lower().startswith(folder.lower() + "\\")]
    anchor = None
    for e in entries:
        if os.path.basename(e).lower() > (a.name + a.ext).lower():
            anchor = f'    <Compile Include="{e}">'
            break
    block = (f'    <Compile Include="{rel}">\r\n'
             f'      <SubType>Code</SubType>\r\n'
             + ('      <LinkAlways>true</LinkAlways>\r\n' if a.ext == ".TcGVL" else '')
             + f'    </Compile>\r\n')
    if anchor and anchor in txt:
        txt = txt.replace(anchor, block + anchor, 1)
        where = f"插在 {anchor.strip()} 之前"
    elif entries:
        # 没有更大的名字 → 接在本组最后一个条目之后
        last = entries[-1]
        idx = txt.find(f'<Compile Include="{last}">')
        end = txt.find("</Compile>", idx) + len("</Compile>")
        while end < len(txt) and txt[end] in "\r\n":
            end += 1
        txt = txt[:end] + block + txt[end:]
        where = f"接在 {last} 之后"
    else:
        txt = txt.rstrip("\r\n") + "\r\n" + block
        where = "本组为空，追加到末尾"
    tc.write_text(proj, txt)
    print(f"已注册到 {os.path.basename(proj)}（{where}）")


if __name__ == "__main__":
    main()
