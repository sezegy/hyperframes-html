# -*- coding: utf-8 -*-
"""
本地开发服务：静态文件 + AI 按需生成 + AI 问答。

用法：python work/proto/server.py  [端口，默认 8000]
然后浏览器打开 http://localhost:8000

接口：
  GET  /api/course            课程结构（来自 course_model.py）
  GET  /api/chapter/<id>      已生成章节内容（无则 404）
  POST /api/generate {"id":"ch2"}   真实调用 AI 生成该章并缓存
  POST /api/ask      {"question":"...", "chapter":"ch2"}  AI 问答（带章节上下文）
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]      # 项目根
PROTO = Path(__file__).resolve().parent
DATA = PROTO / "data"
DATA.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))

from course_model import load_course, build_dependency_graph  # noqa: E402
from chapter_media import compact_chapter, resolve_chapter  # noqa: E402

MODEL = os.environ.get("AI_MODEL", "auto/deepseek-v4.1-flash-1214-free")

# ---- 课程注册表：一个服务同一时间只服务一门课，用 --course 切换 ----
COURSES = {
    "os":    {"file": ROOT / "work/教材/course.json", "data": PROTO / "data", "out": "教学站.html"},
    "ocean": {"file": ROOT / "work/海洋/course.json", "data": ROOT / "work/海洋/data", "out": "海洋教学站.html"},
    "med":   {"file": ROOT / "work/医学/course.json", "data": ROOT / "work/医学/data", "out": "医学教学站.html"},
}
_active_course = os.environ.get("COURSE_ID", "os")


def _course_path():
    return COURSES.get(_active_course, COURSES["os"])["file"]


def _data_dir():
    d = COURSES.get(_active_course, COURSES["os"])["data"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def _codex(prompt, timeout=240):
    """调用本机 Codex CLI，返回最终输出文本。失败返回 None。"""
    tmp = Path(tempfile.mkstemp(suffix=".txt")[1])
    try:
        subprocess.run(
            ["codex", "exec", "--model", MODEL, "--sandbox", "read-only",
             "--skip-git-repo-check", "-o", str(tmp), prompt],
            capture_output=True, timeout=timeout, cwd=str(ROOT),
        )
        if not tmp.exists():
            return None
        return tmp.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _parse_json(text):
    """从模型输出提取 JSON（容忍 ```json 围栏）。"""
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _list_graph_names():
    """返回图库中可复用的 SVG 模型名列表（不含 .svg 后缀）。"""
    return sorted(p.stem for p in (ROOT / "graph-library").glob("*.svg"))


def generate_chapter(ch_id):
    """真实 AI 生成一章：知识点 + 讲解 + 图形名 + 每点 3 问答。"""
    course = load_course(_course_path())
    ch = next((c for c in course["章节"] if c["id"] == ch_id), None)
    if not ch:
        return None, "章不存在"

    deps = ""
    if ch.get("前置"):
        pre = [c2["标题"] for c2 in course["章节"] if c2["id"] in ch["前置"]]
        deps = "\n前置章节（内容已学，不要重复讲）：" + "、".join(pre)

    graph_names = "、".join(_list_graph_names())
    prompt = f"""你是教材作者。请为课程《{course["课程标题"]}》的第「{ch["标题"]}」章生成教学内容。
章简介：{ch.get("简介","")}
本章学习目标：{"；".join(ch.get("学习目标",[]))}
本章重点：{"；".join(ch.get("重点",[]))}{deps}
可配图模型库：{graph_names}

要求：
1. 只输出一个 JSON 对象，不要解释、不要 markdown 围栏。
2. JSON 格式：
{{
  "id": "{ch_id}",
  "标题": "…",
  "知识点": [
    {{
      "标题": "…",
      "讲解": "一句话点题，图片为主文字为辅，术语加【】标注（如【磁道】）",
      "图片": [
        {{"说明": "图注文字", "主题": "可配图模型库中的结构名"}}
      ],
      "问答": [ {{"问":"…","答":"…"}}, {{"问":"…","答":"…"}}, {{"问":"…","答":"…"}} ]
    }}
  ]
}}
3. 知识点 1~3 个；每个知识点问答必须恰好 3 个；每个知识点「图片」1~3 张，
   其中「主题」只能从「可配图模型库」里选（没有合适的图就留空数组 []），
   不要直接输出 SVG，只输出图的「说明」和「主题」。
4. 讲解要符合教材常识，准确第一；讲解要简短，图片能说明的部分不要重复文字。
"""
    raw = _codex(prompt)
    data = _parse_json(raw)
    if not data or not data.get("知识点"):
        return None, "AI 输出无法解析为章节 JSON"

    # 配图：先按 AI 给的图「主题」查图库；未匹配则用关键词规则兜底
    sys.path.insert(0, str(ROOT))
    from graph_lib import get_graph
    from image_router import route as route_image

    for kp in data["知识点"]:
        title = kp.get("标题") or ""
        text = title + (kp.get("讲解") or "")
        images = kp.get("图片") or []
        if not isinstance(images, list):
            images = []

        result = []
        for item in images:
            if not isinstance(item, dict):
                continue
            subject = str(item.get("主题") or "").strip()
            svg, _src = get_graph(subject, use_codex=False) if subject else (None, None)
            if svg:
                result.append({"svg": svg, "caption": item.get("说明") or subject})

        # 关键词兜底：AI 未给出可匹配的图时，仍按章节常识补一张
        if not result:
            fallback = None
            if ch_id == "ch1":
                # 进程章：状态机为主；PCB 字段无图
                fallback = "状态机" if ("PCB" not in title and "控制块" not in title) else None
            elif ch_id == "ch2":
                # 磁盘章：按知识点关键词细分，避免整章共用同一张图
                if "寻道" in text:
                    fallback = "磁盘寻道"
                elif "读写" in text or "编址" in text:
                    fallback = "磁盘读写放大"
                elif "磁道" in text or "扇区" in text:
                    fallback = "磁盘结构-俯视"
                elif "磁头臂" in text or "磁头" in text or "盘片" in text or "主轴" in text:
                    fallback = "磁盘结构-侧视"
            if fallback:
                svg, _src = get_graph(fallback, use_codex=False)
                if svg:
                    result.append({"svg": svg, "caption": title})

        # 真图检索（T2）：本地已收录的、带许可的真实图片（解剖 / 显微 / 实景）
        for item in route_image(text, limit=1 if result else 2):
            result.append(item)

        kp["图片"] = result

    out = _data_dir() / f"{ch_id}.json"
    # 存盘只留图名（体积小），返回给前端时再补回 SVG
    compact = compact_chapter(data)
    out.write_text(json.dumps(compact, ensure_ascii=False, indent=2), encoding="utf-8")
    return resolve_chapter(compact), None


def ask(question, ch_id):
    """AI 问答：带当前章节上下文 + 教材事实。"""
    course = load_course(_course_path())
    ctx = "（无具体章节，请基于课程整体回答）"
    if ch_id:
        ch = next((c for c in course["章节"] if c["id"] == ch_id), None)
        if ch:
            pts = "；".join(p["标题"] for p in ch.get("知识点", []))
            ctx = f"当前章节：第「{ch['标题']}」章（知识点：{pts}）"
    prompt = f"""你是《{course["课程标题"]}》学习站的助教。{ctx}
请结合教材事实回答学生问题，准确第一，简洁明了（200字以内）。
只输出回答文本，不要解释、不要 markdown 标题。

学生问题：{question}"""
    raw = _codex(prompt, timeout=150)
    if not raw:
        return None, "AI 服务暂不可用"
    return raw, None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/course":
            course = load_course(_course_path())
            deps = build_dependency_graph(course)
            chapters = []
            for c in course["章节"]:
                chapters.append({
                    "id": c["id"], "title": c["标题"], "desc": c.get("简介", ""),
                    "goals": c.get("学习目标", []), "keys": c.get("重点", []),
                    "pre": c.get("前置", []), "next": c.get("后续", []),
                    "points": len(c.get("知识点", [])),
                    "generated": (_data_dir() / f"{c['id']}.json").exists(),
                })
            return self._json(200, {"courseTitle": course["课程标题"],
                                    "intro": course.get("课程简介", ""),
                                    "chapters": chapters, "deps": deps})
        m = re.match(r"^/api/chapter/(ch\d+)$", path)
        if m:
            f = _data_dir() / f"{m.group(1)}.json"
            if f.exists():
                data = resolve_chapter(json.loads(f.read_text(encoding="utf-8")))
                return self._json(200, data)
            return self._json(404, {"error": "章未生成"})
        # 静态文件
        rel = path.lstrip("/") or "index.html"
        # 真图目录挂在项目根：/images/xxx.png（教材原图 / 检索图都放这里）
        if rel.startswith("images/"):
            f = (ROOT / rel).resolve()
            if not str(f).startswith(str(ROOT / "images")) or not f.exists():
                return self._send(404, "text/plain; charset=utf-8", "Not Found".encode())
            ctype = "image/png"
            if f.suffix in (".jpg", ".jpeg"): ctype = "image/jpeg"
            if f.suffix == ".svg": ctype = "image/svg+xml"
            if f.suffix == ".webp": ctype = "image/webp"
            return self._send(200, ctype, f.read_bytes())
        f = (PROTO / rel).resolve()
        if not str(f).startswith(str(PROTO)) or not f.exists():
            return self._send(404, "text/plain; charset=utf-8", "Not Found".encode())
        ctype = "text/html; charset=utf-8"
        if f.suffix == ".js": ctype = "text/javascript; charset=utf-8"
        if f.suffix == ".css": ctype = "text/css; charset=utf-8"
        if f.suffix == ".svg": ctype = "image/svg+xml"
        self._send(200, ctype, f.read_bytes())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self._json(400, {"error": "bad json"})
        if self.path == "/api/generate":
            data, err = generate_chapter(body.get("id", ""))
            return self._json(500, {"error": err}) if err else self._json(200, data)
        if self.path == "/api/ask":
            ans, err = ask(body.get("question", ""), body.get("chapter"))
            return self._json(500, {"error": err}) if err else self._json(200, {"answer": ans})
        return self._json(404, {"error": "not found"})


def main():
    global _active_course
    args = sys.argv[1:]
    port = 8000
    course = _active_course
    i = 0
    while i < len(args):
        if args[i] == "--course" and i + 1 < len(args):
            course = args[i + 1]
            i += 2
        elif args[i].isdigit():
            port = int(args[i])
            i += 1
        else:
            i += 1
    if course not in COURSES:
        print(f"未知课程 {course}，可选：{', '.join(COURSES)}")
        sys.exit(1)
    _active_course = course
    print(f"教学站: http://localhost:{port}  （课程: {course}，Ctrl+C 停止）")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
