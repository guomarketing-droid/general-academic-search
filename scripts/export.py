#!/usr/bin/env python3
"""
统一导出器：CSV(utf-8-sig) / BibTeX / GB-T 7714 / RIS / xlsx(可选)
所有格式全字段导出，Python 主链路自动调用
"""

import csv
import json
import sys
import argparse
from pathlib import Path

FIELDS = ['title', 'title_en', 'authors', 'year', 'venue', 'publication_type',
          'keywords', 'doi', 'pmid', 'citations', 'is_core', 'is_oa',
          'source', 'url', 'abstract']

def _norm(paper):
    """字段规范化：缺失键补默认值，authors 列表转字符串"""
    p = dict(paper)
    p.setdefault('title', '')
    p.setdefault('title_en', '')
    authors = p.get('authors') or []
    p['authors'] = '; '.join(a for a in authors if a) if isinstance(authors, list) else str(authors or '')
    p.setdefault('year', '')
    p.setdefault('venue', '')
    p.setdefault('publication_type', '')
    p.setdefault('keywords', '')
    p.setdefault('doi', '')
    p.setdefault('pmid', '')
    p['citations'] = p.get('citations') or 0
    p['is_core'] = '是' if p.get('is_core') else ''
    p['is_oa'] = '是' if p.get('is_oa') else ''
    p.setdefault('source', '')
    p.setdefault('url', '')
    p['abstract'] = (p.get('abstract') or '').replace('\n', ' ').strip()
    # doi 统一裸值（去掉 https://doi.org/ 前缀）
    doi = p.get('doi') or ''
    if doi.startswith('https://doi.org/'):
        p['doi'] = doi[len('https://doi.org/'):]
    return p

def export_csv(papers, filepath):
    """CSV 导出（utf-8-sig BOM，Excel 直接打开无乱码）"""
    with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
        w.writeheader()
        for p in papers:
            w.writerow(_norm(p))
    print(f"✅ CSV 导出: {filepath}（{len(papers)} 条，含 BOM，Excel 直开）")

def export_bibtex(papers, filepath):
    """BibTeX 导出（key=第一作者年份，含 DOI/期刊）"""
    entries = []
    seen = set()
    for p in papers:
        p = _norm(p)
        authors = p['authors'].replace('; ', ' and ')
        first = (p['authors'].split(';')[0] or 'unknown').split()[-1].lower()
        key = f"{first}{p['year'] or 'nd'}"
        n = 2
        while key in seen:
            key = f"{first}{p['year'] or 'nd'}{chr(96+n)}"  # a/b/c 后缀
            n += 1
        seen.add(key)
        lines = [f"@article{{{key},",
                 f"  title = {{{p['title']}}},",
                 f"  author = {{{authors or 'Unknown'}}},"]
        if p['year']:
            lines.append(f"  year = {{{p['year']}}},")
        if p['venue']:
            lines.append(f"  journal = {{{p['venue']}}},")
        if p['doi']:
            lines.append(f"  doi = {{{p['doi']}}},")
        if p['pmid']:
            lines.append(f"  pmid = {{{p['pmid']}}},")
        if p['keywords']:
            lines.append(f"  keywords = {{{p['keywords']}}},")
        if p['url']:
            lines.append(f"  url = {{{p['url']}}}")
        entries.append('\n'.join(lines) + '\n}')
    Path(filepath).write_text('\n\n'.join(entries), encoding='utf-8')
    print(f"✅ BibTeX 导出: {filepath}（{len(papers)} 条，可导入 Zotero）")

def export_gbt(papers, filepath):
    """GB/T 7714-2015 参考文献格式（中文投稿标准；3作者+等，含卷期页时拼全）"""
    lines = []
    for i, p in enumerate(papers, 1):
        p = _norm(p)
        authors = [a.strip() for a in p['authors'].split(';') if a.strip()]
        if not authors:
            astr = '佚名'
        elif len(authors) <= 3:
            astr = ', '.join(authors)
        else:
            astr = ', '.join(authors[:3]) + ', 等'
        tail_parts = [str(p['year'])] if p['year'] else []
        if p['venue']:
            tail_parts.insert(0, p['venue'])
        tail = ', '.join(tail_parts) if tail_parts else ''
        entry = f"[{i}] {astr}. {p['title']}[J]. {tail}."
        if p['doi']:
            entry += f" DOI: {p['doi']}."
        lines.append(entry)
    Path(filepath).write_text('\n'.join(lines), encoding='utf-8')
    print(f"✅ GB/T 7714 导出: {filepath}（{len(papers)} 条，中文投稿用）")

def export_ris(papers, filepath):
    """RIS 导出（NoteExpress/EndNote/EndNote Click 通用）"""
    out = []
    for p in papers:
        p = _norm(p)
        out.append('TY  - JOUR')
        out.append(f"TI  - {p['title']}")
        if p['title_en']:
            out.append(f"TT  - {p['title_en']}")
        for a in p['authors'].split(';'):
            a = a.strip()
            if a:
                out.append(f"AU  - {a}")
        if p['year']:
            out.append(f"PY  - {p['year']}")
        if p['venue']:
            out.append(f"JO  - {p['venue']}")
        if p['keywords']:
            for k in p['keywords'].split(';'):
                k = k.strip()
                if k:
                    out.append(f"KW  - {k}")
        if p['abstract']:
            out.append(f"AB  - {p['abstract']}")
        if p['doi']:
            out.append(f"DO  - {p['doi']}")
        if p['pmid']:
            out.append(f"ID  - PMID:{p['pmid']}")
        if p['url']:
            out.append(f"UR  - {p['url']}")
        out.append('ER  - ')
    Path(filepath).write_text('\n'.join(out), encoding='utf-8-sig')
    print(f"✅ RIS 导出: {filepath}（{len(papers)} 条，NoteExpress/EndNote 用）")

def export_xlsx(papers, filepath):
    """xlsx 导出（可选，未装 openpyxl 自动跳过）"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print("⏭️ xlsx 跳过（未安装 openpyxl，可选: pip install openpyxl）")
        return False
    wb = Workbook()
    ws = wb.active
    ws.title = "文献检索结果"
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="4472C4")
    ws.append(['序号'] + [f.upper() if f in ('doi', 'pmid') else f for f in FIELDS])
    for c in ws[1]:
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal='center')
    for i, p in enumerate(papers, 1):
        row = _norm(p)
        ws.append([i] + [row[f] for f in FIELDS])
    # 列宽
    widths = {'A': 6, 'B': 40, 'C': 30, 'D': 18, 'E': 8, 'F': 22, 'G': 16, 'H': 24, 'I': 22, 'J': 10, 'K': 8, 'L': 6, 'M': 6, 'N': 10, 'O': 30, 'P': 60}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    wb.save(filepath)
    print(f"✅ xlsx 导出: {filepath}（{len(papers)} 条）")
    return True

def export_all(papers, out_dir, stem):
    """一键导出全部格式"""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    if not papers:
        print("⚠️ 无结果可导出")
        return {}
    files = {}
    exporters = [
        ('csv', export_csv), ('xlsx', export_xlsx), ('bib', export_bibtex),
        ('gbt', export_gbt), ('ris', export_ris),
    ]
    for ext, fn in exporters:
        fp = str(Path(out_dir) / f"{stem}.{ext}")
        try:
            fn(papers, fp)
            files[ext] = fp
        except Exception as e:
            print(f"⚠️ {ext} 导出失败: {e}")
    return files

def main():
    parser = argparse.ArgumentParser(description='文献结果导出器')
    parser.add_argument('--input', required=True, help='输入 JSON 文件（search-results-*.json 或裸数组）')
    parser.add_argument('--outdir', default=None, help='输出目录（默认与输入同目录）')
    parser.add_argument('--stem', default=None, help='输出文件名主干（默认用输入文件名）')
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding='utf-8'))
    if isinstance(data, dict):
        papers = data.get('zh_papers', []) + data.get('en_papers', [])
        query = data.get('query', 'results')
    else:
        papers = data
        query = 'results'
    out_dir = args.outdir or str(Path(args.input).parent)
    stem = args.stem or Path(args.input).stem.replace('search-results-', '')
    export_all(papers, out_dir, stem)
    print(f"\n📊 共 {len(papers)} 条（query: {query}）")

if __name__ == "__main__":
    main()
