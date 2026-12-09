#!/usr/bin/env python3
"""
万方数据搜索（使用万方数据开放平台 API）
官方接口文档：https://github.com/wanfangdata/wfdata-open-skills
独立实现，不依赖外部技能

API 端点: http://api.wfdata.com/openwanfang/getQuery
需要设置环境变量：WANFANG_APP_KEY（或放置 .env 文件）
获取方式：https://ai.wfdata.com/ 登录后自助创建 APPKEY
"""

import requests
import sys
import argparse
import os
import json
from pathlib import Path

def load_env():
    """自动加载 .env 文件中的 API Key"""
    env_file = Path(__file__).parent.parent / ".env"
    if env_file.exists():
        with open(env_file, encoding='utf-8') as f:
            for line in f:
                if line.startswith('WANFANG_APP_KEY='):
                    key = line.strip().split('=', 1)[1]
                    if key and not os.getenv('WANFANG_APP_KEY'):
                        os.environ['WANFANG_APP_KEY'] = key
                    break

def _field(doc_fields, *names):
    """从 fields 键值对中按候选键名取值"""
    for n in names:
        v = doc_fields.get(n)
        if v:
            if isinstance(v, list):
                v = v[0] if v else ''
            return str(v)
    return ''

def search_wanfang(query: str, rows: int = 50, start: int = 0, collections: list = None) -> list:
    """
    万方数据文献检索

    Args:
        query: 检索关键词（支持 PQ 表达式，如 "标题:人工智能 AND 年份:[2020 TO *]"）
        rows: 返回结果数量（官方建议不超过 50）
        start: 起始位置（分页）
        collections: 文献类型，默认中文期刊+学位论文
    """
    load_env()  # 自动加载 .env
    app_key = os.getenv('WANFANG_APP_KEY')
    if not app_key:
        print("⚠️ 未设置 WANFANG_APP_KEY，跳过万方源（获取：https://ai.wfdata.com/ 自助创建 APPKEY）", file=sys.stderr)
        return []

    if collections is None:
        # 中文场景默认：中文期刊 + 学位论文（万方的学位论文库是相对百度学术的增量价值）
        collections = ["OpenPeriodicalChi", "OpenThesis"]

    url = "http://api.wfdata.com/openwanfang/getQuery"
    headers = {'Content-Type': 'application/json', 'X-App-Key': app_key}
    payload = {
        'collections': collections,
        'query': query,
        'returned_fields': ['Title', 'Id', 'PublishYear', 'Abstract', 'Author', 'AuthorOrgan', 'Periodical', 'Keywords', 'DOI', 'URL', 'CitedCount'],
        'sort': {'sort_name': 'OfflineScore'},
        'rows': min(rows, 50),
        'start': start,
    }

    papers = []
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        if response.status_code != 200:
            print(f"万方搜索失败 HTTP {response.status_code}: {response.text[:150]}", file=sys.stderr)
            return []
        result = response.json()
        documents = result.get('documents', []) or []

        for doc in documents:
            f = doc.get('fields', {}) or {}
            # 年份
            year = None
            year_str = _field(f, 'PublishYear', 'Year', '年份')
            if year_str[:4].isdigit():
                year = int(year_str[:4])
            # 作者（可能是分号/逗号分隔字符串）
            authors_raw = _field(f, 'Author', 'Authors', '作者')
            authors = [a.strip() for a in authors_raw.replace(';', ',').split(',') if a.strip()] if authors_raw else []
            # 引用数
            cited = _field(f, 'CitedCount', 'Cited', '被引')
            citations = int(cited) if cited.isdigit() else 0
            # URL：优先返回的 URL 字段，兜底按 Id 构造详情页
            link = _field(f, 'URL', 'Url')
            doc_id = _field(f, 'Id', 'ID')
            if not link and doc_id:
                res_type = doc.get('resource_type', 'Periodical')
                link = f"https://d.wanfangdata.com.cn/periodical/{doc_id}" if res_type == 'Periodical' else f"https://d.wanfangdata.com.cn/{res_type.lower()}/{doc_id}"

            paper = {
                'title': _field(f, 'Title', '标题'),
                'authors': authors,
                'year': year,
                'citations': citations,
                'venue': _field(f, 'Periodical', 'Source', '刊名'),
                'abstract': _field(f, 'Abstract', '摘要'),
                'keywords': _field(f, 'Keywords', '关键词'),
                'doi': _field(f, 'DOI'),
                'url': link,
                'source': '万方',
                'resource_type': doc.get('resource_type', ''),
            }
            if paper['title']:
                papers.append(paper)

        return papers
    except Exception as e:
        print(f"万方搜索失败：{e}", file=sys.stderr)
        return []

def main():
    parser = argparse.ArgumentParser(description='万方数据搜索')
    parser.add_argument('--query', required=True, help='搜索关键词（支持 PQ 表达式）')
    parser.add_argument('--rows', type=int, default=50, help='返回结果数量（≤50）')
    parser.add_argument('--start', type=int, default=0, help='起始位置')
    parser.add_argument('--collections', default=None, help='文献类型，逗号分隔，如 OpenPeriodicalChi,OpenThesis')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()

    collections = args.collections.split(',') if args.collections else None
    papers = search_wanfang(args.query, args.rows, args.start, collections)

    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 正在搜索万方数据：{args.query}")
        print(f"✅ 找到 {len(papers)} 篇论文")
        for i, paper in enumerate(papers, 1):
            print(f"\n[{i}] {paper['title']}")
            if paper['authors']:
                print(f"    作者：{', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}")
            if paper['year']:
                print(f"    年份：{paper['year']}", end='')
            if paper['citations']:
                print(f" | 引用：{paper['citations']}", end='')
            print()
            if paper['venue']:
                print(f"    期刊：{paper['venue']}")
            if paper.get('abstract'):
                abstract = paper['abstract'][:150] + '...' if len(paper['abstract']) > 150 else paper['abstract']
                print(f"    摘要：{abstract}")
            if paper.get('url'):
                print(f"    URL: {paper['url']}")

if __name__ == "__main__":
    main()
