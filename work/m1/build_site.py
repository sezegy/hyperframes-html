# -*- coding: utf-8 -*-
"""
M1 生成器：解析知识文件夹的 content.md，产出单文件学习 HTML。

输出 HTML 含三部分：
  1. HyperFrames composition 动画（SVG 图形动画：描线 / 生长 / 光点流动）
  2. 圈选标注（data-part / data-label，两种：点显名 / 遮名自测）
  3. 问答交互（判断题 + 选择题，带即时反馈）

配色：浅色系，背景呼应主色 #B5CCF3。

用法：python build_site.py <知识文件夹> <输出.html>
"""
import re
import sys
import os
import json
import base64
import html as _html
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from graph_lib import get_graph, identify_subject


def esc(s):
    return _html.escape(s, quote=True)


def parse_md(text):
    """极简 Markdown DSL 解析 -> 结构化数据。"""
    scenes = []
    diagrams = []
    qas = []
    images = []
    meta = {}

    cur = None  # (type, obj)
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue

        # meta 段
        if line.startswith("## meta"):
            cur = ("meta", None)
            continue
        if cur and cur[0] == "meta":
            if line.startswith("#"):
                cur = None
            else:
                m = re.match(r"-\s*([^：:]+)[：:]\s*(.*)", line)
                if m:
                    meta[m.group(1).strip()] = m.group(2).strip()
                continue

        # 镜头段
        if line.startswith("### scene"):
            title = line[len("### scene"):].strip()
            scenes.append({"title": title, "lines": [], "graph": None})
            cur = ("scene", scenes[-1])
            continue
        if cur and cur[0] == "scene":
            if line.startswith("#"):
                cur = None
                continue
            gm = re.match(r"\[图形[:：]\s*(\S+)\s*\]", line)
            if gm:
                scenes[-1]["graph"] = gm.group(1)
                continue
            scenes[-1]["lines"].append(line)
            continue

        # 圈选段
        if line.startswith("### diagram"):
            title = line[len("### diagram"):].strip()
            diagrams.append({"title": title, "parts": []})
            cur = ("diagram", diagrams[-1])
            continue
        if cur and cur[0] == "diagram":
            if line.startswith("#"):
                cur = None
                continue
            m = re.match(r"-\s*([^：:]+)[：:]\s*(.*)", line)
            if m:
                diagrams[-1]["parts"].append({
                    "name": m.group(1).strip(),
                    "note": m.group(2).strip(),
                })
            continue

        # 问答段
        if line.startswith("### qa"):
            qtype = line[len("### qa"):].strip() or "判断题"
            qas.append({"type": qtype})
            cur = ("qa", qas[-1])
            continue
        if cur and cur[0] == "qa":
            if line.startswith("#"):
                cur = None
                continue
            if line.startswith("问："):
                qas[-1]["q"] = line[len("问："):].strip()
            elif line.startswith("答："):
                qas[-1]["a"] = line[len("答："):].strip()
            elif line.startswith("选项："):
                qas[-1]["options"] = [o.strip() for o in line[len("选项："):].split("|")]
            continue

        # 图片段
        if line.startswith("### img"):
            title = line[len("### img"):].strip()
            images.append({"title": title, "sources": {}})
            cur = ("img", images[-1])
            continue
        if cur and cur[0] == "img":
            if line.startswith("#"):
                cur = None
                continue
            m = re.match(r"\[([^\]]+)\]\s*(.*)", line)
            if m:
                key = m.group(1).strip()
                val = m.group(2).strip()
                images[-1]["sources"][key] = val
            continue

    return {"meta": meta, "scenes": scenes, "diagrams": diagrams, "qas": qas, "images": images}


def state_machine_svg():
    """进程三状态机的 SVG：三个圆 + 箭头 + 路径，带描线动画类。"""
    return '''
        <svg viewBox="0 0 1600 720" xmlns="http://www.w3.org/2000/svg" class="graph-svg">
          <defs>
            <marker id="arr1" markerWidth="12" markerHeight="12" refX="9" refY="4.5" orient="auto">
              <path d="M0,0 L10,4.5 L0,9 Z" fill="#5B8DD9"/>
            </marker>
            <marker id="arr2" markerWidth="12" markerHeight="12" refX="9" refY="4.5" orient="auto">
              <path d="M0,0 L10,4.5 L0,9 Z" fill="#E5A22E"/>
            </marker>
          </defs>
          <!-- 三个状态圆 -->
          <g class="node" style="transform-origin:320px 300px">
            <circle cx="320" cy="300" r="130" fill="#EAF2FF" stroke="#B5CCF3" stroke-width="5"/>
            <circle cx="320" cy="300" r="150" fill="none" stroke="#B5CCF3" stroke-width="2" stroke-dasharray="6 12" opacity=".5"/>
            <text x="320" y="296" text-anchor="middle" font-size="56" font-weight="800" fill="#1A2740">就绪</text>
            <text x="320" y="346" text-anchor="middle" font-size="24" fill="#5A6B8C">只差 CPU</text>
          </g>
          <g class="node" style="transform-origin:800px 300px">
            <circle cx="800" cy="300" r="130" fill="#FFF4E0" stroke="#E5A22E" stroke-width="5"/>
            <text x="800" y="296" text-anchor="middle" font-size="56" font-weight="800" fill="#1A2740">运行</text>
            <text x="800" y="346" text-anchor="middle" font-size="24" fill="#5A6B8C">正占 CPU</text>
          </g>
          <g class="node" style="transform-origin:1280px 300px">
            <circle cx="1280" cy="300" r="130" fill="#F0E6FF" stroke="#A78BFA" stroke-width="5"/>
            <text x="1280" y="296" text-anchor="middle" font-size="56" font-weight="800" fill="#1A2740">阻塞</text>
            <text x="1280" y="346" text-anchor="middle" font-size="24" fill="#5A6B8C">等待事件</text>
          </g>
          <!-- 箭头（描线动画） -->
          <g fill="none" stroke-linecap="round">
            <path id="p1" class="draw" d="M455 270 L660 270" stroke="#5B8DD9" stroke-width="6" marker-end="url(#arr1)"/>
            <path class="draw" d="M660 340 L465 340" stroke="#5B8DD9" stroke-width="6" marker-end="url(#arr1)" opacity=".75"/>
            <path class="draw" d="M935 270 L1140 270" stroke="#5B8DD9" stroke-width="6" marker-end="url(#arr1)"/>
            <path class="draw amber" d="M1280 435 C1280 620 320 620 320 445" stroke="#E5A22E" stroke-width="6" marker-end="url(#arr2)"/>
          </g>
          <!-- 转换标注 -->
          <g font-size="30" font-weight="700" text-anchor="middle" fill="#3E5C8A">
            <text x="560" y="246">① 调度</text>
            <text x="560" y="376">② 时间片到</text>
            <text x="1040" y="246">③ 等待事件</text>
            <text x="800" y="580">④ 事件发生</text>
          </g>
          <!-- 光点沿路径流动 -->
          <circle class="token" cx="455" cy="270" r="14" fill="#5B8DD9" filter="drop-shadow(0 0 10px #5B8DD9)"/>
        </svg>'''


# ===== 讲解自动配套图（第 4 步） =====
# 关键词 -> 图库模型名。生成器读教材正文，命中关键词就自动配图，用户不写任何标记。
GRAPH_KEYWORDS = [
    ("磁盘", "磁盘结构-俯视"),
    ("磁道", "磁盘结构-俯视"),
    ("扇区", "磁盘结构-俯视"),
    ("磁头", "磁盘结构-侧视"),
    ("盘片", "磁盘结构-侧视"),
]


def auto_graph_name(text):
    """从教材正文自动识别该配哪张图（关键词匹配，后续可升级为 LLM 识别）。

    返回图库模型名或 None。
    """
    for kw, name in GRAPH_KEYWORDS:
        if kw in text:
            return name
    return None


def build_html(data, src_dir):
    meta = data["meta"]
    scenes = data["scenes"]
    diagrams = data["diagrams"]
    qas = data["qas"]
    images = data.get("images", [])

    # 本地图 -> base64 内嵌
    processed_images = []
    for img in images:
        sources = {}
        for key, val in img["sources"].items():
            if key == "本地" and val:
                img_path = src_dir / val
                if img_path.exists():
                    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                    ext = img_path.suffix.lower().lstrip(".")
                    mime = "png" if ext == "png" else ("jpeg" if ext in ("jpg", "jpeg") else ext)
                    sources["本地"] = f"data:image/{mime};base64,{b64}"
                else:
                    sources["本地"] = ""
            elif key == "网图" and val:
                sources["网图"] = val
            elif key == "渲染" and val:
                sources["渲染"] = val  # 标记用哪种图形模板渲染
        processed_images.append({"title": img["title"], "sources": sources})

    payload = json.dumps({
        "scenes": scenes,
        "diagrams": diagrams,
        "qas": qas,
        "images": processed_images,
    }, ensure_ascii=False)

    total_scenes = len(scenes)
    scene_dur = 5  # 每个镜头 5 秒
    scenes_html = []
    tl_lines = []
    for i, sc in enumerate(scenes):
        start = i * scene_dur
        title = esc(sc["title"])
        lines = "".join(f'<div class="s-line">{esc(l)}</div>' for l in sc["lines"])
        graph = ""
        if sc.get("graph") == "状态机":
            graph = state_machine_svg()
        elif sc.get("graph"):
            # 图库没有的模型 -> AI 现场画并入库
            svg, _src = get_graph(sc.get("graph"), use_codex=True,
                                  hint=" ".join(sc["lines"]))
            graph = svg or ""
        elif not sc.get("graph"):
            # 自动配套：读教材正文识别知识点，自动配图（用户不写标记）
            body = sc["title"] + " " + " ".join(sc["lines"])
            auto_name = auto_graph_name(body)
            if not auto_name and os.environ.get("AI_AUTO") == "1":
                # 关键词没命中 -> AI 判断该配什么结构图
                auto_name = identify_subject(body)
            if auto_name:
                svg, _src = get_graph(auto_name, use_codex=True, hint=body)
                graph = svg or ""
        scenes_html.append(f'''
      <div class="clip scene" data-start="{start}" data-duration="{scene_dur}" data-track-index="0">
        <div class="scene-inner">
          <div class="s-kicker">镜头 {i+1} / {total_scenes}</div>
          <div class="s-title">{title}</div>
          <div class="s-lines">{lines}</div>
          <div class="s-graph">{graph}</div>
        </div>
      </div>''')
        sel = f'.scene[data-start="{start}"]'
        # 图形动画：节点弹入 + 描线 + 光点流动
        tl_lines.append("tl.fromTo('" + sel + " .s-kicker', {opacity:0, y:20}, {opacity:1, y:0, duration:0.4}, " + str(start) + ");")
        tl_lines.append("tl.fromTo('" + sel + " .s-title', {opacity:0, y:24}, {opacity:1, y:0, duration:0.5}, " + str(start + 0.1) + ");")
        tl_lines.append("tl.fromTo('" + sel + " .s-line', {opacity:0, x:-24}, {opacity:1, x:0, duration:0.5, stagger:0.2}, " + str(start + 0.3) + ");")
        if graph:
            tl_lines.append("tl.fromTo('" + sel + " .node', {opacity:0, scale:.7}, {opacity:1, scale:1, duration:0.6, stagger:0.15, transformOrigin:'50% 50%'}, " + str(start + 0.5) + ");")
            tl_lines.append("tl.fromTo('" + sel + " .draw', {strokeDasharray: 1200, strokeDashoffset: 1200}, {strokeDashoffset: 0, duration:1.2, stagger:0.25}, " + str(start + 1.0) + ");")
            # 光点沿路径
            tl_lines.append("tl.to('" + sel + " .token', {duration:2.4, ease:'none', motionPath:{path:'#p1', start:0, end:1}}, " + str(start + 1.2) + ");")

    total_dur = total_scenes * scene_dur

    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{esc(meta.get("标题", "学习站"))}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/MotionPathPlugin.min.js"></script>
<style>
:root {{
  --bg: #F4F8FF;
  --panel: #FFFFFF;
  --line: #D8E4F5;
  --ink: #1A2740;
  --ink-2: #5A6B8C;
  --acc: #5B8DD9;
  --acc-soft: #B5CCF3;
  --amber: #E5A22E;
  --violet: #A78BFA;
  --red: #E05252;
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{
  margin:0; width:100%; min-height:100%;
  background: var(--bg); color: var(--ink);
  font-family:"微软雅黑","Segoe UI",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;
}}

/* 顶栏 */
.topbar {{
  position:fixed; top:0; left:0; right:0; height:60px; z-index:100;
  display:flex; align-items:center; gap:16px; padding:0 24px;
  background:rgba(255,255,255,.85); backdrop-filter:blur(10px);
  border-bottom:1px solid var(--line);
}}
.topbar .brand {{ font-weight:800; letter-spacing:2px; font-size:16px; }}
.topbar .brand .dot {{ color:var(--acc); }}
.topbar .tabs {{ display:flex; gap:6px; margin-left:16px; }}
.topbar .tab {{
  border:1px solid var(--line); background:#fff; color:var(--ink-2);
  padding:7px 16px; border-radius:8px; font-size:14px; cursor:pointer;
}}
.topbar .tab.active {{ background:var(--acc-soft); color:var(--ink); border-color:var(--acc); font-weight:700; }}

/* 分区 */
main {{ padding-top:60px; }}
section.block {{ max-width:1100px; margin:0 auto; padding:44px 24px; }}
section.block h2 {{ font-size:22px; font-weight:800; margin-bottom:8px; letter-spacing:1px; }}
section.block h2 .num {{ color:var(--acc); margin-right:10px; }}
section.block .hint {{ color:var(--ink-2); font-size:14px; margin-bottom:24px; }}

/* 动画舞台 */
#stage-wrap {{
  width:100%; max-width:1100px; aspect-ratio:16/9; margin:0 auto;
  border-radius:16px; overflow:hidden; border:1px solid var(--line);
  position:relative; background:#EDF4FF;
}}
#stage {{ position:absolute; left:0; top:0; width:100%; height:100%; transform-origin:0 0; }}
.composition {{ width:1920px; height:1080px; }}
.scene {{ position:absolute; left:0; top:0; width:1920px; height:1080px;
  background:linear-gradient(180deg,#F7FBFF 0%,#EDF4FF 100%); }}
.scene-inner {{ position:absolute; left:100px; top:80px; right:100px; bottom:40px; }}
.s-kicker {{ color:var(--acc); font-size:20px; font-weight:700; letter-spacing:3px; }}
.s-title {{ font-size:52px; font-weight:900; line-height:1.15; margin-top:10px; color:#0F1F38; }}
.s-lines {{ margin-top:18px; }}
.s-line {{ font-size:27px; color:var(--ink-2); font-weight:600; margin-top:10px; line-height:1.5; }}
.s-graph {{ margin-top:16px; display:flex; justify-content:center; }}
.graph-svg {{ max-width:100%; max-height:660px; width:auto; height:auto; display:block; margin:0 auto; overflow:visible; }}
.draw {{ stroke-dasharray:1200; }}

/* 圈选 */
.diagram {{ position:relative; }}
.diagram svg {{ width:100%; height:auto; display:block; }}
.diagram .part {{ cursor:pointer; }}
.diagram .part rect, .diagram .part circle {{ transition: filter .2s, stroke-width .2s; }}
.diagram .part:hover rect, .diagram .part:hover circle {{ filter: drop-shadow(0 0 10px rgba(91,141,217,.6)); }}
.diagram .part.active rect, .diagram .part.active circle {{ stroke: var(--acc); stroke-width:4; }}
.diagram .part .p-label {{ font-size:30px; font-weight:800; fill:#1A2740; }}
.diagram .part .p-label.hidden {{ display:none; }}
.info-panel {{
  margin-top:16px; min-height:64px; border-radius:12px; padding:16px 20px;
  background:var(--panel); border:1px solid var(--line);
  font-size:18px; color:var(--ink-2);
}}
.info-panel .name {{ color:var(--acc); font-weight:800; font-size:20px; }}
.selftest-btn {{
  margin-top:12px; border:1px solid var(--line); background:#fff; color:var(--ink);
  padding:8px 16px; border-radius:8px; cursor:pointer; font-size:14px;
}}
.selftest-btn:hover {{ border-color:var(--acc); }}

/* 问答 */
.qa {{ margin-bottom:20px; border-radius:14px; padding:20px 24px;
  background:var(--panel); border:1px solid var(--line); }}
.qa .q {{ font-size:19px; font-weight:700; line-height:1.5; }}
.qa .q .tag {{ color:var(--amber); margin-right:8px; }}
.qa .opts {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:14px; }}
.qa .opt {{
  border:1px solid var(--line); background:#fff; color:var(--ink);
  padding:8px 16px; border-radius:8px; cursor:pointer; font-size:15px;
}}
.qa .opt:hover {{ border-color:var(--acc); }}
.qa .opt.correct {{ background:var(--acc-soft); border-color:var(--acc); }}
.qa .opt.wrong {{ background:#FFE8E8; border-color:var(--red); }}
.qa .feedback {{ margin-top:14px; font-size:15px; display:none; }}
.qa .feedback.show {{ display:block; }}
.qa .feedback.ok {{ color:var(--acc); }}
.qa .feedback.no {{ color:var(--red); }}

/* 图片三源切换 */
.img-switch {{ display:flex; gap:8px; margin-bottom:16px; }}
.img-switch button {{
  border:1px solid var(--line); background:#fff; color:var(--ink-2);
  padding:8px 18px; border-radius:8px; cursor:pointer; font-size:14px;
}}
.img-switch button.active {{ background:var(--acc-soft); color:var(--ink); border-color:var(--acc); font-weight:700; }}
.img-frame {{
  border-radius:16px; overflow:hidden; border:1px solid var(--line);
  background:#fff; min-height:200px; display:flex; align-items:center; justify-content:center;
  padding:16px;
}}
.img-frame img {{ max-width:100%; max-height:480px; display:block; }}
.img-frame .placeholder {{ color:var(--ink-2); font-size:16px; }}

/* 播放控制条 */
.player {{
  display:flex; align-items:center; gap:12px;
  margin-top:14px; padding:10px 14px;
  background:var(--panel); border:1px solid var(--line); border-radius:12px;
}}
.player button {{
  border:1px solid var(--line); background:#fff; color:var(--ink);
  padding:7px 14px; border-radius:8px; cursor:pointer; font-size:14px;
}}
.player button:hover {{ border-color:var(--acc); }}
.player input[type=range] {{ flex:1; accent-color:var(--acc); cursor:pointer; }}
.player .time {{ color:var(--ink-2); font-size:13px; min-width:74px; text-align:right; }}

footer {{ text-align:center; color:var(--ink-2); padding:40px; font-size:13px; }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand"><span class="dot">●</span> {esc(meta.get("标题", "学习站"))}</div>
    <div class="tabs">
      <button class="tab active" data-goto="anim">动画讲解</button>
      <button class="tab" data-goto="pick">圈选标注</button>
      <button class="tab" data-goto="qa">问答自测</button>
      <button class="tab" data-goto="img">图片展示</button>
    </div>
  </div>

  <main>
    <section class="block" id="anim">
      <h2><span class="num">01</span>动画讲解</h2>
      <div class="hint">状态机图形动画：节点弹出、箭头描线、光点沿路径流动。</div>
      <div id="stage-wrap">
        <div id="stage">
          <div class="composition" id="root" data-composition-id="main"
            data-start="0" data-duration="{total_dur}" data-width="1920" data-height="1080">
{''.join(scenes_html)}
          </div>
        </div>
      </div>
      <div class="player">
        <button id="btn-prev">⏮ 上一镜</button>
        <button id="btn-play">⏸ 暂停</button>
        <button id="btn-next">⏭ 下一镜</button>
        <input type="range" id="seek" min="0" max="{total_dur}" step="0.05" value="0" />
        <span class="time" id="time-label">0.0s</span>
      </div>
    </section>

    <section class="block" id="pick">
      <h2><span class="num">02</span>圈选标注</h2>
      <div class="hint">点击图中部件查看名字与注释；点「遮名自测」隐藏名字考自己。</div>
      <div id="diagram-host"></div>
    </section>

    <section class="block" id="qa">
      <h2><span class="num">03</span>问答自测</h2>
      <div class="hint">答题后即时反馈，答对才显示高亮。</div>
      <div id="qa-host"></div>
    </section>

    <section class="block" id="img">
      <h2><span class="num">04</span>图片展示</h2>
      <div class="hint">三源切换：本地图（base64 内嵌）· 网图（URL）· 渲染图（HTML/SVG 转 PNG）。</div>
      <div id="img-host"></div>
    </section>
  </main>
  <footer>由知识文件夹生成 · HyperFrames + 圈选 + 问答</footer>

<script>
const DATA = {payload};

window.__timelines = window.__timelines || {{}};
if (window.MotionPathPlugin) gsap.registerPlugin(MotionPathPlugin);
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl_lines)}
window.__timelines["main"] = tl;
tl.seek(0);

// 镜头切换：只显示当前时间对应的镜头，避免所有镜头重叠
const SCENE_ELS = Array.from(document.querySelectorAll('.scene'));
function syncScenes() {{
  const t = tl.time();
  const last = SCENE_ELS.length - 1;
  SCENE_ELS.forEach((el, i) => {{
    const s = parseFloat(el.dataset.start);
    const d = parseFloat(el.dataset.duration);
    // 播放结束（t 到达总时长）时保持最后一个镜头，避免全部隐藏
    const visible = (t >= s && t < s + d) || (i === last && t >= s);
    el.style.display = visible ? 'block' : 'none';
  }});
}}
window.__syncScenes = syncScenes;
const SEEK = document.getElementById('seek');
const TIME_LABEL = document.getElementById('time-label');
const BTN_PLAY = document.getElementById('btn-play');

function updatePlayer() {{
  if (!SEEK) return;
  SEEK.value = tl.time();
  TIME_LABEL.textContent = tl.time().toFixed(1) + 's';
}}
tl.eventCallback('onUpdate', () => {{ syncScenes(); updatePlayer(); }});
syncScenes();
updatePlayer();

if (SEEK) {{
  SEEK.addEventListener('input', () => {{
    tl.pause();
    BTN_PLAY.textContent = '▶ 播放';
    tl.seek(parseFloat(SEEK.value));
    syncScenes();
    updatePlayer();
  }});
}}
if (BTN_PLAY) {{
  BTN_PLAY.addEventListener('click', () => {{
    if (tl.paused()) {{
      if (tl.time() >= tl.duration() - 0.05) tl.seek(0);
      tl.play();
      BTN_PLAY.textContent = '⏸ 暂停';
    }} else {{
      tl.pause();
      BTN_PLAY.textContent = '▶ 播放';
    }}
  }});
}}
function sceneStarts() {{
  return SCENE_ELS.map(el => parseFloat(el.dataset.start)).sort((a,b) => a-b);
}}
function goScene(delta) {{
  const starts = sceneStarts();
  const t = tl.time();
  let idx = starts.findIndex((s, i) => t >= s && (i === starts.length-1 || t < starts[i+1]));
  if (idx < 0) idx = 0;
  const target = Math.max(0, Math.min(starts.length-1, idx + delta));
  tl.pause();
  BTN_PLAY.textContent = '▶ 播放';
  tl.seek(starts[target] + 0.01);
  syncScenes();
  updatePlayer();
}}
const BTN_PREV = document.getElementById('btn-prev');
const BTN_NEXT = document.getElementById('btn-next');
if (BTN_PREV) BTN_PREV.addEventListener('click', () => goScene(-1));
if (BTN_NEXT) BTN_NEXT.addEventListener('click', () => goScene(1));
tl.eventCallback('onComplete', () => {{
  if (BTN_PLAY) BTN_PLAY.textContent = '▶ 播放';
  syncScenes();
  updatePlayer();
}});

function fitStage() {{
  const wrap = document.getElementById('stage-wrap');
  const stage = document.getElementById('stage');
  if (!wrap || !stage || !wrap.clientWidth) return;
  const s = wrap.clientWidth / 1920;
  stage.style.transform = 'scale(' + s + ')';
  stage.style.width = (wrap.clientWidth / s) + 'px';
  stage.style.height = (wrap.clientHeight / s) + 'px';
}}
window.addEventListener('resize', fitStage);
// 滚动条出现/消失会改变可用宽度，用 ResizeObserver 重新适配
if (window.ResizeObserver) {{
  new ResizeObserver(fitStage).observe(document.getElementById('stage-wrap'));
}}

function renderDiagram() {{
  const host = document.getElementById('diagram-host');
  const d = DATA.diagrams[0];
  if (!d) {{ host.innerHTML = '<div class="hint">暂无圈选图</div>'; return; }}
  const N = d.parts.length;
  const W = 900, H = 340;
  const xs = [];
  for (let i=0;i<N;i++) xs.push(160 + i*(W-320)/(N-1));
  const rects = d.parts.map((p,i) => {{
    const w = Math.min(200, (W-320)/N - 20);
    const x = xs[i] - w/2, y = 120;
    return `<g class="part" data-part="${{i}}" data-name="${{p.name}}">
      <rect x="${{x}}" y="${{y}}" width="${{w}}" height="96" rx="16" fill="#EAF2FF" stroke="#B5CCF3" stroke-width="2"/>
      <text class="p-label" data-label-for="${{i}}" x="${{xs[i]}}" y="${{y+58}}" text-anchor="middle">${{p.name}}</text>
    </g>`;
  }}).join('');
  host.innerHTML = `
    <div class="diagram">
      <svg viewBox="0 0 ${{W}} ${{H}}" xmlns="http://www.w3.org/2000/svg">${{rects}}</svg>
    </div>
    <div class="info-panel" id="info-panel">点击图中部件查看名字与注释。</div>
    <button class="selftest-btn" id="selftest-btn">遮名自测</button>`;

  const parts = host.querySelectorAll('.part');
  const panel = document.getElementById('info-panel');
  let hidden = false;
  parts.forEach(g => {{
    g.addEventListener('click', () => {{
      const idx = g.dataset.part;
      const p = d.parts[idx];
      panel.innerHTML = `<span class="name">${{p.name}}</span>：${{p.note}}`;
      parts.forEach(x => x.classList.remove('active'));
      g.classList.add('active');
    }});
  }});
  document.getElementById('selftest-btn').addEventListener('click', () => {{
    hidden = !hidden;
    host.querySelectorAll('.p-label').forEach(l => l.classList.toggle('hidden', hidden));
    panel.textContent = hidden ? '已隐藏名字，点击部件考自己。' : '已显示名字。';
    document.getElementById('selftest-btn').textContent = hidden ? '显示名字' : '遮名自测';
  }});
}}

function renderQA() {{
  const host = document.getElementById('qa-host');
  host.innerHTML = DATA.qas.map((q, qi) => {{
    const isChoice = q.options && q.options.length > 0;
    let optsHtml = '';
    if (isChoice) {{
      optsHtml = `<div class="opts">${{q.options.map((o, oi) =>
        `<button class="opt" data-qi="${{qi}}" data-oi="${{oi}}">${{o}}</button>`).join('')}}</div>`;
    }} else {{
      optsHtml = `<div class="opts">
        <button class="opt" data-qi="${{qi}}" data-val="yes">对 / 是</button>
        <button class="opt" data-qi="${{qi}}" data-val="no">错 / 否</button>
      </div>`;
    }}
    return `<div class="qa">
      <div class="q"><span class="tag">Q${{qi+1}}</span>${{q.q}}</div>
      ${{optsHtml}}
      <div class="feedback" id="fb-${{qi}}"></div>
    </div>`;
  }}).join('');

  host.querySelectorAll('.opt').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const qi = +btn.dataset.qi;
      const q = DATA.qas[qi];
      const fb = document.getElementById('fb-' + qi);
      const opts = host.querySelectorAll(`.opt[data-qi="${{qi}}"]`);
      let correct = false;
      if (q.options) {{
        correct = q.options[+btn.dataset.oi] === q.a;
      }} else {{
        const isNeg = /不能|否|不可能|错/.test(q.a);
        correct = (btn.dataset.val === 'yes') !== isNeg;
      }}
      opts.forEach(o => o.classList.remove('correct','wrong'));
      if (correct) {{
        btn.classList.add('correct');
        fb.className = 'feedback show ok';
        fb.textContent = '✓ ' + q.a;
      }} else {{
        btn.classList.add('wrong');
        fb.className = 'feedback show no';
        fb.textContent = '✗ 正确答案：' + q.a;
      }}
    }});
  }});
}}

// ===== 图片三源切换 =====
function renderImages() {{
  const host = document.getElementById('img-host');
  const imgs = DATA.images || [];
  if (!imgs.length) {{ host.innerHTML = '<div class="hint">暂无图片</div>'; return; }}
  host.innerHTML = imgs.map((im, ii) => {{
    const keys = Object.keys(im.sources).filter(k => im.sources[k]);
    const tabs = keys.map((k, ki) =>
      `<button class="${{ki===0?'active':''}}" data-ii="${{ii}}" data-key="${{k}}">${{k}}</button>`).join('');
    return `<div class="img-block">
      <div class="img-switch">${{tabs}}</div>
      <div class="img-frame" id="img-frame-${{ii}}"></div>
    </div>`;
  }}).join('');

  // 渲染指定源的图
  function showFrame(ii, key) {{
    const im = DATA.images[ii];
    const frame = document.getElementById('img-frame-' + ii);
    const val = im.sources[key];
    if (key === '本地') {{
      frame.innerHTML = `<img src="${{val}}" alt="本地图">`;
    }} else if (key === '网图') {{
      frame.innerHTML = `<img src="${{val}}" alt="网图" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('span'),{{className:'placeholder',textContent:'网图加载失败（需联网）'}}))">`;
    }} else if (key === '渲染') {{
      // 用状态机 SVG 转 PNG（canvas）
      const svg = document.querySelector('.graph-svg');
      if (svg) {{
        const xml = new XMLSerializer().serializeToString(svg);
        const blob = new Blob([xml], {{type:'image/svg+xml;charset=utf-8'}});
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {{
          const canvas = document.createElement('canvas');
          canvas.width = 1600; canvas.height = 720;
          const c = canvas.getContext('2d');
          c.fillStyle = '#F7FBFF'; c.fillRect(0,0,1600,720);
          c.drawImage(img, 0, 0, 1600, 720);
          frame.innerHTML = `<img src="${{canvas.toDataURL('image/png')}}" alt="渲染图">`;
          URL.revokeObjectURL(url);
        }};
        img.onerror = () => {{ frame.innerHTML = '<span class="placeholder">渲染失败</span>'; }};
        img.src = url;
      }} else {{
        frame.innerHTML = '<span class="placeholder">无可用图形模板</span>';
      }}
    }}
  }}

  host.querySelectorAll('.img-switch button').forEach(b => {{
    b.addEventListener('click', () => {{
      const ii = +b.dataset.ii;
      const key = b.dataset.key;
      host.querySelectorAll(`.img-switch button[data-ii="${{ii}}"]`).forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      showFrame(ii, key);
    }});
  }});

  // 初始显示第一个源
  imgs.forEach((im, ii) => {{
    const first = Object.keys(im.sources).find(k => im.sources[k]);
    if (first) showFrame(ii, first);
  }});
}}

document.querySelectorAll('.tab').forEach(t => {{
  t.addEventListener('click', () => {{
    document.querySelectorAll('.tab').forEach(x => x.classList.remove('active'));
    t.classList.add('active');
    document.getElementById(t.dataset.goto).scrollIntoView({{ behavior:'smooth' }});
  }});
}});

renderDiagram();
renderQA();
renderImages();
fitStage();
requestAnimationFrame(fitStage);
tl.play();
</script>
</body>
</html>
'''


def main():
    if len(sys.argv) < 3:
        print("用法: python build_site.py <知识文件夹> <输出.html>")
        sys.exit(1)
    src_dir = Path(sys.argv[1])
    out = Path(sys.argv[2])
    md = (src_dir / "content.md").read_text(encoding="utf-8")
    data = parse_md(md)
    html = build_html(data, src_dir)
    out.write_text(html, encoding="utf-8")
    print(f"生成完成: {out}")
    print(f"  镜头 {len(data['scenes'])} 个, 圈选图 {len(data['diagrams'])} 张, 问答 {len(data['qas'])} 题, 图片 {len(data.get('images', []))} 张")


if __name__ == "__main__":
    main()
