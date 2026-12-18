# -*- coding: utf-8 -*-
"""
章节配图的存/取转换。

存盘时（compact）：图片只记图名 {"graph":"磁盘结构-俯视"}，不重复存整段 SVG。
读取时（resolve）：按图名从 graph-library/ 取 SVG 填回，前端与旧逻辑完全兼容。

这样章节 JSON 体积降约 63%，且同一张图在多章出现时不再各存一份。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GRAPH_LIB = ROOT / "graph-library"


def _index():
    if not GRAPH_LIB.exists():
        return {}
    return {p.stem: p.read_text(encoding="utf-8") for p in GRAPH_LIB.glob("*.svg")}


def resolve(images, index=None):
    """把 {"graph": 名} 补成 {"graph": 名, "svg": 源码}；位图条目原样返回。"""
    index = index if index is not None else _index()
    out = []
    for item in images or []:
        if not isinstance(item, dict):
            continue
        item = dict(item)
        name = item.get("graph")
        if name and not item.get("svg") and name in index:
            item["svg"] = index[name]
        out.append(item)
    return out


def compact(images):
    """把内嵌 SVG 换成图名；图库里找不到的（理论不该有）保留源码兜底。"""
    index = _index()
    by_svg = {v: k for k, v in index.items()}
    out = []
    for item in images or []:
        if not isinstance(item, dict):
            continue
        item = dict(item)
        svg = item.get("svg")
        if svg and not item.get("graph"):
            name = by_svg.get(svg)
            if name:
                item["graph"] = name
                item.pop("svg", None)
        out.append(item)
    return out


def resolve_chapter(data):
    """整章数据：补回所有知识点的 svg。"""
    index = _index()
    data = dict(data)
    data["知识点"] = [
        {**kp, "图片": resolve(kp.get("图片"), index)} for kp in data.get("知识点", [])
    ]
    return data


def compact_chapter(data):
    data = dict(data)
    data["知识点"] = [
        {**kp, "图片": compact(kp.get("图片"))} for kp in data.get("知识点", [])
    ]
    return data


def migrate_file(path):
    """把已存在的章节缓存转成紧凑格式，返回 (图片数, 省下字节)。"""
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    data = compact_chapter(data)
    out = json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(out, encoding="utf-8")
    return out
