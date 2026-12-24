#!/usr/bin/env python3
"""Build a self-contained single-file HTML study site for 200 AI interview questions."""

from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_HTML = ROOT / "index.html"

FUNDAMENTALS_FILES = [
    "b_01_20.json",
    "b_21_40.json",
    "b_41_60.json",
    "b_61_80.json",
    "b_81_100.json",
]
PROJECT_FILES = [
    "p_01_20.json",
    "p_21_40.json",
    "p_41_60.json",
    "p_61_80.json",
    "p_81_100.json",
]

REQUIRED_KEYS = {"num", "type", "section", "star", "question", "cue", "oral_paragraphs", "followups", "tip"}


def format_inline(text: str) -> str:
    """Safely escape HTML and render lightweight **bold** and `code` formatting."""
    if not isinstance(text, str):
        text = str(text)
    escaped = html.escape(text.strip(), quote=False)
    # Protect inline code first using placeholders
    codes: list[str] = []

    def _code_sub(m: re.Match[str]) -> str:
        idx = len(codes)
        codes.append(f"<code>{m.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _code_sub, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    for idx, tag in enumerate(codes):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", tag)
    return escaped


def plain_text(text: str) -> str:
    """Strip lightweight markdown syntax for counting characters and clipboard copy."""
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", text.strip())
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s


def count_spoken_chars(paragraphs: list[str]) -> int:
    joined = "".join(plain_text(p) for p in paragraphs)
    return len(re.sub(r"\s+", "", joined))


def estimate_minutes(chars: int) -> str:
    # Comfortable Chinese interview speaking pace ~230-250 chars/min
    mins = chars / 240.0
    rounded = max(1.0, round(mins * 2) / 2)
    return f"{rounded:.1f}".rstrip("0").rstrip(".")


def load_batch(filenames: list[str], expected_type: int) -> list[dict]:
    items: list[dict] = []
    seen_nums: set[int] = set()
    for fname in filenames:
        fpath = DATA_DIR / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Missing data file: {fpath}")
        data = json.loads(fpath.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError(f"{fname} must contain a JSON array")
        for obj in data:
            missing = REQUIRED_KEYS - set(obj.keys())
            if missing:
                raise ValueError(f"{fname} item {obj.get('num')} missing keys: {missing}")
            num = int(obj["num"])
            if num in seen_nums:
                raise ValueError(f"Duplicate num {num} for type {expected_type}")
            if int(obj["type"]) != expected_type:
                raise ValueError(f"{fname} item {num} has wrong type {obj['type']}, expected {expected_type}")
            if not obj["oral_paragraphs"] or not all(str(p).strip() for p in obj["oral_paragraphs"]):
                raise ValueError(f"{fname} item {num} has empty oral_paragraphs")
            if not obj["followups"] or not all(str(f.get("q", "")).strip() and str(f.get("a", "")).strip() for f in obj["followups"]):
                raise ValueError(f"{fname} item {num} has invalid followups")
            if not str(obj["question"]).strip() or not str(obj["cue"]).strip() or not str(obj["tip"]).strip():
                raise ValueError(f"{fname} item {num} has empty question/cue/tip")
            seen_nums.add(num)
            items.append(obj)
    expected_set = set(range(1, 101))
    if seen_nums != expected_set:
        raise ValueError(f"Type {expected_type} nums mismatch. Missing: {sorted(expected_set - seen_nums)}")
    items.sort(key=lambda x: int(x["num"]))
    return items


def group_sections(items: list[dict]) -> list[tuple[str, list[dict]]]:
    groups: list[tuple[str, list[dict]]] = []
    for item in items:
        sec = item["section"].strip()
        if not groups or groups[-1][0] != sec:
            groups.append((sec, [item]))
        else:
            groups[-1][1].append(item)
    return groups


def render_question(q: dict) -> str:
    qtype = int(q["type"])
    num = int(q["num"])
    star = "1" if q["star"] else "0"
    star_mark = "★" if q["star"] else ""
    num_pad = f"{num:02d}" if num < 100 else str(num)
    qid = f"q{qtype}-{num}"

    chars = count_spoken_chars(q["oral_paragraphs"])
    mins = estimate_minutes(chars)

    oral_html = "".join(f"<p>{format_inline(p)}</p>" for p in q["oral_paragraphs"])

    followups = q["followups"]
    top_fu = followups[0]
    top_aside = (
        f'<aside class="top-fu">'
        f'<b>高频追问　{format_inline(top_fu["q"])}</b>'
        f'<p>{format_inline(top_fu["a"])}</p>'
        f"</aside>"
    )

    all_fus_html = "".join(
        f'<div class="fu-item">'
        f'<h4>追问 {i + 1}：{format_inline(fu["q"])}</h4>'
        f'<p>{format_inline(fu["a"])}</p>'
        f"</div>"
        for i, fu in enumerate(followups)
    )
    tip_html = f'<div class="tip-box"><b>加分金句 / 避坑提醒</b><p>{format_inline(q["tip"])}</p></div>'

    return f"""<details class="question" data-star="{star}" data-num="{num}" data-type="{qtype}" id="{qid}">
<summary><span class="number">{num_pad}<span>{star_mark}</span></span><span class="q-title">{format_inline(q["question"])}</span><span class="done-badge" aria-hidden="true">已练</span><i></i></summary>
<div class="answer">
<div class="meta-row"><div class="cue">{format_inline(q["cue"])}</div></div>
<div class="toolbar-row">
<span class="pace">口述约 {mins} 分钟 · {chars} 字</span>
<div class="tool-btns">
<button type="button" class="mini-btn copy-btn" data-copy="{qid}">复制口述稿</button>
<button type="button" class="mini-btn mark-btn" data-done="{qid}" aria-pressed="false">标记已练</button>
</div>
</div>
<div class="switch" role="group" aria-label="答案视图">
<button type="button" data-view="oral" aria-pressed="true">2 分钟口述版</button>
<button type="button" data-view="pro" aria-pressed="false">追问与加分点（{len(followups)}）</button>
</div>
<div class="oral">{oral_html}{top_aside}</div>
<div class="pro">{all_fus_html}{tip_html}</div>
</div>
</details>"""


def render_sections(items: list[dict], qtype: int, type_label: str) -> str:
    out: list[str] = []
    for idx, (sec_title, sec_items) in enumerate(group_sections(items)):
        sid = f"s{qtype}-{idx}"
        cards = "\n".join(render_question(q) for q in sec_items)
        out.append(
            f'<section data-type="{qtype}" id="{sid}">'
            f'<h2><span>{type_label}</span>{html.escape(sec_title)}<em class="sec-count">{len(sec_items)} 题</em></h2>'
            f"{cards}"
            f"</section>"
        )
    return "\n".join(out)


def build_html(fundamentals: list[dict], projects: list[dict]) -> str:
    total_stars = sum(1 for x in fundamentals + projects if x["star"])
    all_chars = [count_spoken_chars(x["oral_paragraphs"]) for x in fundamentals + projects]
    avg_chars = round(sum(all_chars) / len(all_chars))

    sec_html = (
        render_sections(fundamentals, 0, "八股文")
        + "\n"
        + render_sections(projects, 1, "项目问题")
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="referrer" content="no-referrer">
<meta name="description" content="AI 应用开发工程师面试 200 题（100 道高频八股文 + 100 道高频项目问题），每题提供可直接口述约 2 分钟的完整回答、高频追问与加分金句。">
<title>AI 应用开发面试 200 题 · 2 分钟口述版</title>
<style>
:root{{color-scheme:light dark;--paper:#fbfaf6;--ink:#192e30;--green:#006553;--green-mid:#0d7d68;--soft:#e7f1eb;--muted:#536865;--line:#d5dfda;--gold:#a65a05;--gold-soft:#fdf3e1;--card:#fff;--size:17px;--shadow:0 6px 22px rgba(25,46,48,.08)}}
@media(prefers-color-scheme:dark){{:root{{--paper:#111b19;--ink:#edf5f1;--green:#8edec2;--green-mid:#6ccaa8;--soft:#1d352e;--muted:#a9beb7;--line:#314942;--gold:#ffd284;--gold-soft:#352c1c;--card:#172521;--shadow:0 8px 26px rgba(0,0,0,.35)}}}}
*{{box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{background:var(--paper);color:var(--ink);font:var(--size)/1.78 -apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;max-width:780px;margin:auto;padding:0 clamp(14px,4.4vw,30px) 96px;overflow-wrap:anywhere}}
header,.bar,.actions,summary,.switch,.finder,.menus,.toolbar-row,.tool-btns{{display:flex;align-items:center}}
header,.actions,.toolbar-row{{justify-content:space-between}}
header{{padding:24px 0 12px;gap:12px}}
header small{{color:var(--green);font-size:13.5px;font-weight:650;letter-spacing:.2px;display:block}}
h1{{margin:2px 0 4px;font-size:clamp(23px,5vw,28px);line-height:1.3;letter-spacing:-.5px}}
.subtitle{{margin:0;color:var(--muted);font-size:13.5px;line-height:1.55}}
.head-actions{{display:flex;gap:8px;align-items:center;flex-shrink:0}}
h2{{font-size:16.5px;color:var(--green);margin:28px 0 0;line-height:1.55;padding-bottom:10px;border-bottom:2px solid var(--green);display:flex;align-items:baseline;flex-wrap:wrap;gap:8px}}
h2 span{{font-size:12.5px;color:var(--muted);font-weight:600;background:var(--soft);padding:1px 8px;border-radius:99px}}
h2 .sec-count{{font-style:normal;font-size:12.5px;color:var(--muted);font-weight:500;margin-left:auto}}
h4{{color:var(--green);font-size:15px;margin:0 0 6px;line-height:1.55}}
button,input,select{{min-width:0;min-height:42px;background:transparent;color:inherit;font:inherit;font-size:14.5px;border:1px solid var(--line);border-radius:10px;padding:5px 10px;cursor:pointer;transition:background .15s,border-color .15s,color .15s}}
button,select{{white-space:nowrap;touch-action:manipulation}}
button:hover{{border-color:var(--green)}}
button:focus-visible,summary:focus-visible,select:focus-visible,input:focus-visible{{outline:3px solid var(--gold);outline-offset:2px}}
option{{color:var(--ink);background:var(--paper)}}
nav{{position:sticky;top:0;z-index:5;background:var(--paper);padding:8px 0 10px;border-bottom:1px solid var(--line)}}
.menus,.finder{{gap:7px}}
.menus button{{border:0;padding:5px 8px;font-size:15.5px;font-weight:650;flex:1}}
.menus button:first-child{{flex:.72}}
.menus button[aria-pressed=true]{{background:var(--ink);color:var(--paper)}}
.rating{{position:relative;min-width:96px;display:flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:10px;min-height:42px;font-size:13.5px;font-weight:600;gap:3px;padding:0 8px}}
.rating:focus-within{{outline:2px solid var(--green)}}
.rating select{{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}}
.rating b,.number span{{color:var(--gold)}}
.rating.active{{color:var(--green);background:var(--soft);border-color:var(--green)}}
.rating::after{{content:"";width:6px;height:6px;border:solid var(--muted);border-width:0 1.5px 1.5px 0;transform:rotate(45deg);margin:-3px 0 0 2px}}
.finder{{margin-top:8px}}
input{{flex:1;cursor:text;font-size:15px;background:var(--card);padding:6px 11px}}
input::placeholder{{color:var(--muted)}}
#chapter{{max-width:40%;width:152px;text-overflow:ellipsis}}
.progress-wrap{{height:3px;background:var(--line);border-radius:99px;margin-top:8px;overflow:hidden}}
.progress-bar{{height:100%;width:0;background:var(--green);transition:width .25s ease}}
.actions{{font-size:13px;color:var(--muted);gap:8px;flex-wrap:wrap;margin:8px 0 2px}}
.actions button{{color:var(--green);font-weight:600;border:0;font-size:13.5px;padding:4px 2px;min-height:36px}}
.actions button[aria-pressed=true]{{text-decoration:underline;text-underline-offset:5px}}
.bar{{gap:14px}}
.note{{color:var(--muted);font-size:13.5px;margin:14px 0 4px;background:var(--soft);border-radius:10px;padding:10px 13px;line-height:1.65;border-left:3px solid var(--green)}}
.question{{border-bottom:1px solid var(--line);scroll-margin-top:138px}}
summary{{cursor:pointer;align-items:flex-start;list-style:none;line-height:1.58;padding:17px 0;font-weight:600;gap:10px}}
summary::-webkit-details-marker{{display:none}}
summary .q-title{{flex:1}}
.number{{font:700 13.5px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--muted);flex:0 0 30px;margin-top:2px}}
.number span{{display:block;line-height:1.05;font-size:12px}}
.done-badge{{display:none;font-size:11.5px;font-weight:650;color:var(--green);background:var(--soft);border-radius:99px;padding:2px 8px;flex-shrink:0;margin-top:3px}}
.question.done .done-badge{{display:inline-block}}
.question.done summary .q-title{{opacity:.84}}
summary i{{width:8px;height:8px;flex-shrink:0;border:solid var(--muted);border-width:0 1.6px 1.6px 0;transform:rotate(45deg);margin:8px 4px 0 0;transition:transform .16s}}
details[open] summary i{{transform:rotate(225deg);margin-top:12px}}
.answer{{padding:0 0 20px 0}}
.meta-row{{margin:0 0 8px}}
.cue{{color:var(--green);font-size:.91em;font-weight:650;border-left:3px solid var(--green);padding:2px 0 2px 11px;line-height:1.55}}
.toolbar-row{{gap:8px;flex-wrap:wrap;margin:6px 0 10px}}
.pace{{font-size:12.5px;color:var(--muted)}}
.tool-btns{{gap:6px}}
.mini-btn{{min-height:30px;font-size:12.5px;padding:2px 10px;border-radius:99px;color:var(--muted)}}
.mini-btn.active,.mini-btn[aria-pressed=true]{{background:var(--soft);color:var(--green);border-color:var(--green);font-weight:650}}
.switch{{gap:22px;border-bottom:1px solid var(--line);margin:0 0 14px}}
.switch button{{padding:6px 2px;border:0;border-radius:0;color:var(--muted);font-size:15px;min-height:38px}}
.switch button[aria-pressed=true]{{color:var(--green);font-weight:700;box-shadow:inset 0 -3px var(--green)}}
p{{margin:0 0 .85em}}
p:last-child{{margin-bottom:0}}
.oral,.pro{{line-height:1.86}}
.oral strong,.pro strong{{color:var(--ink);font-weight:700}}
code{{font:.88em/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--soft);padding:1px 5px;border-radius:5px;color:var(--ink)}}
aside.top-fu{{background:var(--soft);border-radius:12px;padding:13px 15px;margin:16px 0 2px;font-size:.93em;line-height:1.72}}
aside.top-fu b{{display:block;color:var(--green);margin-bottom:5px;line-height:1.5}}
.fu-item{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:13px 15px;margin-bottom:11px;font-size:.95em;line-height:1.75}}
.tip-box{{background:var(--gold-soft);border-left:3px solid var(--gold);border-radius:10px;padding:12px 14px;margin-top:14px;font-size:.93em;line-height:1.7}}
.tip-box b{{display:block;color:var(--gold);margin-bottom:4px;font-size:.95em}}
footer{{margin-top:42px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:13px;line-height:1.7}}
footer a{{color:var(--green);text-underline-offset:3px}}
#up{{position:fixed;bottom:max(18px,env(safe-area-inset-bottom));right:16px;width:44px;height:44px;border-radius:99px;font-size:19px;background:var(--ink);color:var(--paper);border:0;box-shadow:var(--shadow);z-index:6;display:flex;align-items:center;justify-content:center}}
#toast{{position:fixed;bottom:max(24px,env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);background:var(--ink);color:var(--paper);font-size:13.5px;padding:8px 16px;border-radius:99px;box-shadow:var(--shadow);z-index:10;opacity:0;pointer-events:none;transition:opacity .2s}}
#toast.show{{opacity:1}}
#nothing{{padding:38px 0;text-align:center;color:var(--muted)}}
.switch,.actions,nav,#font{{display:none}}
.ready .switch,.ready .actions{{display:flex}}
.ready nav,.ready #font{{display:block}}
.ready .question:not(.expert) .pro,.ready .expert .oral,.ready .recite:not(.revealed) .oral,.ready .recite:not(.revealed) .pro,.ready .recite:not(.revealed) .toolbar-row{{display:none}}
.recite:not(.revealed) .switch{{margin:6px 0 0;border:0;gap:10px}}
.recite:not(.revealed) .switch button{{box-shadow:none;color:var(--green);font-size:13.5px;padding:4px 11px;border:1px solid var(--line);border-radius:9px;min-height:34px}}
[hidden]{{display:none!important}}
@media(max-width:420px){{
  .menus,.finder{{gap:5px}}
  .menus button{{font-size:14px;padding:4px 3px}}
  .rating{{min-width:82px;font-size:13px}}
  .bar{{gap:10px}}
  .actions button{{font-size:13px}}
  .actions{{font-size:12px}}
  .switch{{gap:16px}}
  #chapter{{padding:5px;width:116px}}
  .pace{{font-size:12px}}
}}
</style>
</head>
<body>
<header>
  <div>
    <small>AI 应用开发工程师 · 面试冲刺</small>
    <h1>面试 200 题（2 分钟口述版）</h1>
    <p class="subtitle">100 道高频八股文 + 100 道高频项目问题 · 均含 {total_stars} 道 ★ 重点题 · 均值 {avg_chars} 字/题</p>
  </div>
  <div class="head-actions">
    <button type="button" id="font" aria-label="切换字号">Aa</button>
  </div>
</header>

<nav aria-label="筛选题目">
  <div class="menus">
    <button type="button" data-mode="all" aria-pressed="true">全部</button>
    <button type="button" data-mode="0" aria-pressed="false">八股文</button>
    <button type="button" data-mode="1" aria-pressed="false">项目问题</button>
    <label class="rating"><b id="mark">★</b><span id="ratingLabel">筛选</span>
      <select id="rating" aria-label="星标与进度筛选">
        <option value="all">全部题目</option>
        <option value="1">★ 星标重点</option>
        <option value="0">☆ 非星标</option>
        <option value="todo">○ 待练习</option>
        <option value="done">✓ 已掌握</option>
      </select>
    </label>
  </div>
  <div class="finder">
    <input type="search" id="search" placeholder="搜题号（如 72）、关键词或答案内容" aria-label="搜索题号、题目和答案">
    <select id="chapter" aria-label="按章节筛选"><option value="">全部章节</option></select>
  </div>
  <div class="progress-wrap" title="学习进度"><div class="progress-bar" id="progressBar"></div></div>
</nav>

<div class="actions">
  <span id="total" aria-live="polite"></span>
  <div class="bar">
    <button type="button" id="recall" aria-pressed="false">只看关键词</button>
    <button type="button" id="expand">全部展开</button>
  </div>
</div>

<noscript>当前页面支持直接点击展开每题口述答案；启用 JavaScript 可使用搜索、星标/进度筛选、只看关键词背诵模式。</noscript>

<p id="note" class="note"><strong>项目题示范说明：</strong>以下 100 道项目问题统一以「企业级多智能体知识库与业务流程助手平台」（LangGraph + YAML 配置工作流 + 混合 RAG + MCP/Skill + MySQL/Redis/Milvus/MinIO）作为示范背景。文中的架构参数、分工、故障细节和指标口径均为示范，面试前请务必替换为你的真实经历和可核对数字。</p>

<main>
{sec_html}
</main>

<div id="nothing" hidden>
  <p>没有匹配的题目，换个关键词或重置筛选试试。</p>
  <button type="button" id="clear">重置筛选</button>
</div>

<footer>
  <p>参考布局与交互设计：<a target="_blank" rel="noreferrer" href="https://liuyang-2024.github.io/ai-interview-200/">ai-interview-200</a>。本页升级为可直接开口作答的「2 分钟口述版 + 高频追问 + 进度打卡」。</p>
  <p>学习建议：先筛选「★ 星标重点」刷通高频题 → 开启「只看关键词」模拟面试张口脱稿说 2 分钟 → 用「标记已练」记录进度（数据保存在当前浏览器本地）。</p>
</footer>

<button type="button" id="up" aria-label="回到顶部" hidden>↑</button>
<div id="toast" role="status" aria-live="polite"></div>

<script>
const STORAGE_KEY='ai200_oral_done_v1';
const by=id=>document.getElementById(id);
const sections=[...document.querySelectorAll('main>section')];
const bank=[...document.querySelectorAll('.question')].map(el=>({{
  el,
  id:el.id,
  kind:el.dataset.type,
  star:el.dataset.star,
  number:+el.dataset.num,
  group:el.closest('section'),
  text:el.textContent.normalize('NFKC').toLowerCase()
}}));
const tabs=[...document.querySelectorAll('[data-mode]')];
const search=by('search'),chapter=by('chapter'),rating=by('rating');
let mode='all',recalling=false,visible=[],scale=0,toastTimer=null;
let doneSet=new Set();
try{{doneSet=new Set(JSON.parse(localStorage.getItem(STORAGE_KEY)||'[]'))}}catch{{}}

function saveDone(){{
  try{{localStorage.setItem(STORAGE_KEY,JSON.stringify([...doneSet]))}}catch{{}}
}}
function showToast(msg){{
  const t=by('toast');
  t.textContent=msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>t.classList.remove('show'),1800);
}}
function syncDoneUI(){{
  for(const q of bank){{
    const ok=doneSet.has(q.id);
    q.el.classList.toggle('done',ok);
    const btn=q.el.querySelector('.mark-btn');
    if(btn){{
      btn.setAttribute('aria-pressed',String(ok));
      btn.textContent=ok?'已练 ✓':'标记已练';
    }}
  }}
  const pct=Math.round(doneSet.size/bank.length*100);
  by('progressBar').style.width=pct+'%';
}}
function chapters(){{
  const prev=chapter.value;
  chapter.replaceChildren(new Option('全部章节',''));
  for(const sec of sections){{
    if(mode==='all'||sec.dataset.type===mode){{
      const label=sec.querySelector('h2').childNodes[1].textContent.trim();
      const prefix=mode==='all'?(sec.dataset.type==='0'?'[八] ':'[项] '):'';
      chapter.add(new Option(prefix+label,sec.id));
    }}
  }}
  chapter.value=[...chapter.options].some(o=>o.value===prev)?prev:'';
}}
function updateExpand(){{
  const allOpen=visible.length&&visible.every(q=>q.el.open);
  by('expand').textContent=allOpen?'全部收起':'全部展开';
}}
function showView(el,view,show=true){{
  el.classList.toggle('expert',show&&view==='pro');
  el.classList.toggle('revealed',show);
  for(const btn of el.querySelectorAll('[data-view]')){{
    const isPro=btn.dataset.view==='pro';
    const label=isPro?btn.textContent.replace(/^查看/,''):'2 分钟口述版';
    btn.setAttribute('aria-pressed',String(show&&btn.dataset.view===view));
    btn.textContent=(show?'':'查看')+label;
  }}
}}
function apply(reset=true){{
  const raw=search.value.trim().normalize('NFKC').toLowerCase();
  const terms=raw?raw.split(/\\s+/):[];
  const matches=bank.filter(q=>{{
    if(mode!=='all'&&q.kind!==mode)return false;
    if(chapter.value&&q.group.id!==chapter.value)return false;
    return terms.every(t=>{{
      const n=t.match(/^(?:第|#)?(\\d{{1,3}})(?:题)?$/);
      if(n&&+n[1]>=1&&+n[1]<=100)return q.number===+n[1];
      return q.text.includes(t);
    }});
  }});
  const marked=matches.filter(q=>q.star==='1').length;
  const doneCount=matches.filter(q=>doneSet.has(q.id)).length;
  const todoCount=matches.length-doneCount;
  const labels=[
    '全部题目  '+matches.length,
    '★ 星标重点  '+marked,
    '☆ 非星标  '+(matches.length-marked),
    '○ 待练习  '+todoCount,
    '✓ 已掌握  '+doneCount
  ];
  labels.forEach((lbl,i)=>rating.options[i].textContent=lbl);
  const rv=rating.value;
  by('mark').textContent=rv==='0'?'☆':rv==='done'?'✓':rv==='todo'?'○':'★';
  by('ratingLabel').textContent=rv==='0'?'非星标':rv==='1'?'星标':rv==='done'?'已练':rv==='todo'?'待练':'筛选';
  rating.parentElement.classList.toggle('active',rv!=='all');
  visible=matches.filter(q=>{{
    if(rv==='all')return true;
    if(rv==='1'||rv==='0')return q.star===rv;
    if(rv==='done')return doneSet.has(q.id);
    if(rv==='todo')return !doneSet.has(q.id);
    return true;
  }});
  const current=new Set(visible);
  const groups=new Set(visible.map(q=>q.group));
  for(const q of bank)q.el.hidden=!current.has(q);
  for(const g of sections)g.hidden=!groups.has(g);
  for(const btn of tabs)btn.setAttribute('aria-pressed',String(btn.dataset.mode===mode));
  by('total').textContent=visible.length+' 题 · 已练 '+doneSet.size+'/'+bank.length;
  by('nothing').hidden=!!visible.length;
  by('expand').hidden=by('recall').hidden=!visible.length;
  const firstProject=visible.find(q=>q.kind==='1');
  by('note').hidden=!firstProject;
  if(firstProject)firstProject.group.before(by('note'));
  if(reset){{
    if(!recalling&&visible.length&&!visible.some(q=>q.el.open))visible[0].el.open=true;
    window.scrollTo(0,0);
  }}
  updateExpand();
}}
tabs.forEach(btn=>btn.onclick=()=>{{mode=btn.dataset.mode;chapters();apply()}});
search.oninput=()=>apply();
chapter.onchange=rating.onchange=()=>apply();
by('clear').onclick=()=>{{mode='all';search.value='';rating.value='all';chapters();apply()}};
by('expand').onclick=()=>{{
  const target=!visible.every(q=>q.el.open);
  for(const q of visible)q.el.open=target;
  updateExpand();
}};
by('recall').onclick=()=>{{
  recalling=!recalling;
  by('recall').setAttribute('aria-pressed',String(recalling));
  by('recall').textContent=recalling?'恢复答案':'只看关键词';
  for(const {{el}} of bank){{
    el.classList.toggle('recite',recalling);
    showView(el,'oral',!recalling);
    el.open=recalling;
  }}
  if(!recalling&&visible.length)visible[0].el.open=true;
  updateExpand();
}};
document.querySelector('main').addEventListener('click',async e=>{{
  const viewBtn=e.target.closest('[data-view]');
  if(viewBtn){{
    showView(viewBtn.closest('details'),viewBtn.dataset.view);
    return;
  }}
  const doneBtn=e.target.closest('[data-done]');
  if(doneBtn){{
    const id=doneBtn.dataset.done;
    if(doneSet.has(id))doneSet.delete(id);else doneSet.add(id);
    saveDone();
    syncDoneUI();
    apply(false);
    return;
  }}
  const copyBtn=e.target.closest('[data-copy]');
  if(copyBtn){{
    const el=by(copyBtn.dataset.copy);
    const title=el.querySelector('.q-title').textContent.trim();
    const paras=[...el.querySelectorAll('.oral>p')].map(p=>p.textContent.trim()).join('\\n\\n');
    const text=title+'\\n\\n'+paras;
    try{{
      await navigator.clipboard.writeText(text);
      showToast('已复制口述稿');
    }}catch{{
      const ta=document.createElement('textarea');
      ta.value=text;document.body.appendChild(ta);ta.select();
      document.execCommand('copy');ta.remove();
      showToast('已复制口述稿');
    }}
  }}
}});
document.addEventListener('toggle',e=>{{if(e.target.matches('.question'))updateExpand()}},true);
by('font').onclick=()=>{{scale=(scale+1)%3;document.documentElement.style.setProperty('--size',[16.5,18.5,20.5][scale]+'px')}};
by('up').onclick=()=>window.scrollTo(0,0);
window.addEventListener('scroll',()=>by('up').hidden=scrollY<500,{{passive:true}});
syncDoneUI();
chapters();
bank[0].el.open=true;
apply(false);
document.body.classList.add('ready');
</script>
</body>
</html>
"""


def main() -> None:
    fundamentals = load_batch(FUNDAMENTALS_FILES, 0)
    projects = load_batch(PROJECT_FILES, 1)
    html_text = build_html(fundamentals, projects)
    OUT_HTML.write_text(html_text, encoding="utf-8")
    all_items = fundamentals + projects
    chars = [count_spoken_chars(x["oral_paragraphs"]) for x in all_items]
    print(f"OK: Generated {OUT_HTML} ({len(html_text):,} chars)")
    print(f"Counts: fundamentals={len(fundamentals)}, projects={len(projects)}, stars={sum(1 for x in all_items if x['star'])}")
    print(f"Spoken length: min={min(chars)}, avg={sum(chars)//len(chars)}, max={max(chars)}")


if __name__ == "__main__":
    main()
