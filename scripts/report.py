#!/usr/bin/env python3
"""
查询报告生成器：每次检索自动产出 md 报告（与 CSV 文献清单构成双交付物）
报告结构：检索概要 → 策略与来源 → 结果统计 → 质量闸 → 重点文献TOP5 → 全文获取 → 下一步建议 → 附录
"""

import time
import json
from pathlib import Path
from collections import Counter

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

def paper_score(paper):
    """重点文献评分（可解释的规则分，非黑箱）"""
    ev_w, ev_label = evidence_info(paper)
    citations = paper.get('citations') or 0
    cit_score = min(citations / 50, 1.0)
    year = paper.get('year') or 0
    recency = 1.0 if year >= 2024 else (0.7 if year >= 2020 else (0.4 if year else 0.2))
    core = 1.0 if paper.get('is_core') else 0.0
    score = round((cit_score * 0.3 + ev_w * 0.3 + recency * 0.2 + core * 0.2) * 100)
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

    tops = top_papers(all_papers, 5)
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

    L.append("\n## 四、质量闸报告\n")
    total_in = q.get('zh_in', len(zh_papers)) + q.get('en_in', len(en_papers))
    total_drop = sum(dropped.values())
    L.append(f"- 进入闸门 {total_in} 条，丢弃 {total_drop} 条，保留 {len(all_papers)} 条（保留率 {100*len(all_papers)//max(1,total_in)}%）")
    if total_drop:
        L.append(f"- 丢弃原因：语言错配 {dropped.get('lang_mismatch',0)} / 元数据过薄 {dropped.get('thin_metadata',0)} / 书评噪声 {dropped.get('noise',0)}")

    L.append("\n## 五、重点文献推荐（TOP5）\n")
    L.append("评分 = 被引(30%) + 证据等级(30%) + 时效(20%) + 核心期刊(20%)，规则透明可解释。\n")
    for i, (score, p, reason) in enumerate(tops, 1):
        authors = (p.get('authors') or ['佚名'])[0]
        et_al = ' 等' if len(p.get('authors') or []) > 1 else ''
        pmid = f"｜PMID:{p['pmid']}" if p.get('pmid') else ''
        doi = f"｜DOI:{p['doi']}" if p.get('doi') else ''
        L.append(f"**{i}. {p['title']}**（{score}分）")
        L.append(f"   - {authors}{et_al}｜{p.get('venue','') or '来源未标注'}｜{p.get('year','')}{pmid}{doi}")
        L.append(f"   - 推荐理由：{reason}")
        abstract = (p.get('abstract') or '').replace('\n', ' ')
        if abstract:
            L.append(f"   - 摘要：{abstract[:120]}{'…' if len(abstract) > 120 else ''}")
        if p.get('url'):
            L.append(f"   - 链接：{p['url']}")
        L.append("")

    L.append("## 六、全文获取\n")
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
    L.append("| 扩充文献到 200+ 篇 | `python scripts/run-search.py \"{}\" --continue` |".format(query))
    L.append("| 下载重点文献全文 | 见「六、全文获取」命令 |")
    L.append("| 查看某篇详情/摘要 | 打开 CSV 按行查看，或把 PMID/DOI 发给我 |")
    L.append("| 换角度再检索 | 换关键词重跑，或加 `--general/--pharma` 切换模式 |")
    L.append("| 导入文献管理软件 | `.ris` → NoteExpress/EndNote；`.bib` → Zotero |")
    L.append("| 写文献综述初稿 | 把本报告 + CSV 发给我，按重点文献展开 |")
    if meta.get('wanfang_calls'):
        L.append("")
        L.append(f"> 💰 本次共调用万方 API **{meta['wanfang_calls']} 次**（免费额度内零成本；额度可在 [ai.wfdata.com](https://ai.wfdata.com/) 控制台查看）")

    L.append("\n## 附录：交付文件清单\n")
    L.append("| 文件 | 说明 |")
    L.append("|---|---|")
    for ext, fp in (meta.get('export_files') or {}).items():
        label = {'csv': '文献清单 CSV（Excel 直开）', 'xlsx': '文献清单 Excel（带格式）',
                 'bib': 'BibTeX（Zotero）', 'gbt': 'GB/T 7714（中文投稿）', 'ris': 'RIS（NoteExpress/EndNote）'}.get(ext, ext)
        L.append(f"| `{Path(fp).name}` | {label} |")
    L.append(f"| `{Path(meta['json_file']).name if meta.get('json_file') else 'search-results-*.json'}` | 原始数据（含全部字段） |")
    L.append("| 本报告 | 检索过程与结论摘要 |")

    out = Path(out_dir) / f"{query.replace(' ', '_')[:40]}_报告_{time.strftime('%m%d')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(L), encoding='utf-8')
    return str(out)

def print_dialog_summary(query, zh_papers, en_papers, meta, report_path):
    """对话内摘要（模仿 SmartLib 呈现风格：统计+TOP3+计费+下一步）"""
    all_papers = zh_papers + en_papers
    src_counter = Counter(p.get('source', '未知') for p in all_papers)
    tops = top_papers(all_papers, 3)
    print("\n" + "─" * 60)
    print(f"📋 检索摘要（{query}）")
    print(f"   命中 {len(all_papers)} 篇：" + "、".join(f"{s} {n}" for s, n in src_counter.most_common(5)))
    if tops:
        print(f"\n   ⭐ 重点文献 TOP3：")
        for i, (score, p, reason) in enumerate(tops, 1):
            print(f"   {i}. {p['title'][:48]}（{score}分：{reason}）")
    if meta.get('wanfang_calls'):
        print(f"\n   💰 万方 API 本次消耗 {meta['wanfang_calls']} 次（免费额度内零成本）")
    print(f"\n   📄 查询报告：{report_path}")
    print("   👉 下一步：回复编号看摘要详情 / 说「下载全文」 / 说「继续检索」扩到200+ / RIS可直接导入NoteExpress")
    print("─" * 60)

if __name__ == "__main__":
    # 独立使用：对已有 JSON 补生成报告
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='search-results-*.json')
    parser.add_argument('--outdir', default=None)
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding='utf-8'))
    zh, en = data.get('zh_papers', []), data.get('en_papers', [])
    meta = {'mode': data.get('mode', ''), 'duration': '?', 'en_query': '',
            'wanfang_calls': 0, 'quality_stats': data.get('quality_gate', {}),
            'export_files': {}, 'json_file': args.input}
    out_dir = args.outdir or str(Path(args.input).parent / "exports")
    p = generate_report(data.get('query', 'results'), zh, en, meta, out_dir)
    print("报告已生成:", p)
    print_dialog_summary(data.get('query', ''), zh, en, meta, p)
