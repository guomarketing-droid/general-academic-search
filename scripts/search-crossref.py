#!/usr/bin/env python3
"""
Crossref API 搜索
"""

import requests
import sys
import argparse
import json

def search_crossref(query: str, rows: int = 100, include_abstract: bool = True) -> list:
    """搜索 Crossref 数据库"""
    url = "https://api.crossref.org/works"
    fields = 'title,author,created,container-title,is-referenced-by-count,URL,DOI,type'
    if include_abstract:
        fields += ',abstract'
    params = {
        'query': query,
        'rows': rows,
        'sort': 'relevance',
        'select': fields
    }

    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get('message', {}).get('items', []):
            # Crossref 摘要是 JATS XML，去标签
            abstract = (item.get('abstract') or '')
            if abstract:
                import re
                abstract = re.sub(r'<[^>]+>', ' ', abstract)
                abstract = re.sub(r'\s+', ' ', abstract).strip()
            paper = {
                'title': ' '.join(item.get('title', [])),
                'authors': [f"{a.get('given', '')} {a.get('family', '')}".strip()
                           for a in item.get('author', [])],
                'year': item.get('created', {}).get('date-parts', [[0]])[0][0],
                'citations': item.get('is-referenced-by-count', 0),
                'venue': ' '.join(item.get('container-title', [])) or 'Unknown',
                'publication_type': item.get('type', ''),
                'doi': item.get('DOI', ''),
                'url': item.get('URL'),
                'abstract': abstract,
                'source': 'Crossref',
            }
            papers.append(paper)

        return papers
    except Exception as e:
        print(f"Crossref 搜索失败：{e}", file=sys.stderr)
        return []

def main():
    parser = argparse.ArgumentParser(description='Crossref 学术搜索')
    parser.add_argument('--query', required=True, help='搜索关键词')
    parser.add_argument('--rows', type=int, default=100, help='返回数量')
    parser.add_argument('--include_abstract', action='store_true', help='是否包含摘要')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()
    
    papers = search_crossref(args.query, args.rows, args.include_abstract)
    
    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 正在搜索 Crossref: {args.query}")
        print(f"✅ 找到 {len(papers)} 篇论文")
        
        # 显示前 10 篇
        for i, paper in enumerate(papers[:10], 1):
            print(f"\n[{i}] {paper['title']}")
            print(f"    作者：{', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}")
            print(f"    年份：{paper['year']} | 引用：{paper['citations']}")
            print(f"    期刊：{paper['venue']}")
            if paper.get('abstract'):
                abstract = paper['abstract'][:150] + '...' if len(paper['abstract']) > 150 else paper['abstract']
                print(f"    摘要：{abstract}")
            if paper['url']:
                print(f"    URL: {paper['url']}")

if __name__ == "__main__":
    main()
