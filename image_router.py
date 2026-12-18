# -*- coding: utf-8 -*-
"""
图源路由：决定一个知识点该用「画」还是「找」。

分级（可信度从高到低）：
  T0 教材原图   —— 由导入管线抽取，source="教材原图"
  T1 代码画图   —— graph_library（结构/流程/分层/状态机/坐标图），图库优先、AI 兜底
  T2 检索真图   —— images/*/index.json 里带 许可 的真实图片（解剖、显微、实景照片）
  T3 AI 生图    —— 仅封面/氛围，禁止用于解剖等需要精确的内容
  T4 降级       —— 找不到合格图就用表格/文字，并在图注写「示意，非精确图示」

本模块负责 T2 的本地命中：给知识点文字，返回带出处与许可的图片条目。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "images"


def load_index():
    """汇总 images/*/index.json → [ {src, source, license, url, title, aliases} ]"""
    out = []
    if not IMAGES.exists():
        return out
    for idx in IMAGES.glob("*/index.json"):
        try:
            data = json.loads(idx.read_text(encoding="utf-8"))
        except Exception:
            continue
        for rel, meta in data.items():
            item = dict(meta)
            item["src"] = rel
            item.setdefault("aliases", [])
            out.append(item)
    return out


def _tokens(s):
    return [t.lower() for t in re.findall(r"[A-Za-z]{3,}", s or "")]


def route(text, limit=2):
    """按知识点文字命中本地真图；无命中返回空列表（调用方继续用 SVG 或降级）。"""
    text = text or ""
    low = text.lower()
    scored = []
    for item in load_index():
        score = 0
        for alias in item.get("aliases", []):
            if alias and alias.lower() in low:
                score += 10
        hits = [t for t in _tokens(item.get("title", "")) if t in low]
        score += 2 * len(hits)
        if score:
            scored.append((score, item))
    scored.sort(key=lambda x: -x[0])
    picked, seen = [], set()
    for score, item in scored:
        if item["src"] in seen:
            continue
        seen.add(item["src"])
        picked.append({
            "type": "image",
            "src": item["src"],
            "caption": item.get("caption") or item.get("title") or "",
            "source": item.get("source", ""),
            "license": item.get("license", ""),
            "url": item.get("url", ""),
        })
        if len(picked) >= limit:
            break
    return picked


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "心脏的结构 心血管循环"
    for it in route(q):
        print(it)
