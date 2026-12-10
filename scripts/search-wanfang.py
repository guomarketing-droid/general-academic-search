#!/usr/bin/env python3
"""
万方数据搜索（使用万方数据开放平台 API）
接口文档：https://github.com/wanfangdata/wfdata-open-skills（实际返回结构与官方文档有出入，以下按实测口径解析）

API 端点: https://api.wfdata.com/openwanfang/getQuery（必须 https，http 返回 400）
需要设置环境变量：WANFANG_APP_KEY（或放置 .env 文件）
获取方式：https://ai.wfdata.com/ 登录后自助创建 APPKEY

实测返回结构（2026-12-10）:
  顶层: documents / numFound / nextCursorMark / highlightResults
  documents[]: { resourceType: "Periodical"|"Thesis", uid, fields: {}, <resourceType 同名键>: {元数据82键} }
  元数据: Title[中,英] Creator[] PublishYear PeriodicalTitle Abstract[0] Keywords[] CitedCount DOI CorePeriodical
"""

import requests
import sys
import argparse
import os
import json
import time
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

def _one(meta, *names):
    """从元数据按键名取单值（数组取首元素）"""
    for n in names:
        v = meta.get(n)
        if v:
            if isinstance(v, list):
                v = v[0] if v else ''
            if isinstance(v, str) and v.strip():
                return v.strip()
            elif not isinstance(v, str):
                return v
    return ''

def _query_collection(app_key, collection, query, rows, start):
    """查询单个 collection，返回 documents 列表"""
    url = "https://api.wfdata.com/openwanfang/getQuery"
    payload = {
        'collections': [collection],
        'query': query,
        'sort': {'sort_name': 'OfflineScore'},
        'rows': min(rows, 50),
        'start': start,
    }
    last_err = None
    for attempt in range(3):
        try:
            r = requests.post(url, json=payload, headers={'X-App-Key': app_key}, timeout=30)
            if r.status_code == 200:
                return r.json().get('documents', []) or []
            last_err = f"HTTP {r.status_code}: {r.text[:120]}"
            break  # 4xx 不重试
        except Exception as e:
            last_err = str(e)
            time.sleep(1 + attempt)
    print(f"万方 {collection} 查询失败: {last_err}", file=sys.stderr)
    return []

def _parse_doc(doc):
    """解析单条 document 为统一 paper dict"""
    rt = doc.get('resourceType', '')
    meta = doc.get(rt) or doc.get('fields') or {}
    if not meta:
        return None
    # 标题：数组 [中文, 英文]
    titles = meta.get('Title') or []
    titles = [t for t in titles if isinstance(t, str) and t.strip()]
    title = titles[0] if titles else ''
    if not title:
        return None
    # 作者
    authors = [a.strip() for a in (meta.get('Creator') or []) if isinstance(a, str) and a.strip()]
    # 年份
    year = _one(meta, 'PublishYear', 'Year')
    if isinstance(year, str) and year[:4].isdigit():
        year = int(year[:4])
    elif not isinstance(year, int):
        year = None
    # 引用数
    cited = _one(meta, 'CitedCount', 'CitedByCount')
    citations = int(cited) if isinstance(cited, (int, str)) and str(cited).isdigit() else 0
    # 核心期刊标记
    core = _one(meta, 'CorePeriodical')
    # 详情页：期刊 Id=hnlgdxxb202602009，学位论文 Id=D04101405
    doc_id = _one(meta, 'Id')
    slug = {'Periodical': 'periodical', 'Thesis': 'thesis', 'Conference': 'conference',
            'Patent': 'patent', 'Standard': 'standard'}.get(rt, 'periodical')
    url = f"https://d.wanfangdata.com.cn/{slug}/{doc_id}" if doc_id else ''

    paper = {
        'title': title,
        'title_en': titles[1] if len(titles) > 1 else '',
        'authors': authors,
        'year': year,
        'citations': citations,
        'venue': _one(meta, 'PeriodicalTitle', 'DegreeGrantUnit', 'Organization') or ('学位论文' if rt == 'Thesis' else ''),
        'abstract': _one(meta, 'Abstract', 'Summary'),
        'keywords': '; '.join(k for k in (meta.get('Keywords') or []) if isinstance(k, str)),
        'doi': _one(meta, 'DOI'),
        'url': url,
        'source': '万方',
        'resource_type': rt,
        'is_core': bool(core and str(core).upper() not in ('NA', 'FALSE', '0', '')),
    }
    return paper

def search_wanfang(query: str, rows: int = 50, start: int = 0, collections: list = None, years: int = None) -> list:
    """
    万方数据文献检索

    Args:
        query: 检索关键词（支持 PQ 表达式，如 "(GLP-1 OR 司美格鲁肽) AND PublishYear:[2022 TO 2026]"）
        rows: 返回结果数量上限（混合类型时期刊:学位论文≈7:3）
        start: 起始位置（分页）
        collections: 文献类型，默认中文期刊+学位论文；混合查询实测只回首个类型，故拆分请求合并
        years: 回溯年限（自动追加 AND PublishYear:[start TO now]，query 已含年份时不重复加）
    """
    load_env()
    app_key = os.getenv('WANFANG_APP_KEY')
    if not app_key:
        print("⚠️ 未设置 WANFANG_APP_KEY，跳过万方源（获取：https://ai.wfdata.com/ 自助创建 APPKEY）", file=sys.stderr)
        return []

    if collections is None:
        collections = ['OpenPeriodicalChi', 'OpenThesis']

    if years and 'PublishYear' not in query and '年份' not in query:
        from datetime import datetime
        this_year = datetime.now().year
        query = f"({query}) AND PublishYear:[{this_year - years + 1} TO {this_year}]"

    papers = []
    if len(collections) == 1:
        docs = _query_collection(app_key, collections[0], query, rows, start)
        papers = [p for p in (_parse_doc(d) for d in docs) if p]
    else:
        # 混合类型按 7:3 配额分查（期刊为主，学位论文补深度）
        n_main = max(1, round(rows * 0.7))
        n_sub = max(1, rows - n_main)
        for col, n in [(collections[0], n_main), (collections[1], n_sub)]:
            docs = _query_collection(app_key, col, query, n, start)
            papers.extend(p for p in (_parse_doc(d) for d in docs) if p)

    return papers

def main():
    parser = argparse.ArgumentParser(description='万方数据搜索')
    parser.add_argument('--query', required=True, help='搜索关键词（支持 PQ 表达式）')
    parser.add_argument('--rows', type=int, default=50, help='返回结果数量（≤50/次）')
    parser.add_argument('--start', type=int, default=0, help='起始位置')
    parser.add_argument('--years', type=int, default=None, help='回溯年限（追加 PublishYear 过滤）')
    parser.add_argument('--collections', default=None, help='文献类型，逗号分隔，如 OpenPeriodicalChi,OpenThesis')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()

    collections = args.collections.split(',') if args.collections else None
    papers = search_wanfang(args.query, args.rows, args.start, collections, args.years)

    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 正在搜索万方数据：{args.query}")
        print(f"✅ 找到 {len(papers)} 篇论文")
        for i, paper in enumerate(papers, 1):
            core_mark = '《核心》' if paper.get('is_core') else ''
            type_mark = '[学位]' if paper.get('resource_type') == 'Thesis' else ''
            print(f"\n[{i}]{type_mark}{core_mark} {paper['title']}")
            if paper['authors']:
                print(f"    作者：{', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}")
            if paper['year']:
                print(f"    年份：{paper['year']}", end='')
            if paper['citations']:
                print(f" | 引用：{paper['citations']}", end='')
            print()
            if paper['venue']:
                print(f"    来源：{paper['venue']}")
            if paper.get('keywords'):
                print(f"    关键词：{paper['keywords'][:80]}")
            if paper.get('url'):
                print(f"    URL: {paper['url']}")

if __name__ == "__main__":
    main()
