#!/usr/bin/env python3
"""
百度学术搜索（使用百度千帆学术搜索 API）
独立实现，不依赖外部技能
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
                if line.startswith('BAIDU_API_KEY='):
                    key = line.strip().split('=', 1)[1]
                    if key and not os.getenv('BAIDU_API_KEY'):
                        os.environ['BAIDU_API_KEY'] = key
                    break

def search_baidu_scholar(query: str, page: int = 0, include_abstract: bool = False) -> list:
    """
    使用百度千帆智能搜索 API 搜索学术文献

    API 端点: https://qianfan.baidubce.com/v2/ai_search/chat/completions
    备用端点: https://qianfan.baidubce.com/v2/tools/baidu_scholar/search (已下线)

    需要设置环境变量：BAIDU_API_KEY（或放置 .env 文件）
    """
    load_env()  # 自动加载 .env
    api_key = os.getenv('BAIDU_API_KEY')
    if not api_key:
        print("❌ 错误：请设置环境变量 BAIDU_API_KEY", file=sys.stderr)
        print("获取方式：https://console.bce.baidu.com/ai-search/qianfan/ais/console/apiKey", file=sys.stderr)
        return []

    url = "https://qianfan.baidubce.com/v2/ai_search/chat/completions"

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}'
    }

    # 构造学术搜索专用的prompt
    search_prompt = (
        f"请搜索关于「{query}」的学术文献和研究成果。"
        "请列出找到的相关论文标题、作者、发表年份、期刊/来源。"
        "重点关注近年来的研究进展。"
    )

    payload = {
        'messages': [{'role': 'user', 'content': search_prompt}],
        'model': 'ernie-4.5-turbo-32k',
        'search_source': 'baidu_search_v2',
        'resource_type_filter': [{'type': 'web', 'top_k': 10}],
        'stream': False,
        'search_mode': 'required',
        'enable_deep_search': False,
        'enable_corner_markers': True,
        'max_completion_tokens': '4096',
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=90)
        response.raise_for_status()
        result = response.json()

        # API返回格式：
        # - choices[0].message.content: AI总结内容
        # - references[]: 引用来源列表
        papers = []
        references = result.get('references', [])

        for ref in references:
            if ref.get('type') != 'web':
                continue

            year = None
            if ref.get('date'):
                year_str = str(ref.get('date', '')).split('-')[0]
                if year_str.isdigit():
                    year = int(year_str)

            paper = {
                'title': ref.get('title', ''),
                'authors': [],
                'year': year,
                'citations': 0,
                'venue': ref.get('web_anchor', ''),
                'abstract': ref.get('content', ''),
                'url': ref.get('url', ''),
                'source': '百度学术',
                'ai_summary': result.get('choices', [{}])[0].get('message', {}).get('content', '')
            }
            papers.append(paper)

        # 如果没有references但AI有总结，仍返回总结
        if not papers and result.get('choices', [{}])[0].get('message', {}).get('content'):
            papers = [{
                'title': f'百度AI搜索总结: {query}',
                'authors': [],
                'year': None,
                'citations': 0,
                'venue': '百度智能搜索',
                'abstract': result['choices'][0]['message']['content'],
                'url': '',
                'source': '百度学术',
                'ai_summary': result['choices'][0]['message']['content']
            }]

        return papers
    except Exception as e:
        print(f"百度学术搜索失败：{e}", file=sys.stderr)
        return []

def main():
    parser = argparse.ArgumentParser(description='百度学术搜索')
    parser.add_argument('--query', required=True, help='搜索关键词')
    parser.add_argument('--page', type=int, default=0, help='页码')
    parser.add_argument('--include_abstract', action='store_true', help='是否包含摘要')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    args = parser.parse_args()
    
    papers = search_baidu_scholar(args.query, args.page, args.include_abstract)
    
    if args.json:
        print(json.dumps(papers, ensure_ascii=False))
    else:
        print(f"🔍 正在搜索百度学术：{args.query}")
        print(f"✅ 找到 {len(papers)} 篇论文")
        
        # 显示结果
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
