"""§17.9 보충: local HTML page for the human check of 100 sampled videos.

The page shows the same inputs the AI sees (date, title, tags, description first 1,500 chars) and
the same rules text as ``prompts/youtube-predictions-v2.md``, never an AI label. Answers autosave
in the browser and export as CSV; ``read_answers`` validates that CSV. The page holds YouTube
titles and ids, so it stays local (not published, not committed) and is deleted by 2027-01-06.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from housing_workbench import youtube_forecast_labels as yl

FIELDS = ["video_id", "is_forecast", "region", "direction", "stance", "watched", "differs", "memo"]


def _rules() -> str:
    text = yl.prompt_blocks()["system"]
    start = text.index("[1. is_forecast")
    end = text.index("[4. horizon_months")
    stance = text[text.index("[6. stance") : text.index("[7. speaker")]
    return text[start:end] + stance


def render(sample: pd.DataFrame, *, storage_key: str = "yt-watch-v1") -> str:
    items = [
        {
            "n": i,
            "id": r["video_id"],
            "date": r["published"],
            "title": r["title"],
            "tags": r["tags"],
            "desc": r["description"],
        }
        for i, r in enumerate(sample.to_dict("records"), 1)
    ]
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    page = _TEMPLATE.replace("__RULES__", html.escape(_rules()))
    page = page.replace("__KEY__", storage_key).replace("__N__", str(len(items)))
    return page.replace("__DATA__", data)


def write(sample: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(sample), encoding="utf-8")
    return path


def read_answers(path: Path, sample_ids: list[str]) -> pd.DataFrame:
    """Validate the exported CSV against the drawn sample and the label enums."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if list(frame.columns[: len(FIELDS)]) != FIELDS:
        raise ValueError(f"열이 다릅니다: {list(frame.columns)}")
    extra = set(frame["video_id"]) - set(sample_ids)
    if extra:
        raise ValueError(f"표본에 없는 영상 {len(extra)}개")
    allowed = {
        "is_forecast": {"", "O", "X"},
        "region": {"", *yl.REGIONS},
        "direction": {"", *yl.DIRECTIONS},
        "stance": {"", *yl.STANCES},
        "watched": {"", "1"},
        "differs": {"", "1"},
    }
    for col, ok in allowed.items():
        bad = set(frame[col]) - ok
        if bad:
            raise ValueError(f"{col}에 허용되지 않는 값: {sorted(bad)}")
    done = frame["is_forecast"].ne("")
    incomplete = (
        done
        & frame["is_forecast"].eq("O")
        & (frame["region"].eq("") | frame["direction"].eq("") | frame["stance"].eq(""))
    )
    frame["complete"] = done & ~incomplete
    return frame


_TEMPLATE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>유튜브 예측 검토</title>
<style>
:root{--bg:#f7f6f2;--card:#fff;--ink:#1d1d1b;--muted:#6b6a64;--line:#dedcd4;--accent:#1f5f8b;--on:#1f5f8b;--onink:#fff;--warn:#a4441c}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161615;--card:#20201e;--ink:#ecebe6;--muted:#a3a29b;--line:#3a3935;--accent:#7fb6dc;--on:#7fb6dc;--onink:#111;--warn:#f0a070}}
:root[data-theme="dark"]{--bg:#161615;--card:#20201e;--ink:#ecebe6;--muted:#a3a29b;--line:#3a3935;--accent:#7fb6dc;--on:#7fb6dc;--onink:#111;--warn:#f0a070}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:17px;margin:0}.bar{flex:1;min-width:120px;height:8px;background:var(--line);border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:var(--accent)}
button,select{font:inherit}button.tool{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:6px;padding:5px 10px;cursor:pointer}
main{max-width:860px;margin:0 auto;padding:12px 16px 80px}details.rules{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin-bottom:12px}
details.rules pre{white-space:pre-wrap;font:13px/1.5 inherit;margin:8px 0 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0}
.card.done{border-left:5px solid var(--accent)}.meta{color:var(--muted);font-size:13px;display:flex;gap:10px;flex-wrap:wrap}
.title{font-weight:650;font-size:16px;margin:4px 0}.desc{white-space:pre-wrap;max-height:220px;overflow:auto;background:var(--bg);border-radius:6px;padding:8px;font-size:13.5px}
.row{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px}.row b{min-width:64px;font-size:13px;color:var(--muted);font-weight:600}
.seg button{border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:6px;padding:4px 10px;cursor:pointer}
.seg button.on{background:var(--on);color:var(--onink);border-color:var(--on)}
.sub{display:none}.card.yes .sub{display:block}a{color:var(--accent)}label{font-size:13.5px;margin-right:10px}
textarea{width:100%;min-height:34px;font:inherit;font-size:13.5px;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px}
.warn{color:var(--warn);font-size:12.5px}.hide{display:none}
</style></head><body>
<header><h1>유튜브 예측 검토 (__N__개)</h1><div class="bar"><i id="prog"></i></div><span id="count"></span>
<label><input type="checkbox" id="onlyTodo"> 미완료만</label>
<button class="tool" id="export">CSV 내보내기</button></header>
<main>
<p class="meta">AI와 같은 입력(게시일·제목·태그·설명란 앞 1,500자)만 보고 판정합니다. 영상을 열어 봤다면 "영상 확인", 영상 주장이 글과 다르면 "영상과 다름"을 표시하세요. 입력은 이 브라우저에 자동 저장되고, 다 하면 CSV를 내보내 주세요. 이 파일은 공유하지 말고 2027-01-06까지 지웁니다.</p>
<details class="rules"><summary>판정 기준 (AI 프롬프트와 같은 문장)</summary><pre>__RULES__</pre></details>
<div id="list"></div></main>
<script>
const ITEMS=__DATA__;const KEY="__KEY__";
const REG=["서울","서울_구","수도권","전국_불명","기타지역"],DIR=["상승","하락","보합"],ST=["단정","조건부"];
let S={};try{S=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){S={}}
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}}
function st(id){return S[id]||(S[id]={is_forecast:"",region:"",direction:"",stance:"",watched:"",differs:"",memo:""})}
function complete(a){return a.is_forecast==="X"||(a.is_forecast==="O"&&a.region&&a.direction&&a.stance)}
function seg(id,field,opts){const d=document.createElement("span");d.className="seg";opts.forEach(o=>{const b=document.createElement("button");b.type="button";b.textContent=o;b.dataset.v=o;b.onclick=()=>{const a=st(id);a[field]=a[field]===o?"":o;save();paint(id)};d.appendChild(b)});d.dataset.field=field;return d}
function row(label,el){const r=document.createElement("div");r.className="row";const b=document.createElement("b");b.textContent=label;r.append(b,el);return r}
const cards={};
ITEMS.forEach(it=>{const c=document.createElement("div");c.className="card";
const m=document.createElement("div");m.className="meta";m.innerHTML=`<span>#${it.n}</span><span>${it.date}</span>`;
const a=document.createElement("a");a.href="https://www.youtube.com/watch?v="+encodeURIComponent(it.id);a.target="_blank";a.rel="noopener";a.textContent="영상 열기";m.appendChild(a);
const t=document.createElement("div");t.className="title";t.textContent=it.title;
const tg=document.createElement("div");tg.className="meta";tg.textContent="태그: "+it.tags;
const d=document.createElement("div");d.className="desc";d.textContent=it.desc;
const sub=document.createElement("div");sub.className="sub";
sub.append(row("지역",seg(it.id,"region",REG)),row("방향",seg(it.id,"direction",DIR)),row("단정성",seg(it.id,"stance",ST)));
const w=document.createElement("div");w.className="row";
[["watched","영상 확인"],["differs","영상과 다름"]].forEach(([f,l])=>{const lab=document.createElement("label");const cb=document.createElement("input");cb.type="checkbox";cb.dataset.field=f;cb.onchange=()=>{st(it.id)[f]=cb.checked?"1":"";save();paint(it.id)};lab.append(cb," "+l);w.appendChild(lab)});
const memo=document.createElement("textarea");memo.placeholder="메모 (선택)";memo.oninput=()=>{st(it.id).memo=memo.value;save();progress()};
const warn=document.createElement("div");warn.className="warn";
c.append(m,t,tg,d,row("예측인가",seg(it.id,"is_forecast",["O","X"])),sub,w,memo,warn);
document.getElementById("list").appendChild(c);cards[it.id]={c,memo,warn};paint(it.id)});
function paint(id){const a=st(id),k=cards[id];k.c.querySelectorAll(".seg").forEach(s=>{const f=s.dataset.field;s.querySelectorAll("button").forEach(b=>b.classList.toggle("on",a[f]===b.dataset.v))});
k.c.querySelectorAll("input[type=checkbox]").forEach(cb=>cb.checked=a[cb.dataset.field]==="1");k.memo.value=a.memo;
k.c.classList.toggle("yes",a.is_forecast==="O");k.c.classList.toggle("done",!!complete(a));
k.warn.textContent=a.is_forecast==="O"&&!complete(a)?"지역·방향·단정성을 모두 고르세요":"";progress()}
function progress(){const n=ITEMS.filter(it=>complete(st(it.id))).length;document.getElementById("count").textContent=`${n}/${ITEMS.length}`;document.getElementById("prog").style.width=(100*n/ITEMS.length)+"%";filter()}
function filter(){const only=document.getElementById("onlyTodo").checked;ITEMS.forEach(it=>{const k=cards[it.id];if(k)k.c.classList.toggle("hide",only&&!!complete(st(it.id)))})}
document.getElementById("onlyTodo").onchange=filter;
document.getElementById("export").onclick=()=>{const F=["video_id","is_forecast","region","direction","stance","watched","differs","memo"];
const q=v=>'"'+String(v).replace(/"/g,'""')+'"';const lines=[F.join(",")];
ITEMS.forEach(it=>{const a=st(it.id);const r=a.is_forecast==="O"?a:{...a,region:"",direction:"",stance:""};lines.push([it.id,r.is_forecast,r.region,r.direction,r.stance,r.watched,r.differs,r.memo].map(q).join(","))});
const blob=new Blob(["﻿"+lines.join("\n")],{type:"text/csv;charset=utf-8"});const u=URL.createObjectURL(blob);const l=document.createElement("a");l.href=u;l.download="youtube_watch_answers.csv";l.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
</script></body></html>
"""
