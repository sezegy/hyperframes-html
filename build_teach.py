# -*- coding: utf-8 -*-
"""
F5：教学站静态构建器。

读取 work/proto/index.html，注入课程数据 + 已生成章节，产出单文件 outputs/教学站.html。
离线可浏览已生成章节；在线生成与 AI 问答需运行 work/proto/server.py。

用法：python build_teach.py
"""
import json
import base64
import mimetypes
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROTO = ROOT / "work/proto"
DATA = PROTO / "data"
sys.path.insert(0, str(ROOT))

from course_model import load_course, build_dependency_graph  # noqa: E402
from chapter_media import resolve_chapter  # noqa: E402


COURSES = {
    "os":    {"file": ROOT / "work/教材/course.json", "data": ROOT / "work/proto/data", "out": "教学站.html"},
    "ocean": {"file": ROOT / "work/海洋/course.json", "data": ROOT / "work/海洋/data", "out": "海洋教学站.html"},
    "med":   {"file": ROOT / "work/医学/course.json", "data": ROOT / "work/医学/data", "out": "医学教学站.html"},
}


def inline_images(chapters):
    """离线构建：把本地位图内嵌成 data URI，保证单文件可脱网查看。"""
    n = 0
    for ch in chapters.values():
        for kp in ch.get("知识点", []):
            for item in kp.get("图片", []) or []:
                src = item.get("src")
                if not src or src.startswith(("http://", "https://", "data:")):
                    continue
                f = ROOT / src
                if not f.exists():
                    continue
                mime = mimetypes.guess_type(f.name)[0] or "image/png"
                item["src"] = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()
                n += 1
    return n


def build(course_id="os"):
    cfg = COURSES.get(course_id, COURSES["os"])
    course_file = cfg["file"]
    data_dir = cfg["data"]
    out_name = cfg["out"]
    course = load_course(course_file)
    deps = build_dependency_graph(course)
    chapters = []
    static_chs = {}
    for c in course["章节"]:
        f = data_dir / f"{c['id']}.json"
        ch = {
            "id": c["id"], "title": c["标题"], "desc": c.get("简介", ""),
            "goals": c.get("学习目标", []), "keys": c.get("重点", []),
            "pre": c.get("前置", []), "next": c.get("后续", []),
            "points": len(c.get("知识点", [])),
            "generated": f.exists(),
        }
        chapters.append(ch)
        if f.exists():
            static_chs[c["id"]] = resolve_chapter(json.loads(f.read_text(encoding="utf-8")))

    payload = {
        "courseTitle": course["课程标题"],
        "intro": course.get("课程简介", ""),
        "chapters": chapters,
        "deps": deps,
    }
    inlined = inline_images(static_chs)

    html = (PROTO / "index.html").read_text(encoding="utf-8")
    inject = (
        "<script>window.STATIC_MODE=true;"
        "window.STATIC_COURSE=" + json.dumps(payload, ensure_ascii=False) + ";"
        "window.STATIC_CHAPTERS=" + json.dumps(static_chs, ensure_ascii=False) + ";</script>"
    )
    marker = "<script>\n// ====== 章节数据"
    if marker not in html:
        print("未找到注入点，构建失败")
        sys.exit(1)
    html = html.replace(marker, inject + "\n" + marker, 1)

    out = ROOT / "outputs" / out_name
    out.parent.mkdir(exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"构建完成: {out}  ({out.stat().st_size // 1024} KB)")
    print(f"  章节: {len(chapters)} 章，其中已生成 {len(static_chs)} 章（内嵌离线可看）")
    if inlined:
        print(f"  真图内嵌: {inlined} 张")


if __name__ == "__main__":
    args = sys.argv[1:]
    cid = "os"
    if "--course" in args:
        idx = args.index("--course")
        if idx + 1 < len(args):
            cid = args[idx + 1]
    build(cid)
