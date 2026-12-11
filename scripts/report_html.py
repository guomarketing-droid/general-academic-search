#!/usr/bin/env python3
"""
自包含可筛选 HTML 文献报告（Benchmark 设计令牌同款配色；内嵌 JSON+原生 JS 筛选器）
作为第三种导出格式：docx 交付 / csv 数据 / html 交互
"""
import json
import time
import html as _h
from pathlib import Path
from collections import Counter

TPL = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<style>
:root{--bg:#faf9f5;--card:#fff;--border:#e8e6dc;--text:#141413;--muted:#b0aea5;--accent:#d97757;--hd:#141413;--hdt:#faf9f5}
*{box-sizing:border-box}body{font-family:Georgia,'Times New Roman','宋体',serif;background:var(--bg);color:var(--text);margin:0;padding:24px}
h1{font-size:22px;margin:0 0 4px}.meta{color:var(--muted);font-size:12px;margin-bottom:18px}
.bar{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0;padding:12px;background:var(--card);border:1px solid var(--border);border-radius:6px}
select,input{font:inherit;padding:5px 9px;border:1px solid var(--border);border-radius:5px;background:#fff}
input{flex:1;min-width:180px}
table{width:100%;border-collapse:collapse;background:var(--card);font-size:13px}
th{background:var(--hd);color:var(--hdt);text-align:left;padding:9px 10px;font-weight:500}
td{border:1px solid var(--border);padding:7px 10px;vertical-align:middle}
tr:nth-child(even) td{background:#faf9f5}
tr:hover td{background:rgba(217,119,87,.06)}
a{color:#1f4e79}
.ifb{color:var(--accent);white-space:nowrap;font-size:12px}
.abs{color:#555;font-size:12px;margin-top:4px;max-width:640px}
.zh{color:#7a4a00;font-size:12px;margin-top:3px;max-width:640px}
.cnt{font-size:12px;color:var(--muted);margin:8px 0}
</style>
</head>
<body>
<h1>__TITLE__</h1>
<div class="meta">__META__ · general-academic-search v2.9</div>
<div class="bar">
<select id="fYear"><option value="">全部年份</option></select>
<select id="fSrc"><option value="">全部来源</option></select>
<select id="fType"><option value="">全部证据类型</option></select>
<input id="fQ" placeholder="标题/期刊/作者 关键词…">
</div>
<div class="cnt" id="cnt"></div>
<table><thead><tr><th style="width:46%">标题 / 摘要</th><th>期刊 / IF</th><th>年份</th><th>证据类型</th><th>来源</th></tr></thead>
<tbody id="tb"></tbody></table>
<script>
const D=__DATA__;
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function fill(sel,vals){vals.sort().reverse().forEach(v=>{const o=document.createElement('option');o.value=o.textContent=v;sel.appendChild(o);});}
fill(fYear,[...new Set(D.map(x=>x.year).filter(Boolean))]);
fill(fSrc,[...new Set(D.map(x=>x.source))]);
fill(fType,[...new Set(D.map(x=>x.ev).filter(Boolean))]);
function ev(p){const t=(p.publication_type||'')+(p.keywords||'');if(/meta/i.test(t))return'Meta分析';if(/systematic/i.test(t))return'系统综述';if(/randomized|clinical trial/i.test(t))return'RCT';if(/guideline/i.test(t))return'指南';return p.is_core?'核心期刊':'研究/其他';}
function row(p){return `<tr><td><a href="${esc(p.url)}" target="_blank">${esc(p.title)}</a>${p.abstract?`<div class="abs">${esc(p.abstract.slice(0,220))}…</div>`:''}${p.zh?`<div class="zh">中文编译：${esc(p.zh)}</div>`:''}</td><td>${esc((p.venue||'').slice(0,30))}${p.ifb?`<div class="ifb">${esc(p.ifb)}</div>`:''}</td><td>${esc(p.year)}</td><td>${esc(p.ev)}</td><td>${esc(p.source)}</td></tr>`;}
function apply(){
 const y=fYear.value,s=fSrc.value,t=fType.value,q=fQ.value.trim().toLowerCase();
 const out=D.map(p=>({...p,ev:ev(p)})).filter(p=>(!y||String(p.year)===y)&&(!s||p.source===s)&&(!t||p.ev===t)&&(!q||(p.title+' '+(p.venue||'')+' '+(p.authors||[]).join(' ')).toLowerCase().includes(q)));
 tb.innerHTML=out.map(row).join('');cnt.textContent=`${out.length} / ${D.length} 篇`;}
[fYear,fSrc,fType,fQ].forEach(x=>x.addEventListener('input',apply));apply();
</script>
</body></html>"""

def generate_html(query, zh_papers, en_papers, meta, out_dir):
    allp = zh_papers + en_papers
    try:
        from if_helper import badge
    except Exception:
        badge = lambda v: ""
    rows = []
    for p in allp:
        if not p.get('title'):
            continue
        k = str(p.get('pmid') or p.get('doi') or '')
        rows.append({
            'title': p['title'], 'authors': p.get('authors') or [], 'year': p.get('year'),
            'venue': p.get('venue') or '', 'source': p.get('source') or '',
            'publication_type': p.get('publication_type') or '', 'keywords': p.get('keywords') or '',
            'abstract': p.get('abstract') or '', 'url': p.get('url') or '', 'is_core': bool(p.get('is_core')),
            'ifb': badge(p.get('venue') or ''),
            'zh': (meta.get('translations') or {}).get(k, ''),
        })
    src_c = Counter(p.get('source') for p in allp)
    title = f"文献检索报告：{query}"
    meta_line = f"{time.strftime('%Y-%m-%d %H:%M')} · {meta.get('mode','')}模式 · {len(allp)} 篇（" + "、".join(f"{s} {n}" for s, n in src_c.most_common(4)) + "）"
    page = (TPL.replace("__TITLE__", _h.escape(title))
               .replace("__META__", _h.escape(meta_line))
               .replace("__DATA__", json.dumps(rows, ensure_ascii=False)))
    out = Path(out_dir) / f"{query.replace(' ', '_')[:40]}_交互版_{time.strftime('%m%d')}.html"
    out.write_text(page, encoding="utf-8")
    return str(out)

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    d = json.loads(Path(args.input).read_text(encoding="utf-8"))
    zh, en = d.get("zh_papers", []), d.get("en_papers", [])
    print(generate_html(d.get("query", "results"), zh, en, {}, str(Path(args.input).parent / "exports")))
