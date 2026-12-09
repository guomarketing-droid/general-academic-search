#!/usr/bin/env python3
"""
PubMed 医学文献搜索（使用 NCBI E-utilities API）
"""

import requests
import sys
import argparse
import json
import xml.etree.ElementTree as ET

def search_pubmed(query: str, max_results: int = 100) -> list:
    """搜索 PubMed 数据库"""
    
    # 第一步：搜索获取 PMIDs
    search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    search_params = {
        'db': 'pubmed',
        'term': query,
        'retmax': max_results,
        'retmode': 'json',
        'sort': 'relevance'
    }
    
    try:
        response = requests.get(search_url, params=search_params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        pmids = data.get('esearchresult', {}).get('idlist', [])
        
        if not pmids:
            return []
        
        # 第二步：获取详细信息
        fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        fetch_params = {
            'db': 'pubmed',
            'id': ','.join(pmids),
            'retmode': 'xml'
        }
        
        fetch_response = requests.get(fetch_url, params=fetch_params, timeout=30)
        fetch_response.raise_for_status()
        
        # 解析 XML
        root = ET.fromstring(fetch_response.content)
        papers = []
        
        for article in root.findall('.//PubmedArticle'):
            # 标题
            title_elem = article.find('.//ArticleTitle')
            title = title_elem.text if title_elem is not None else ''
            
            # 作者
            authors = []
            for author in article.findall('.//Author'):
                last_name = author.find('LastName')
                fore_name = author.find('ForeName')
                if last_name is not None:
                    name = last_name.text
                    if fore_name is not None:
                        name = f"{fore_name.text} {name}"
                    authors.append(name)
            
            # 年份
            year_elem = article.find('.//PubDate/Year')
            if year_elem is None:
                year_elem = article.find('.//DateCompleted/Year')
            year = int(year_elem.text) if year_elem is not None else None
            
            # 期刊
            journal_elem = article.find('.//Journal/Title')
            venue = journal_elem.text if journal_elem is not None else 'PubMed'
            
            # PMID
            pmid_elem = article.find('.//PMID')
            pmid = pmid_elem.text if pmid_elem is not None else ''
            
            # DOI
            doi_elem = article.find('.//ArticleId[@IdType="doi"]')
            doi = doi_elem.text if doi_elem is not None else ''
            
            # 摘要
            abstract_elem = article.find('.//Abstract/AbstractText')
            abstract = abstract_elem.text if abstract_elem is not None else ''
            
            paper = {
                'title': title,
                'authors': authors,
                'year': year,
                'citations': 0,  # PubMed API 不提供引用数
                'venue': venue,
                'doi': doi,
                'pmid': pmid,
                'abstract': abstract,
                'url': f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else '',
                'source': 'PubMed'
            }
            papers.append(paper)
        
        return papers
    except Exception as e:
        print(f"PubMed 搜索失败：{e}", file=sys.stderr)
        return []

def main():
    parser = argparse.ArgumentParser(description='PubMed 医学文献搜索')
    parser.add_argument('--query', required=True, help='搜索关键词')
    parser.add_argument('--max_results', type=int, default=100, help='返回数量')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()
    
    papers = search_pubmed(args.query, args.max_results)
    
    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 正在搜索 PubMed: {args.query}")
        print(f"✅ 找到 {len(papers)} 篇论文")
        
        for i, paper in enumerate(papers[:10], 1):
            print(f"\n[{i}] {paper['title']}")
            if paper['authors']:
                print(f"    作者：{', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}")
            if paper['year']:
                print(f"    年份：{paper['year']}")
            if paper['venue']:
                print(f"    期刊：{paper['venue']}")
            if paper['doi']:
                print(f"    DOI: {paper['doi']}")
            if paper['url']:
                print(f"    URL: {paper['url']}")

if __name__ == "__main__":
    main()
