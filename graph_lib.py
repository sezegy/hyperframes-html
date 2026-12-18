# -*- coding: utf-8 -*-
"""
本地图库统一接口（图形框架）。

get_graph(模型名) -> SVG 源码字符串
  1. 先查 graph-library/模型名.svg，命中直接返回；
  2. 查不到 -> 调 AI 兜底（当前为占位接口，后续接入大模型）；
  3. AI 画完 -> 自动存入 graph-library/ 供后续教材复用。

也提供 get_graph_json(模型名) 读配套的 .json 学科事实参数。
"""
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import difflib


GRAPH_LIB = Path(__file__).parent / "graph-library"
REQUESTS = GRAPH_LIB / "_requests"
ALIASES = GRAPH_LIB / "aliases.json"


def _load_aliases():
    if not ALIASES.exists():
        return {}
    try:
        return json.loads(ALIASES.read_text(encoding="utf-8"))
    except Exception:
        return {}


def resolve_graph(name):
    """
    把教材里的叫法解析成图库文件（按可信度：精确 > 别名 > 子串 > 相似度）。
    避免同一张图因为换了说法就被当成"图库没有"而重复画。
    """
    if not name:
        return None
    name = str(name).strip()
    if (GRAPH_LIB / f"{name}.svg").exists():
        return name

    aliases = _load_aliases()
    if name in aliases:
        target = aliases[name]
        if (GRAPH_LIB / f"{target}.svg").exists():
            return target
    hits = [a for a in aliases if a and a in name and (GRAPH_LIB / f"{aliases[a]}.svg").exists()]
    if hits:
        return aliases[max(hits, key=len)]

    stems = [p.stem for p in GRAPH_LIB.glob("*.svg")]
    # 子串：图库名包含教材叫法，或反过来
    subs = [s for s in stems if name in s or s in name]
    if subs:
        return max(subs, key=len)
    # 近似：只认唯一的最高分，防止张冠李戴
    scored = sorted(((difflib.SequenceMatcher(None, name, s).ratio(), s) for s in stems), reverse=True)
    if scored and scored[0][0] >= 0.72 and (len(scored) == 1 or scored[1][0] < scored[0][0] - 0.05):
        return scored[0][1]
    return None


SVG_PROMPT = """你是教材插画师。请为知识点「{name}」画一张教学用的 SVG 结构图。

硬性要求：
1. 只输出一个完整的 <svg> ... </svg>，不要任何解释、不要 markdown 代码块。
2. 必须带 viewBox，建议 0 0 900 700。
3. 中文标注（font-family 用 "微软雅黑"）。
4. 浅色教学配色，禁止大面积深色块：
   - 填充只用：#EAF2FF / #DCE8FF / #B5CCF3 / #FFFFFF / #FFF4E0
   - 线条与描边用：#5B8DD9 / #8FA8DC / #E5A22E
   - 深色 #1A2740 只能用于文字和细线条，不能用来铺大块背景。
5. 结构要符合教材常识，位置关系正确（剖面要对称、部件要贴合）。
6. 不要 <script>、不要外部图片、不要外部字体。
7. 关键部件加 class="draw"（描线动画用）或 class="node"（弹入动画用）。
"""


def _clean_svg(text):
    """从模型输出里提取并校验 SVG。"""
    m = re.search(r"<svg[\s\S]*?</svg>", text, re.IGNORECASE)
    if not m:
        return None
    svg = m.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    # 清掉模型误写的占位符字体
    svg = re.sub(r"\{\{[A-Za-z0-9_]+\}\}", "微软雅黑", svg)
    svg = svg.replace("微软雅黑, PingFang SC", "微软雅黑")
    if "viewBox" not in svg or len(svg) > 200_000:
        return None
    return svg


def codex_backend(name, hint=""):
    """AI 兜底：调用本机 Codex CLI 生成 SVG（不额外要 API key）。"""
    prompt = SVG_PROMPT.format(name=name)
    if hint:
        prompt += "\n补充教材内容：\n" + hint[:1500]
    tmp_out = Path(tempfile.mkstemp(suffix=".txt")[1])
    try:
        model = os.environ.get("AI_MODEL", "auto/deepseek-v4.1-flash-1214-free")
        cmd = [
            "codex", "exec",
            "--model", model,
            "--sandbox", "read-only",
            "--skip-git-repo-check",
            "-o", str(tmp_out),
            prompt,
        ]
        subprocess.run(cmd, capture_output=True, timeout=240,
                       cwd=str(Path(__file__).parent))
        if not tmp_out.exists():
            return None
        return _clean_svg(tmp_out.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None
    finally:
        try:
            tmp_out.unlink()
        except OSError:
            pass


def identify_subject(text):
    """让模型判断这段教材该配什么结构图，返回短模型名；不需要图则返回 None。"""
    prompt = (
        "判断下面教材内容是否需要一张‘实物/结构示意图’来帮助理解。\n"
        "如果需要，只输出一个中文模型名（6 字以内，例如：CPU结构、内存条结构、磁盘结构）；"
        "如果纯概念不需要图，只输出：无。\n\n教材：\n" + text[:1200]
    )
    tmp_out = Path(tempfile.mkstemp(suffix=".txt")[1])
    try:
        model = os.environ.get("AI_MODEL", "auto/deepseek-v4.1-flash-1214-free")
        subprocess.run(
            ["codex", "exec", "--model", model, "--sandbox", "read-only", "--skip-git-repo-check",
             "-o", str(tmp_out), prompt],
            capture_output=True, timeout=150, cwd=str(Path(__file__).parent),
        )
        if not tmp_out.exists():
            return None
        name = tmp_out.read_text(encoding="utf-8", errors="replace").strip()
        name = re.sub(r"[`\"'。.\s]", "", name)
        if not name or name == "无" or len(name) > 12:
            return None
        return name
    except Exception:
        return None
    finally:
        try:
            tmp_out.unlink()
        except OSError:
            pass


def get_graph(name, ai_backend=None, use_codex=False, hint=""):
    """
    返回 (svg, 来源)，来源为 "图库" 或 "AI"。
    图库没有且无 ai_backend 时返回 (None, None)。
    """
    if not name:
        return None, None

    name = resolve_graph(name) or name
    svg_path = GRAPH_LIB / f"{name}.svg"
    if svg_path.exists():
        return svg_path.read_text(encoding="utf-8"), f"图库:{name}"

    # AI 兜底（暂未接入）
    backend = ai_backend or (codex_backend if use_codex else None)
    if backend is not None:
        svg = backend(name, hint) if backend is codex_backend else backend(name)
        if svg:
            save_graph(name, svg)
            return svg, "AI"

    # 记录缺口，方便以后人工补图
    REQUESTS.mkdir(parents=True, exist_ok=True)
    (REQUESTS / f"{name}.txt").write_text(hint or "（无补充内容）", encoding="utf-8")

    return None, None


def save_graph(name, svg):
    """把 AI 画的图写入图库，供后续复用。"""
    GRAPH_LIB.mkdir(exist_ok=True)
    (GRAPH_LIB / f"{name}.svg").write_text(svg, encoding="utf-8")
    meta = GRAPH_LIB / f"{name}.json"
    if not meta.exists():
        meta.write_text(json.dumps({
            "模型名": name,
            "视图": "自动",
            "学科事实": {},
            "来源": "AI生成（Codex CLI）",
        }, ensure_ascii=False, indent=2), encoding="utf-8")


def get_graph_json(name):
    """读配套的学科事实参数 JSON，没有则返回空 dict。"""
    p = GRAPH_LIB / f"{name}.json"
    if p.exists():
        import json
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def list_graphs():
    """列出图库中已有的模型名（去 .svg 后缀）。"""
    if not GRAPH_LIB.exists():
        return []
    return sorted(p.stem for p in GRAPH_LIB.glob("*.svg"))
