# -*- coding: utf-8 -*-
"""
课程数据模型（F1）：教材 -> 章 -> 知识点 -> 配图 + 3 个关键问答。

输入格式：教材 JSON（见 work/教材/course.json）
输出：结构化 dict，供教学站渲染与按需生成使用。

章节依赖：每章可声明 prerequisite（前置章 id 列表），用于概览知识关联图。
"""
import json
from pathlib import Path


DEFAULT_COURSE = {
    "课程标题": "操作系统",
    "主题色": "#B5CCF3",
    "课程简介": "围绕进程、存储与文件系统，构建操作系统核心知识框架。",
    "章节": [
        {
            "id": "ch1",
            "标题": "进程与状态",
            "简介": "进程三状态、状态转换条件与进程控制块。",
            "学习目标": ["理解进程三种基本状态", "掌握状态转换的合法与非法路径", "认识 PCB 的作用"],
            "重点": ["三状态模型", "就绪/运行/阻塞转换", "PCB 字段"],
            "前置": [],
            "后续": ["ch2"],
            "知识点": [
                {
                    "标题": "进程的三种基本状态",
                    "讲解": "进程在生命周期中有三种基本状态：就绪、运行、阻塞。就绪→阻塞与阻塞→运行都是不可能的直接转换。",
                    "图形": "状态机",
                    "问答": [
                        {"问": "进程能从就绪直接进入阻塞吗？", "答": "不能。就绪态尚未占用 CPU，谈不上等待某个事件。"},
                        {"问": "阻塞的进程事件发生后会直接运行吗？", "答": "不会。事件发生后先回到就绪队列，等待调度。"},
                        {"问": "时间片用完属于哪种转换？", "答": "运行→就绪，进程仍然具备运行条件，只是让出 CPU。"}
                    ]
                },
                {
                    "标题": "进程控制块 PCB",
                    "讲解": "PCB 是进程存在的唯一标志，保存 PID、状态、程序计数器、寄存器现场与资源清单。",
                    "图形": None,
                    "问答": [
                        {"问": "进程存在的唯一标志是什么？", "答": "进程控制块 PCB。"},
                        {"问": "PCB 里为什么要保存寄存器现场？", "答": "进程切换后要能从中断处继续执行。"},
                        {"问": "进程结束时 PCB 会怎样？", "答": "随进程撤销被回收释放。"}
                    ]
                }
            ]
        },
        {
            "id": "ch2",
            "标题": "磁盘存储",
            "简介": "盘片、磁道、扇区与磁头臂的物理结构。",
            "学习目标": ["理解磁盘的物理组成", "区分磁道与扇区", "认识磁头臂的作用"],
            "重点": ["同心磁道", "放射扇区", "磁头臂读写"],
            "前置": ["ch1"],
            "后续": ["ch3"],
            "知识点": [
                {
                    "标题": "磁盘的物理结构",
                    "讲解": "磁盘由盘片叠放组成，盘面划分出同心磁道，磁道再按角度切成扇区，磁头臂负责定位读写。",
                    "图形": "磁盘结构-俯视",
                    "问答": [
                        {"问": "磁道是什么形状？", "答": "同心圆，所有磁道以主轴为圆心。"},
                        {"问": "扇区是怎么划分的？", "答": "把每条磁道按角度切成若干段。"},
                        {"问": "磁头臂的作用是什么？", "答": "带动读写头径向移动到目标磁道。"}
                    ]
                }
            ]
        },
        {
            "id": "ch3",
            "标题": "文件系统",
            "简介": "目录结构、文件分配方式与空闲空间管理。",
            "学习目标": ["理解文件系统的层次", "掌握逻辑块到物理块的映射"],
            "重点": ["分层结构", "文件组织方式"],
            "前置": ["ch2"],
            "后续": [],
            "知识点": [
                {
                    "标题": "文件系统的层次",
                    "讲解": "文件系统位于操作系统与磁盘之间，典型分层：用户接口→目录管理→文件组织→磁盘分配→设备驱动。",
                    "图形": None,
                    "问答": [
                        {"问": "文件系统的主要职责？", "答": "把磁盘块组织成文件与目录，提供按名存取。"},
                        {"问": "逻辑块到物理块的映射由谁完成？", "答": "文件组织层，常见连续、链接、索引三种方式。"},
                        {"问": "为什么要分层？", "答": "隔离接口与实现，便于替换算法和适配设备。"}
                    ]
                }
            ]
        }
    ]
}


def load_course(path=None):
    """加载教材 JSON；无文件则返回内置示例课程。"""
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return json.loads(json.dumps(DEFAULT_COURSE, ensure_ascii=False))


def validate_course(course):
    """校验课程结构，返回 (ok, 错误列表)。"""
    errors = []
    if not course.get("课程标题"):
        errors.append("缺少课程标题")
    chapters = course.get("章节") or []
    if not chapters:
        errors.append("课程没有章节")
    for ch in chapters:
        if not ch.get("id"):
            errors.append(f"章节《{ch.get('标题','?')}》缺少 id")
        if not ch.get("标题"):
            errors.append(f"章节 id={ch.get('id')} 缺少标题")
        points = ch.get("知识点") or []
        if not points:
            errors.append(f"章节《{ch.get('标题','?')}》没有知识点")
        for p in points:
            qas = p.get("问答") or []
            if len(qas) < 3:
                errors.append(f"知识点《{p.get('标题','?')}》问答不足 3 个（当前 {len(qas)}）")
    return (len(errors) == 0, errors)


def build_dependency_graph(course):
    """从章节的 前置/后续 字段生成依赖图节点与边。"""
    nodes = [{"id": c["id"], "label": c["标题"]} for c in course["章节"]]
    edges = []
    for c in course["章节"]:
        for pre in c.get("前置") or []:
            edges.append({"from": pre, "to": c["id"]})
    return {"nodes": nodes, "edges": edges}


if __name__ == "__main__":
    c = load_course()
    ok, errs = validate_course(c)
    print("校验:", "通过" if ok else "失败")
    for e in errs:
        print(" -", e)
    g = build_dependency_graph(c)
    print("章节数:", len(g["nodes"]), "依赖边数:", len(g["edges"]))
    for e in g["edges"]:
        print(" 依赖:", e["from"], "->", e["to"])
