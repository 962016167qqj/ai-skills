# -*- coding: utf-8 -*-
"""
TwinCAT XAE 读写公共函数。

背景：TwinCAT 3 的 PLC 工程是纯文本 XML（.TcPOU / .TcDUT / .TcGVL / .plcproj），
      ST 源码就在 <![CDATA[...]]> 里；设备/轴/任务/映射在 .tsproj 里。
      所以「读」主要是解析文件，COM 用于挂接运行实例与开合工程。
"""
import glob
import os
import sys
from xml.etree import ElementTree as ET

# 常见的 XAE/VS DTE ProgID，按版本从新到旧
PROGIDS = (
    "TcXaeShell.DTE.17.0",
    "TcXaeShell.DTE.15.0",
    "VisualStudio.DTE.17.0",
    "VisualStudio.DTE.15.0",
)


def force_utf8():
    """Windows 控制台默认 cp936，统一成 utf-8 避免中文乱码。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def attach(progid=None):
    """
    挂接到**正在运行**的 XAE 实例（通过 ROT），不会新开一个窗口。
    返回 DTE 对象。若实例未启动或权限级别不同会抛异常。
    """
    import win32com.client as wc

    cands = [progid] if progid else list(PROGIDS)
    err = None
    for p in cands:
        try:
            return wc.GetObject(Class=p)
        except Exception as e:            # noqa: BLE001
            err = e
    raise RuntimeError(
        "无法挂接运行中的 TwinCAT XAE。检查：① XAE 是否已打开；"
        "② 本进程与 XAE 是否同一权限级别（XAE 以管理员运行时，本进程也要管理员）。"
        f"底层错误：{err}"
    )


def sysmanager(dte):
    """取 ITcSysManager（实际可能是 ITcSysManager15）。"""
    return dte.Solution.Projects.Item(1).Object


def lookup(sm, path):
    """按路径取树项，例如 'TIPC^MyPlc^MyPlc Project'。"""
    return sm.LookupTreeItem(path)


def load_root(path):
    """解析 TcPOU/TcDUT/TcGVL，去掉命名空间。"""
    root = ET.parse(path).getroot()
    for e in root.iter():
        if "}" in e.tag:
            e.tag = e.tag.split("}", 1)[1]
    return root


def read_text(path):
    """读工程文件。TwinCAT 文件带 UTF-8 BOM，用 utf-8-sig 去掉。"""
    with open(path, "rb") as f:
        return f.read().decode("utf-8-sig")


def write_text(path, text):
    """写回并把 BOM 加回去（TwinCAT 生成的 XML 都有 BOM）。"""
    with open(path, "wb") as f:
        f.write(b"\xef\xbb\xbf" + text.encode("utf-8"))


def first_text(root, tag):
    for e in root.iter(tag):
        return e.text or ""
    return ""


def code_lines(text):
    """
    只保留「非空、非 // 注释」的行，首尾去空白。
    用途：插入注释前后，比对代码是否被改动过。
    """
    keep = []
    for ln in text.split("\n"):
        s = ln.strip()
        if s and not s.startswith("//"):
            keep.append(s)
    return keep


def find_plc_dir(proj_root):
    """在工程根目录下找含 *.plcproj 的 PLC 工程目录。"""
    hits = glob.glob(os.path.join(proj_root, "*", "*.plcproj"))
    if not hits:
        hits = glob.glob(os.path.join(proj_root, "*.plcproj"))
    return os.path.dirname(hits[0]) if hits else None


def find_tsproj(proj_root):
    """找 .tsproj（TwinCAT 系统配置）。"""
    hits = glob.glob(os.path.join(proj_root, "*.tsproj"))
    return hits[0] if hits else None


def rung_starts(values):
    """
    在一串 (key, text) 里找出每个 rung 的起点索引。
    判据：<v n="Comment"> 后面紧跟 <v n="Title"> —— 这是「网络标题」的位置；
    跟在 SymbolComment 前的那种 Comment 是「元件注释」，不是网络标题。
    """
    return [
        i for i in range(len(values) - 1)
        if values[i][0] == "Comment" and values[i + 1][0] == "Title"
    ]


def strip_quotes(s):
    """NWL 里的文本值带首尾双引号，去掉。"""
    return (s or "").strip().strip('"')
