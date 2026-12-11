#!/usr/bin/env python3
"""
查询报告生成器：每次检索自动产出 md 报告（与 CSV 文献清单构成双交付物）
报告结构：检索概要 → 策略与来源 → 结果统计 → 质量闸 → 重点文献TOP5 → 全文获取 → 下一步建议 → 附录
"""

import re
import time
import json
from pathlib import Path
from collections import Counter

def summarize_topics(papers, n_topics=5, per_topic=2):
    """主题聚类综述：关键词频次定主题锚，每主题取代表文献+结论句（规则式，无LLM依赖）"""
    kw_papers = {}
    for p in papers:
        kws = [k.strip() for k in re.split(r'[;；]', p.get('keywords') or '') if k.strip() and len(k.strip()) >= 2]
        for k in kws:
            kw_papers.setdefault(k, []).append(p)
    stop = {'humans', 'animals', 'china', '中国', 'review', 'male', 'female', 'adult'}
    ranked = sorted(kw_papers.items(), key=lambda x: -len(x[1]))
    topics, used = [], set()
    for kw, plist in ranked:
        if kw.lower() in stop or len(topics) >= n_topics:
            continue
        reps = sorted([p for p in plist if id(p) not in used], key=lambda p: -paper_score(p)[0])[:per_topic]
        if not reps:
            continue
        used.update(id(p) for p in reps)
        topics.append((kw, len(plist), reps))
    return topics

def conclusion_sentence(paper):
    """从摘要提取结论句：中文'结论/综上所述'后；英文 CONCLUSIONS: 后；兜底摘要前150字"""
    ab = paper.get('abstract') or ''
    if not ab:
        return ''
    m = re.search(r'(结论[：:]?|综上所述)(.{0,200}?)。', ab)
    if m:
        s = m.group(2).strip()
        return (s[:180] + '…') if len(s) > 180 else s
    # 中文兜底：含"表明/显示/提示"的句子
    for sent in re.split(r'[。；]', ab):
        if any(k in sent for k in ('表明', '显示', '提示')) and 15 < len(sent) < 200:
            return sent.strip()
    m = re.search(r'CONCLUSIONS?:\s*([^.]{0,180})', ab, re.I)
    if m:
        return m.group(1).strip()[:180]
    return ab[:150]

def add_hyperlink(paragraph, url, text, font_size=None, bold=False):
    from docx.shared import Pt as _Pt
    if font_size is None:
        font_size = _Pt(11 if bold else 9.5)
    """docx 真超链接（外部关系+XML），路径用 as_uri() 保证中文路径可打开"""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hl = OxmlElement('w:hyperlink')
    hl.set(qn('r:id'), r_id)
    run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    color = OxmlElement('w:color'); color.set(qn('w:val'), '1F4E79'); rPr.append(color)
    u = OxmlElement('w:u'); u.set(qn('w:val'), 'single'); rPr.append(u)
    sz = OxmlElement('w:sz'); sz.set(qn('w:val'), str(int(font_size.pt * 2))); rPr.append(sz)
    if bold:
        b = OxmlElement('w:b'); rPr.append(b)
    rf = OxmlElement('w:rFonts'); rf.set(qn('w:ascii'), 'Times New Roman'); rf.set(qn('w:eastAsia'), '宋体'); rPr.append(rf)
    run.append(rPr)
    t = OxmlElement('w:t'); t.text = text; run.append(t)
    hl.append(run)
    paragraph._p.append(hl)
    return hl

EVIDENCE_WEIGHT = [
    (('meta-analysis', 'meta分析', '荟萃分析'), 1.0, 'Meta分析'),
    (('systematic review', '系统综述', '系统评价'), 0.95, '系统综述'),
    (('randomized controlled trial', '随机对照', 'rct'), 0.9, 'RCT'),
    (('guideline', '指南', '共识'), 0.85, '指南/共识'),
    (('review', '综述'), 0.6, '综述'),
    (('clinical trial',), 0.7, '临床试验'),
]
OTHER_WEIGHT = 0.3

def evidence_info(paper):
    """从 publication_type/keywords/title 推断证据等级"""
    text = ' '.join(str(paper.get(k) or '') for k in ('publication_type', 'keywords', 'title')).lower()
    for keys, weight, label in EVIDENCE_WEIGHT:
        if any(k in text for k in keys):
            return weight, label
    return OTHER_WEIGHT, None

TOP_JOURNALS = ('new england journal', 'nejm', 'the lancet', 'lancet', 'jama', 'british medical journal',
                 'annals of internal medicine', 'nature', 'cell', 'bmj', 'european heart journal',
                 'journal of clinical oncology', 'the lancet. diabetes')

def journal_authority(paper):
    """期刊权威度：IF 查表分档（JCR2025 表 22643 刊）优先，未收录走兜底"""
    try:
        from if_helper import authority_score
        s = authority_score(paper.get('venue') or '')
        if s is not None:
            return s
    except Exception:
        pass
    venue = (paper.get('venue') or '').lower()
    if any(t in venue for t in TOP_JOURNALS):
        return 1.0
    if paper.get('source') == 'PubMed':
        return 0.6
    return 0.3

def is_milestone(paper):
    """里程碑研究：国际顶刊 × 高等级证据（RCT/Meta/SR）"""
    venue = (paper.get('venue') or '').lower()
    ev_w, _ = evidence_info(paper)
    return any(t in venue for t in TOP_JOURNALS) and ev_w >= 0.9

def paper_score(paper):
    """重点文献评分（修复英文文献结构性低估：PubMed 无引用字段按证据等级补偿）"""
    ev_w, ev_label = evidence_info(paper)
    citations = paper.get('citations') or 0
    cit_score = min(citations / 50, 1.0) if citations > 0 else ev_w * 0.8
    year = paper.get('year') or 0
    recency = 1.0 if year >= 2024 else (0.7 if year >= 2020 else (0.4 if year else 0.2))
    jauth = journal_authority(paper)
    score = round((cit_score * 0.3 + ev_w * 0.3 + recency * 0.2 + jauth * 0.2) * 100)
    if is_milestone(paper):
        score = min(100, score + 8)
    return score, ev_label

def top_papers(papers, n=5):
    """TOP N 重点文献 + 推荐理由"""
    scored = []
    for p in papers:
        if not p.get('title'):
            continue
        score, ev_label = paper_score(p)
        reasons = []
        if ev_label:
            reasons.append(ev_label)
        if (p.get('citations') or 0) >= 20:
            reasons.append(f"被引{p['citations']}次")
        elif (p.get('citations') or 0) > 0:
            reasons.append(f"被引{p['citations']}次")
        if p.get('is_core'):
            reasons.append('核心期刊')
        if (p.get('year') or 0) >= 2025:
            reasons.append('最新研究')
        if p.get('pmid'):
            reasons.append(f"PMID:{p['pmid']}")
        try:
            from if_helper import badge
            _b = badge(p.get('venue') or '')
            if _b != 'IF未收录':
                reasons.append(_b)
        except Exception:
            pass
        if any(t in (p.get('venue') or '').lower() for t in TOP_JOURNALS):
            reasons.append('国际顶刊')
        scored.append((score, p, '、'.join(reasons) or '主题相关'))
    scored.sort(key=lambda x: -x[0])
    return scored[:n]

def _fmt_dist(counter, top=8):
    total = sum(counter.values())
    rows = counter.most_common(top)
    other = total - sum(v for _, v in rows)
    lines = [f"| {k or '未知'} | {v} | {100*v//max(1,total)}% |" for k, v in rows]
    if other > 0:
        lines.append(f"| 其他 | {other} | {100*other//max(1,total)}% |")
    return lines

def generate_report(query, zh_papers, en_papers, meta, out_dir):
    """
    meta 需含: mode, duration, en_query, wanfang_calls, quality_stats, export_files, json_file
    返回报告路径
    """
    all_papers = zh_papers + en_papers
    ts = time.strftime('%Y-%m-%d %H:%M')

    src_counter = Counter(p.get('source', '未知') for p in all_papers)
    year_counter = Counter(str(p.get('year') or '未知') for p in all_papers)
    ev_counter = Counter()
    for p in all_papers:
        _, label = evidence_info(p)
        ev_counter[label or '原始研究/其他'] += 1
    n_core = sum(1 for p in all_papers if p.get('is_core'))
    n_pmid = sum(1 for p in all_papers if p.get('pmid'))


    q = meta.get('quality_stats', {})
    dropped = q.get('dropped', {})

    L = []
    L.append(f"# 文献检索报告：{query}\n")
    L.append(f"> 生成时间 {ts} · general-academic-search v2.2 · {meta.get('mode','')}模式 · 耗时 {meta.get('duration','?')}s\n")
    L.append("> **本次交付 2 份文件**：本报告（过程与结论）+ 文献清单 CSV（`附录` 有全格式清单）。报告看结论，CSV 看明细。\n")

    # 检索目标（按模式推断，帮助用户确认本次检索方向是否正确）
    goal = ("医学循证检索：优先 RCT/Meta/系统综述/指南等高级别证据，服务临床决策或证据梳理"
            if meta.get('mode') == 'pharma' else
            "全科文献调研：全学科覆盖，兼顾中外文，服务课题调研或行业研究")
    L.append(f"\n## 一、检索概要\n")
    L.append(f"- **检索目标**：{goal}")
    L.append(f"- **检索词**：{query}" + (f" → 英文 `{meta['en_query']}`" if meta.get('en_query') and meta['en_query'] != query else "（中英同词）"))
    L.append("\n| 项目 | 数值 |")
    L.append("|---|---|")
    L.append(f"| 命中文献总数 | **{len(all_papers)} 篇**（中文 {len(zh_papers)} / 英文 {len(en_papers)}）|")
    if n_pmid:
        L.append(f"| 含 PMID（可溯源） | {n_pmid} 篇 |")
    if n_core:
        L.append(f"| 核心期刊 | {n_core} 篇 |")

    L.append("\n## 二、检索策略与来源\n")
    if meta.get('mode') == 'pharma':
        L.append("- 英文主力：**PubMed 循证分维度**（RCT 40% → Meta/系统综述 30% → 指南 15% → 综合补充），10 年回溯")
        L.append("- 中文主力：**万方数据**（中华医学会系列独家刊 + 学位论文，期刊:学位论文 ≈ 7:3）")
        L.append("- DOI 校验补充：Crossref")
        L.append("- 跳过：百度学术（医学模式）、arXiv（医学无预印本价值）")
    else:
        L.append("- 英文：OpenAlex（全学科覆盖）→ Semantic Scholar → arXiv（预印本）")
        L.append("- 中文：百度学术 → 万方 → Crossref（DOI 校验）")
    zh_expr = meta.get('zh_query') or ''
    en_label = 'PubMed' if meta.get('mode') == 'pharma' else 'OpenAlex'
    yr = meta.get('years', 10)
    this_year = time.localtime().tm_year
    L.append(f"{chr(10)}**实际检索式**{chr(10)}")
    if zh_expr:
        L.append(f'- 中文·万方：`{zh_expr}`')
    L.append(f"- 英文·{en_label}：`{meta.get('en_query', '')}`")
    L.append(f'- 年份限定：{this_year - yr + 1}-{this_year}（近 {yr} 年）')
    L.append(f"\n| 来源 | 篇数 | 占比 |\n|---|---|---|")
    L.extend(_fmt_dist(src_counter))

    L.append("\n## 三、结果统计\n")
    L.append("**年份分布（Top）**\n")
    L.append("| 年份 | 篇数 | 占比 |\n|---|---|---|")
    L.extend(_fmt_dist(year_counter, 6))
    L.append("\n**证据类型分布**\n")
    L.append("| 证据类型 | 篇数 |\n|---|---|")
    for k, v in ev_counter.most_common():
        L.append(f"| {k} | {v} |")

    # 四、文献内容综述（AI 关键词聚类+摘要结论）
    tops = top_papers(all_papers, 5)
    topics = summarize_topics(all_papers)
    L.append("\n## 四、文献内容综述\n")
    if meta.get('ai_summary'):
        for _para in meta['ai_summary'].split("\n\n"):
            _para = _para.strip()
            if _para:
                L.append(_para)
                L.append("")
    else:
        L.append("> 由智能体基于文献关键词聚类与摘要结论自动生成，帮助快速把握检索结果的主要研究方向与观点。")
    zh_top = sum(1 for p in all_papers if any('一' <= c <= '鿿' for c in (p.get('title') or '')))
    if not meta.get('ai_summary'):
        L.append(f"**总览**：本批文献共 {len(all_papers)} 篇（中文 {zh_top} / 外文 {len(all_papers)-zh_top}），"
                 f"以近三年研究为主体，证据类型覆盖 " + "、".join(f"{k} {v} 篇" for k, v in ev_counter.most_common(3)) +
                 "。以下按研究主题归纳主要发现。")
        if topics:
            for ti, (kw, n, reps) in enumerate(topics, 1):
                L.append(f"**{ti}. {kw}**（相关 {n} 篇）")
                for p in reps:
                    concl = conclusion_sentence(p)
                    venue = (p.get('venue') or '').strip() or '来源未标注'
                    line = f"- 《{p['title'][:60]}》（{venue} {p.get('year','')}）"
                    if concl:
                        line += f"：{concl}"
                    L.append(line)
                L.append("")
        else:
            L.append("（文献未提供关键词，无法聚类综述；可查看重点文献推荐与文献清单摘要列。）")

    L.append("\n## 五、重点文献推荐（TOP5）\n")
    L.append("评分 = 被引(30%) + 证据等级(30%) + 时效(20%) + 核心期刊(20%)，规则透明可解释。\n")
    for i, (score, p, reason) in enumerate(tops, 1):
        authors = (p.get('authors') or ['佚名'])[0]
        et_al = ' 等' if len(p.get('authors') or []) > 1 else ''
        pmid = f"｜PMID:{p['pmid']}" if p.get('pmid') else ''
        doi = f"｜DOI:{p['doi']}" if p.get('doi') else ''
        _t5 = p['title']
        if p.get('url'):
            L.append(f"**{i}. [{_t5}]({p['url']})**（{score}分）")
        else:
            L.append(f"**{i}. {_t5}**（{score}分）")
        L.append(f"   - 推荐理由：{reason}")
        L.append(f"   - {authors}{et_al}｜{p.get('venue','') or '来源未标注'}｜{p.get('year','')}{pmid}{doi}")
        abstract = (p.get('abstract') or '').replace(' \n', ' ')
        if abstract:
            L.append(f"   - 摘要：{abstract[:300]}{'…' if len(abstract) > 300 else ''}")
        if p.get('url'):
            L.append(f"   - 链接：{p['url']}")
        L.append("")

    L.append("## 六、获取全文")
    L.append("")
    L.append("以上文献如需原文，建议按以下顺序获取：")
    L.append("")
    L.append("1. **智能体免费下载（推荐优先尝试）**：回到智能体对话，输入「**帮助我下载原文**」——智能体将通过 ArXiv、Unpaywall、Europe PMC 等多个开放获取渠道，自动为文献探测并下载合法免费的 PDF 全文，无需任何费用。")
    L.append("")
    L.append("2. **官方渠道获取**：若智能体提示无法免费获取（该文献在出版商付费墙内），可点击文献清单（csv）中的链接直达文献页面，通过期刊官网、所在机构图书馆订阅，或联系通讯作者获取全文。")
    L.append("")
    L.append("```bash")
    L.append("# 对本报告 TOP5 批量探测免费全文（十级OA决策树：ArXiv→Unpaywall→OpenAlex→EuropePMC…）")
    doilist = ','.join(p.get('doi') for _, p, _ in tops if p.get('doi'))
    if doilist:
        L.append(f'python scripts/download.py --doi "{doilist}"')
    else:
        L.append('python scripts/download.py --file search-results/<本次结果>.json')
    L.append("```")
    L.append("- 中文期刊全文：万方（需 APPKEY，月度免费额度内基本零成本）")
    L.append("- 外文 OA 全文：十级渠道自动探测，不消耗任何付费配额；付费墙内文献建议走机构图书馆")

    L.append("\n## 七、下一步可选操作\n")
    L.append("| 操作 | 方式 |")
    L.append("|---|---|")
    L.append("| 写综述初稿 | 直接告诉 AI：撰写综述（基于本报告与文献清单） |")
    L.append("| 扩充文献到 200+ 篇 | `python scripts/run-search.py \"{}\" --continue` |".format(query))
    L.append("| 获取文献全文 | 见「六、获取全文」，或直接说「帮助我下载原文」 |")
    L.append("| 查看某篇详情/摘要 | 打开 CSV 按行查看，或把 PMID/DOI 发给我 |")
    L.append("| 换角度再检索 | 换关键词重跑，或加 `--general/--pharma` 切换模式 |")
    L.append("| 导入文献管理软件 | `.ris` → NoteExpress/EndNote；`.bib` → Zotero |")
    if meta.get('wanfang_calls'):
        L.append("")
        L.append(f"> 💰 本次共调用万方 API **{meta['wanfang_calls']} 次**（免费额度内零成本；额度可在 [ai.wfdata.com](https://ai.wfdata.com/) 控制台查看）")

    L.append("\n## 附录：交付文件清单\n")
    L.append("| 文件（点击打开） | 说明 |")
    L.append("|---|---|")
    for ext, fp in (meta.get('export_files') or {}).items():
        label = {'csv': '文献清单 CSV（Excel 直开）', 'xlsx': '文献清单 Excel（带格式）',
                 'bib': 'BibTeX（Zotero）', 'gbt': 'GB/T 7714（中文投稿）', 'ris': 'RIS（NoteExpress/EndNote）'}.get(ext, ext)
        try:
            uri = Path(fp).resolve().as_uri()
        except Exception:
            uri = ''
        name = Path(fp).name if str(fp) else label
        L.append(f"| [{name}]({uri}) | {label} |" if uri else f"| {name} | {label} |")
    L.append(f"| `{Path(meta['json_file']).name if meta.get('json_file') else 'search-results-*.json'}` | 原始数据（含全部字段） |")
    L.append("| 本报告 | 检索过程与结论摘要 |")

    out = Path(out_dir) / f"{query.replace(' ', '_')[:40]}_报告_{time.strftime('%m%d')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(L), encoding='utf-8')
    return str(out)

def generate_report_docx(query, zh_papers, en_papers, meta, out_dir):
    """docx 版查询报告（用户主交付物：查询报告.docx + 文献清单.csv）"""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    all_papers = zh_papers + en_papers
    ts = time.strftime('%Y-%m-%d %H:%M')
    src_counter = Counter(p.get('source', '未知') for p in all_papers)
    year_counter = Counter(str(p.get('year') or '未知') for p in all_papers)
    ev_counter = Counter()
    for p in all_papers:
        _, label = evidence_info(p)
        ev_counter[label or '原始研究/其他'] += 1
    n_core = sum(1 for p in all_papers if p.get('is_core'))
    n_pmid = sum(1 for p in all_papers if p.get('pmid'))
    tops = top_papers(all_papers, 5)
    topics = summarize_topics(all_papers)
    q = meta.get('quality_stats', {})
    dropped = q.get('dropped', {})
    total_in = q.get('zh_in', len(zh_papers)) + q.get('en_in', len(en_papers))
    total_drop = sum(dropped.values())

    from docx.oxml.ns import qn
    THEME = RGBColor(0x14, 0x14, 0x14)  # 近黑（Benchmark --text）
    from docx_benchmark_style import (style_document, add_benchmark_table,
                                      add_meta_line, _cjk, C_TEXT_MUTED, C_ACCENT)

    doc = Document()
    style_document(doc)  # Benchmark 风格基础样式（宋体正文/黑体标题/Georgia 西文）

    # 标题
    h = doc.add_heading(f'文献检索报告：{query}', level=0)
    for run in h.runs:
        run.font.color.rgb = THEME
        _cjk(run, '黑体')
    sub = add_meta_line(doc, f'{ts} · general-academic-search v2.7 · {meta.get("mode","")}模式 · 耗时 {meta.get("duration","?")}秒')
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def section(title_text):
        hp = doc.add_heading(title_text, level=1)
        for run in hp.runs:
            run.font.color.rgb = THEME
            _cjk(run, '黑体')

    def table(headers, rows):
        return add_benchmark_table(doc, headers, rows)  # Benchmark 风格：黑底米白表头+暖灰边框+斑马纹

    # 一、检索概要
    section('一、检索概要')
    rows = [['检索词（中文）', query]]
    if meta.get('en_query') and meta['en_query'] != query:
        rows.append(['检索词（英文）', meta['en_query']])
    rows.append(['命中文献总数', f'{len(all_papers)} 篇（中文 {len(zh_papers)} / 英文 {len(en_papers)}）'])
    if n_pmid:
        rows.append(['含 PMID（可溯源）', f'{n_pmid} 篇'])
    if n_core:
        rows.append(['核心期刊', f'{n_core} 篇'])
    table(['项目', '数值'], rows)

    # 二、检索策略与来源
    section('二、检索策略与来源')
    if meta.get('mode') == 'pharma':
        doc.add_paragraph('英文主力：PubMed 循证分维度（RCT 40% → Meta/系统综述 30% → 指南 15% → 综合补充），10 年回溯', style='List Bullet')
        doc.add_paragraph('中文主力：万方数据（中华医学会系列独家刊 + 学位论文，期刊:学位论文 ≈ 7:3）', style='List Bullet')
        doc.add_paragraph('DOI 校验补充：Crossref；跳过：百度学术、arXiv', style='List Bullet')
    else:
        doc.add_paragraph('英文：OpenAlex（全学科覆盖）→ Semantic Scholar → arXiv（预印本）', style='List Bullet')
        doc.add_paragraph('中文：百度学术 → 万方 → Crossref（DOI 校验）', style='List Bullet')
    zh_expr = meta.get('zh_query') or ''
    en_label = 'PubMed' if meta.get('mode') == 'pharma' else 'OpenAlex'
    yr = meta.get('years', 10)
    this_year = time.localtime().tm_year
    doc.add_paragraph('实际检索式', style='List Bullet')
    if zh_expr:
        doc.add_paragraph(f'中文·万方：{zh_expr}')
        doc.add_paragraph(f"英文·{en_label}：{meta.get('en_query', '')}")
        doc.add_paragraph(f'年份限定：{this_year - yr + 1}-{this_year}（近 {yr} 年）')
    table(['来源', '篇数', '占比'], [[k, v, f'{100*v//max(1,len(all_papers))}%'] for k, v in src_counter.most_common(8)])

    # 三、结果统计
    section('三、结果统计')
    doc.add_paragraph('年份分布', style='List Bullet')
    table(['年份', '篇数'], [[k, v] for k, v in year_counter.most_common(6)])
    doc.add_paragraph('证据类型分布', style='List Bullet')
    table(['证据类型', '篇数'], [[k, v] for k, v in ev_counter.most_common()])

    # 四、文献内容综述
    section('四、文献内容综述')
    if meta.get('ai_summary'):
        from docx_benchmark_style import _cjk as _bs_cjk
        for _para in meta['ai_summary'].split("\n\n"):
            _para = _para.strip()
            if not _para:
                continue
            _pp = doc.add_paragraph()
            _pos = 0
            _ast = chr(42) * 2
            _pat = re.compile(re.escape(_ast) + '(.+?)' + re.escape(_ast))
            for _m in _pat.finditer(_para):
                if _m.start() > _pos:
                    _r0 = _pp.add_run(_para[_pos:_m.start()])
                    _bs_cjk(_r0)
                _rb = _pp.add_run(_m.group(1))
                _rb.bold = True
                _bs_cjk(_rb, '黑体')
                _pos = _m.end()
            if _pos < len(_para):
                _r1 = _pp.add_run(_para[_pos:])
                _bs_cjk(_r1)
    else:
        doc.add_paragraph('由智能体基于文献关键词聚类与摘要结论自动生成，帮助快速把握主要研究方向与观点。')
    if not meta.get('ai_summary'):
        zh_top_dx = sum(1 for p in all_papers if any('一' <= c <= '鿿' for c in (p.get('title') or '')))
        doc.add_paragraph(f'总览：本批文献共 {len(all_papers)} 篇（中文 {zh_top_dx} / 外文 {len(all_papers)-zh_top_dx}），证据类型覆盖 ' + "、".join(f"{k} {v} 篇" for k, v in ev_counter.most_common(3)) + '。以下按研究主题归纳主要发现。')
    for ti, (kw, n, reps) in enumerate(topics, 1):
        ph = doc.add_paragraph()
        rr = ph.add_run(f'{ti}. {kw}（相关 {n} 篇）')
        rr.bold = True
        _cjk(rr, '黑体')
        for p in reps:
            concl = conclusion_sentence(p)
            venue = (p.get('venue') or '').strip() or '来源未标注'
            doc.add_paragraph(f"《{p['title'][:60]}》（{venue} {p.get('year','')}）" + (f"：{concl}" if concl else ""), style='List Bullet')

    # 五、重点文献 TOP5
    section('五、重点文献推荐（TOP5）')
    doc.add_paragraph('评分 = 被引(30%) + 证据等级(30%) + 时效(20%) + 核心期刊(20%)，规则透明可解释。')
    for i, (score, p, reason) in enumerate(tops, 1):
        pp = doc.add_paragraph()
        if p.get('url'):
            _pre = pp.add_run(f'{i}. ')
            _pre.bold = True
            _cjk(_pre, '黑体')
            add_hyperlink(pp, p['url'], p['title'], bold=True)
        else:
            rr = pp.add_run(f'{i}. {p["title"]}')
            rr.bold = True
            rr.font.size = Pt(11)
            _cjk(rr, '黑体')
        doc.add_paragraph(f'推荐理由：{reason}（{score} 分）', style='List Bullet')
        # IF 徽章行（JCR2025 表查得；未收录不显示，绝不编造）
        try:
            from if_helper import badge
            _b = badge(p.get('venue') or '')
            if _b != 'IF未收录':
                _bp = doc.add_paragraph()
                _br = _bp.add_run(_b + '（JCR2025 年度值）')
                _br.font.size = Pt(9)
                from docx_benchmark_style import C_ACCENT
                _br.font.color.rgb = C_ACCENT
                from docx_benchmark_style import _cjk as _bc
                _bc(_br)
        except Exception:
            pass
        # 通讯作者行（含单位与邮箱，PubMed 解析所得）
        if p.get('corr'):
            _cp = doc.add_paragraph()
            _cr = _cp.add_run(f"通讯：{p['corr']}" + (f"｜{p['corr_aff']}" if p.get('corr_aff') else '') + (f"｜{p['corr_email']}" if p.get('corr_email') else ''))
            _cr.font.size = Pt(9)
            from docx_benchmark_style import _cjk as _bc2
            _bc2(_cr)
        authors = (p.get('authors') or ['佚名'])[0]
        et_al = ' 等' if len(p.get('authors') or []) > 1 else ''
        meta_line = f'{authors}{et_al}｜{p.get("venue") or "来源未标注"}｜{p.get("year", "")}'
        if p.get('pmid'):
            meta_line += f'｜PMID:{p["pmid"]}'
        if p.get('doi'):
            meta_line += f'｜DOI:{p["doi"]}'
        mp = doc.add_paragraph()
        mr = mp.add_run(meta_line)
        mr.font.size = Pt(9)
        _cjk(mr)
        abstract = (p.get('abstract') or '').replace(chr(10), ' ')
        if abstract:
            ap = doc.add_paragraph()
            ar = ap.add_run('摘要：' + abstract[:300] + ('…' if len(abstract) > 300 else ''))
            ar.font.size = Pt(9.5)
            _cjk(ar)
        if meta.get('translations', {}).get(p.get('pmid') or p.get('doi') or ''):
            _zp = doc.add_paragraph()
            _zr = _zp.add_run('中文编译：' + meta['translations'][p.get('pmid') or p.get('doi') or ''])
            _zr.font.size = Pt(9.5)
            from docx_benchmark_style import _cjk as _bc3
            _bc3(_zr)

    # 六、获取全文（以检索用户为中心）
    section('六、获取全文')
    doc.add_paragraph('以上文献如需原文，建议按以下顺序获取：')
    p1 = doc.add_paragraph()
    r1 = p1.add_run('1. 智能体免费下载（推荐优先尝试）：')
    r1.bold = True
    _cjk(r1)
    p1.add_run('回到智能体对话，输入「')
    rkey = p1.add_run('帮助我下载原文')
    rkey.bold = True
    _cjk(rkey)
    p1.add_run('」——智能体将通过 ArXiv、Unpaywall、Europe PMC 等多个开放获取渠道，自动为文献探测并下载合法免费的 PDF 全文，无需任何费用。')
    p2 = doc.add_paragraph()
    r2 = p2.add_run('2. 官方渠道获取：')
    r2.bold = True
    _cjk(r2)
    p2.add_run('若智能体提示无法免费获取（该文献在出版商付费墙内），可点击文献清单（csv）中的链接直达文献页面，通过期刊官网、所在机构图书馆订阅，或联系通讯作者获取全文。')

    # 七、下一步可选操作
    section('七、下一步可选操作')
    for tip in ['写综述初稿：直接告诉 AI，撰写综述',
                '获取全文：见「六、获取全文」，或直接说「帮助我下载原文」',
                '查看详情：文献清单按行查看，或把 PMID/DOI 发给 AI',
                f'扩充文献：python scripts/run-search.py "{query}" --continue',
                '导入文献管理：.ris → NoteExpress/EndNote；.bib → Zotero']:
        doc.add_paragraph(tip, style='List Number')
    if meta.get('wanfang_calls'):
        note = doc.add_paragraph()
        nr = note.add_run(f'计费提示：本次调用万方 API {meta["wanfang_calls"]} 次（免费额度内零成本；额度在 ai.wfdata.com 控制台查看）')
        nr.font.size = Pt(9)
        nr.font.color.rgb = C_ACCENT

    # 附录
    section('附录：交付文件清单')
    # 真超链接文件清单（点击即开；路径经 as_uri() 编码，中文路径已验证可打开）
    files_meta = []  # 报告自身不列（用户已打开它）
    files_meta.append((str(Path(out_dir) / f'{query.replace(" ", "_")[:40]}_{time.strftime("%m%d")}.csv'), '文献清单（15列全字段，Excel 直开）'))
    for ext, fp in (meta.get('export_files') or {}).items():
        if ext in ('report_docx', 'csv'):
            continue
        files_meta.append((fp, {'xlsx': '文献清单 Excel（带格式）', 'bib': 'BibTeX（Zotero）',
                                'gbt': 'GB/T 7714（中文投稿）', 'ris': 'RIS（NoteExpress/EndNote）'}.get(ext, ext)))
    for fp, label in files_meta:
        para = doc.add_paragraph(style='List Bullet')
        try:
            # 同目录相对路径超链接（附录文件与报告同在 exports/，相对名免编码、Word 点击最稳）
            if Path(fp).exists():
                # 相对文件名链接：Word 按报告所在目录解析——本机点击有效，
                # 整个 exports 目录打包转发给他人后点击同样有效（跨机器可移植）
                add_hyperlink(para, Path(fp).name, Path(fp).name)
            else:
                para.add_run(f'{Path(fp).name}（文件不在本机，路径：{fp}）')
        except Exception:
            para.add_run(str(fp) or label)
        tail = para.add_run(f' —— {label}')
        from docx_benchmark_style import _cjk as _st_cjk
        _st_cjk(tail)

    out = Path(out_dir) / f"{query.replace(' ', '_')[:40]}_报告_{time.strftime('%m%d')}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    # 兜底：给所有未显式设字体的 run 补 宋体/Times New Roman（正文），显式设过的不覆盖
    for r_el in doc.element.body.iter(qn('w:r')):
        rPr = r_el.find(qn('w:rPr'))
        if rPr is None:
            rPr = r_el.makeelement(qn('w:rPr'), {})
            r_el.insert(0, rPr)
        rf = rPr.find(qn('w:rFonts'))
        if rf is None:
            rf = rPr.makeelement(qn('w:rFonts'), {})
            rPr.insert(0, rf)
        if not rf.get(qn('w:ascii')):
            rf.set(qn('w:ascii'), 'Times New Roman')
            rf.set(qn('w:hAnsi'), 'Times New Roman')
        if not rf.get(qn('w:eastAsia')):
            rf.set(qn('w:eastAsia'), '宋体')
    saved = False
    for suffix in ('', '_v3', '_v4', '_v5'):
        candidate = Path(out_dir) / f"{query.replace(' ', '_')[:40]}_报告_{time.strftime('%m%d')}{suffix}.docx"
        try:
            doc.save(str(candidate))
            out = candidate
            saved = True
            break
        except PermissionError:
            continue  # 被 Word 占用则试下一个后缀
    if not saved:
        raise PermissionError('所有候选文件名均被占用，请关闭 Word 中的旧报告')
    return str(out)

def print_dialog_summary(query, zh_papers, en_papers, meta, report_docx, report_md=''):
    """对话内摘要（无表情符号；结构：检索目标/检索策略/结果概览/标志性研究/计费提示/交付物/下一步）
    AI 在对话中渲染时按 SKILL.md 模板加粗前缀，排版风格对齐竞品情报简报。"""
    all_papers = zh_papers + en_papers
    src_counter = Counter(p.get('source', '未知') for p in all_papers)
    tops = top_papers(all_papers, 3)
    n_core = sum(1 for p in all_papers if p.get('is_core'))

    print("\n" + "=" * 62)
    print(f"检索摘要｜{query}")
    print("=" * 62)
    print("[检索目标]")
    print(f"  「{query}」——命中 {len(all_papers)} 篇"
          f"（中文 {len(zh_papers)} / 英文 {len(en_papers)}）"
          f"{'，核心期刊 ' + str(n_core) + ' 篇' if n_core else ''}")
    print("[检索策略]")
    if meta.get('mode') == 'pharma':
        print("  英文主力：PubMed 循证分维度（RCT 40% / Meta·SR 30% / 指南 15% / 综合补充）")
        print("  中文主力：万方数据（中华医学会系列独家刊 + 学位论文）")
        print("  DOI 校验：Crossref；跳过：百度学术、arXiv（医学无预印本价值）")
    else:
        print("  英文：OpenAlex → Semantic Scholar → arXiv")
        print("  中文：百度学术 → 万方 → Crossref（DOI 校验）")
    if meta.get('en_query') and meta['en_query'] != query:
        print(f"  英文检索词：{meta['en_query']}")
    zh_expr = meta.get('zh_query') or ''
    en_label = 'PubMed' if meta.get('mode') == 'pharma' else 'OpenAlex'
    if zh_expr:
        print(f'  中文检索式：{zh_expr[:66]}{'…' if len(zh_expr) > 66 else ''}')
    yr = meta.get('years', 10)
    this_year = time.localtime().tm_year
    print(f'  年份限定：{this_year - yr + 1}-{this_year}（近 {yr} 年）')
    print(f"  来源分布：" + "、".join(f"{s} {n}" for s, n in src_counter.most_common(5)))
    if tops:
        print("[标志性研究]")
        for score, p, reason in tops:
            ev = reason.split('、')[0] if reason else '相关'
            venue = (p.get('venue') or '').strip()
            year = p.get('year', '')
            cite = f"，被引{p['citations']}" if p.get('citations') else ''
            core = '，核心期刊' if p.get('is_core') else ''
            print(f"  {ev}：{p['title'][:52]}（{venue} {year}{cite}{core}）")
    print("[交付物]")
    print(f"  查询报告：{report_docx}")
    if report_md:
        print(f"  （md 版：{report_md}）")
    csv_name = [fp for fp in (meta.get('export_files') or {}).values() if fp.endswith('.csv')]
    if csv_name:
        print(f"  文献清单：{csv_name[0]}")
    if meta.get('wanfang_calls'):
        print("[计费提示]")
        print(f"  万方 API 本次消耗 {meta['wanfang_calls']} 次（免费额度内零成本）")
    print("[下一步可选]")
    print("  1) 回复文献编号，查看摘要与详情")
    print("  2) 说「下载全文」——十级 OA 渠道探测免费 PDF")
    print("  3) 说「继续检索」——扩充至 200+ 篇")
    print("  4) 文献管理——.ris 导入 NoteExpress / .bib 导入 Zotero")
    print("=" * 62)

if __name__ == "__main__":
    # 独立使用：对已有 JSON 补生成报告
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='search-results-*.json')
    parser.add_argument('--outdir', default=None)
    parser.add_argument('--translate', action='store_true', help='TOP5 摘要 LLM 编译式中译')
    parser.add_argument('--summary-file', default=None, help='AI 执笔综述文本文件（有则替代规则聚类综述）')
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding='utf-8'))
    zh, en = data.get('zh_papers', []), data.get('en_papers', [])
    ai_summary = ''
    if args.summary_file:
        from pathlib import Path as _P
        ai_summary = _P(args.summary_file).read_text(encoding='utf-8').strip()
    translations = {}
    if args.translate:
        try:
            import importlib.util as _iu
            _sp = _iu.spec_from_file_location('th', str(Path(__file__).parent / 'translate_helper.py'))
            _th = _iu.module_from_spec(_sp); _sp.loader.exec_module(_th)
            tops_t = top_papers(zh + en, 5)
            for _s, _p, _r in tops_t:
                _k = str(_p.get('pmid') or _p.get('doi') or '')[:60]
                if _p.get('abstract') and _k:
                    _zh = _th.compile_zh(_p['abstract'], _k)
                    if _zh:
                        translations[_k] = _zh
                        print(f'  译: {_p["title"][:30]} -> {_zh[:24]}...')
        except Exception as _e:
            print('翻译跳过:', str(_e)[:60])
    meta = {'mode': data.get('mode', ''), 'duration': '?', 'en_query': '', 'ai_summary': ai_summary, 'translations': translations,
            'wanfang_calls': 0, 'quality_stats': data.get('quality_gate', {}),
            'export_files': {}, 'json_file': args.input}
    out_dir = args.outdir or str(Path(args.input).parent / "exports")
    q = data.get('query', 'results')
    md_path = generate_report(q, zh, en, meta, out_dir)
    meta['report_docx'] = '（生成中）'
    docx_path = generate_report_docx(q, zh, en, meta, out_dir)
    print("报告已生成:")
    print("  docx:", docx_path)
    try:
        import importlib.util as _iu2
        _hp = _iu2.spec_from_file_location('rh', str(Path(__file__).parent / 'report_html.py'))
        _rh = _iu2.module_from_spec(_hp); _hp.loader.exec_module(_rh)
        _html_path = _rh.generate_html(q, zh, en, meta, out_dir)
        print("  html:", _html_path)
    except Exception as _e:
        print("  html 跳过:", str(_e)[:60])
    print("  md:  ", md_path)
    print_dialog_summary(q, zh, en, meta, docx_path, md_path)
