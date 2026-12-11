#!/usr/bin/env python3
"""
PubMed 医学文献搜索（使用 NCBI E-utilities API）
支持 publication type 过滤器（RCT/Meta/指南等循证检索维度）

API Key 可选：.env 中 NCBI_API_KEY=xxx（免费申请 https://www.ncbi.nlm.nih.gov/account/settings/）
匿名 3 次/秒，有 key 10 次/秒
"""

import requests
import sys
import argparse
import os
import json
import xml.etree.ElementTree as ET
from pathlib import Path

def load_env():
    env_file = Path(__file__).parent.parent / ".env"
    if env_file.exists():
        with open(env_file, encoding='utf-8') as f:
            for line in f:
                if line.startswith('NCBI_API_KEY='):
                    key = line.strip().split('=', 1)[1]
                    if key and not os.getenv('NCBI_API_KEY'):
                        os.environ['NCBI_API_KEY'] = key
                    break

def search_pubmed(query: str, max_results: int = 100, years: int = 10, article_type: str = None) -> list:
    """
    搜索 PubMed

    Args:
        query: 检索式（支持 PubMed 完整语法，如 'iron deficiency anemia AND ( Roxadustat OR FG-4592 )'）
        max_results: 返回数量
        years: 回溯年数（默认10年）
        article_type: publication type 过滤器，如 'Randomized Controlled Trial' / 'Meta-Analysis' /
                      'Systematic Review' / 'Practice Guideline'，可传 OR 组合
    """
    load_env()
    api_key = os.getenv('NCBI_API_KEY', '')

    # 构造完整检索式：日期 + 文献类型
    from datetime import datetime
    this_year = datetime.now().year
    full_query = f"({query}) AND {this_year - years}:{this_year}[pdat]"
    if article_type:
        full_query += f" AND ({article_type})[pt]"

    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    # 第一步：esearch 批量拿 PMID
    search_params = {'db': 'pubmed', 'term': full_query, 'retmax': max_results,
                     'retmode': 'json', 'sort': 'relevance', 'retstart': 0}
    if api_key:
        search_params['api_key'] = api_key
    try:
        resp = requests.get(f"{base}/esearch.fcgi", params=search_params, timeout=30)
        resp.raise_for_status()
        pmids = resp.json().get('esearchresult', {}).get('idlist', [])
        total = resp.json().get('esearchresult', {}).get('count', '0')
        if not pmids:
            print(f"PubMed 0 结果（total={total}）query={full_query}", file=sys.stderr)
            return []
    except Exception as e:
        print(f"PubMed esearch 失败: {e}", file=sys.stderr)
        return []

    # 第二步：efetch 批量拉详情（一次请求，比逐条快 100 倍）
    papers = []
    for chunk_start in range(0, len(pmids), 200):
        chunk = pmids[chunk_start:chunk_start + 200]
        fetch_params = {'db': 'pubmed', 'id': ','.join(chunk), 'retmode': 'xml'}
        if api_key:
            fetch_params['api_key'] = api_key
        try:
            fr = requests.get(f"{base}/efetch.fcgi", params=fetch_params, timeout=60)
            fr.raise_for_status()
            papers.extend(_parse_xml(fr.content))
        except Exception as e:
            print(f"PubMed efetch 失败: {e}", file=sys.stderr)
    return papers

def _parse_xml(content) -> list:
    """解析 PubMed XML，提取全字段（含结构化摘要标签、MeSH、publication type）"""
    root = ET.fromstring(content)
    papers = []
    for article in root.findall('.//PubmedArticle'):
        title_el = article.find('.//ArticleTitle')
        title = ''.join(title_el.itertext()) if title_el is not None else ''

        authors = []
        for au in article.findall('.//Author'):
            ln, fn = au.find('LastName'), au.find('ForeName')
            if ln is not None and ln.text:
                name = f"{fn.text} {ln.text}" if fn is not None and fn.text else ln.text
                authors.append(name)

        year_el = article.find('.//PubDate/Year') or article.find('.//DateCompleted/Year')
        year = int(year_el.text[:4]) if year_el is not None and (year_el.text or '')[:4].isdigit() else None

        venue_el = article.find('.//Journal/Title')
        venue = venue_el.text if venue_el is not None else ''

        pmid_el = article.find('.//PMID')
        pmid = pmid_el.text if pmid_el is not None else ''

        doi_el = article.find('.//ArticleId[@IdType="doi"]')
        doi = doi_el.text if doi_el is not None else ''

        # 结构化摘要：保留 BACKGROUND/METHODS 等标签
        parts = []
        for at in article.findall('.//Abstract/AbstractText'):
            label = at.get('Label')
            text = ''.join(at.itertext()).strip()
            if text:
                parts.append(f"{label}: {text}" if label else text)
        abstract = ' '.join(parts)

        # Publication type（循证分级的关键字段）
        pub_types = [pt.text for pt in article.findall('.//PublicationType') if pt.text]

        # MeSH 主题词
        keywords = [mh.findtext('DescriptorName') for mh in article.findall('.//MeshHeading')]
        kw_str = '; '.join(k for k in keywords if k)

        # 通讯作者：取含 email 的 affiliation（PubMed 常规在最后作者名下）
        corr, corr_aff, corr_email = '', '', ''
        for au in article.findall('.//Author'):
            aff_el = au.find('.//AffiliationInfo/Affiliation')
            if aff_el is not None and aff_el.text and '@' in aff_el.text:
                ln2, fn2 = au.find('LastName'), au.find('ForeName')
                corr = f"{fn2.text} {ln2.text}" if ln2 is not None and fn2 is not None else (ln2.text if ln2 is not None else '')
                aff_txt = aff_el.text.strip()
                import re as _re
                em = _re.search(r'[\w.+-]+@[\w.-]+', aff_txt)
                corr_email = em.group(0) if em else ''
                corr_aff = aff_txt.split('(')[0].strip()
                break
        papers.append({
            'title': title,
            'authors': authors,
            'corr': corr,
            'corr_aff': corr_aff,
            'corr_email': corr_email,
            'year': year,
            'citations': 0,  # PubMed API 不提供引用数
            'venue': venue,
            'publication_type': '; '.join(pub_types),
            'keywords': kw_str,
            'doi': doi,
            'pmid': pmid,
            'abstract': abstract,
            'url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else '',
            'source': 'PubMed',
        })
    return [p for p in papers if p['title']]

def main():
    parser = argparse.ArgumentParser(description='PubMed 医学文献搜索')
    parser.add_argument('--query', required=True, help='检索式（支持 PubMed 语法）')
    parser.add_argument('--max_results', type=int, default=100, help='返回数量')
    parser.add_argument('--years', type=int, default=10, help='回溯年数')
    parser.add_argument('--article_type', default=None,
                        help="文献类型过滤器，如 'Randomized Controlled Trial'、'Meta-Analysis'、"
                             "'Systematic Review'、'Practice Guideline'，可用 OR 组合")
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()

    papers = search_pubmed(args.query, args.max_results, args.years, args.article_type)

    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 PubMed: {args.query}" + (f" [{args.article_type}][pt]" if args.article_type else ''))
        print(f"✅ 找到 {len(papers)} 篇")
        for i, paper in enumerate(papers[:10], 1):
            print(f"\n[{i}] {paper['title']}")
            print(f"    {paper['publication_type'][:60]}")
            print(f"    {paper['venue']} | {paper['year']} | PMID:{paper['pmid']} | DOI:{paper['doi']}")

if __name__ == "__main__":
    main()
