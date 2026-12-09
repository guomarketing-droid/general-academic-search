#!/usr/bin/env python3
"""
多源学术搜索 - 可靠执行脚本
完全按照 SKILL.md 文档执行
"""

import subprocess
import json
import os
import time
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).parent.parent  # 指向技能根目录
SCRIPTS_DIR = SKILL_DIR / "scripts"
RESULTS_DIR = SKILL_DIR / "search-results"

def load_env():
    env_file = SKILL_DIR / ".env"
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                if line.startswith('BAIDU_API_KEY='):
                    os.environ['BAIDU_API_KEY'] = line.strip().split('=', 1)[1]
                elif line.startswith('WANFANG_APP_KEY='):
                    os.environ['WANFANG_APP_KEY'] = line.strip().split('=', 1)[1]

def run_python_script(script_name, *args, timeout=60):
    script_path = SCRIPTS_DIR / script_name
    cmd = ["python", str(script_path)] + list(args)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if result.returncode == 0:
            for line in result.stdout.strip().split('\n'):
                if line.startswith('['):
                    return json.loads(line)
        return []
    except Exception as e:
        print(f"   ⚠️ {script_name} 失败: {e}")
        return []

def search_baidu_100(query):
    print("⏳ 搜索百度学术...")
    papers = []
    for page in range(10):
        result = run_python_script("search-baidu.py", "--query", query, "--page", str(page), "--json", timeout=30)
        papers.extend(result)
        if len(result) < 10:
            break
        time.sleep(0.3)
    print(f"   ✅ 百度学术: {len(papers)} 篇")
    return papers

def search_wanfang_zh(query, need):
    """万方数据中文检索（需 WANFANG_APP_KEY，未配置时自动跳过）"""
    if need <= 0:
        return []
    if not os.getenv('WANFANG_APP_KEY'):
        print("   ⏭️ 万方源未配置 WANFANG_APP_KEY，跳过（获取：https://ai.wfdata.com/）")
        return []
    print(f"⏳ 万方数据补充 {need} 篇...")
    papers = []
    # 万方官方建议 rows≤50，分页拉取
    start = 0
    while len(papers) < need:
        want = min(50, need - len(papers))
        batch = run_python_script(
            "search-wanfang.py",
            "--query", query,
            "--rows", str(want),
            "--start", str(start),
            "--json",
            timeout=60
        )
        papers.extend(batch)
        if len(batch) < want:
            break  # 无更多结果
        start += len(batch)
        time.sleep(0.3)
    print(f"   ✅ 万方数据: {len(papers)} 篇")
    return papers

def search_crossref_zh(query, need):
    if need <= 0:
        return []
    print(f"⏳ Crossref 补充 {need} 篇...")
    papers = run_python_script("search-crossref.py", "--query", query, "--rows", str(need), "--json", timeout=60)
    zh_papers = []
    for p in papers:
        title = p.get('title', '')
        chinese_chars = len([c for c in title if '\u4e00' <= c <= '\u9fff'])
        if chinese_chars > len(title) * 0.1:
            zh_papers.append(p)
    print(f"   ✅ Crossref 中文: {len(zh_papers)} 篇")
    return zh_papers

def search_arxiv_100(query):
    print("⏳ 搜索 arXiv...")
    papers = []
    
    # arXiv 策略：先等待3秒再请求，避免429
    print("   ⏱️ 等待3秒避免速率限制...")
    time.sleep(3)
    
    max_retries = 3
    retry_delay = 10  # 初始延迟10秒（arXiv更严格）
    
    for attempt in range(max_retries):
        try:
            import urllib.request
            import urllib.parse
            import xml.etree.ElementTree as ET
            
            if attempt > 0:
                print(f"   🔄 第{attempt+1}次重试，等待{retry_delay}秒...")
                time.sleep(retry_delay)
                retry_delay *= 2
            
            encoded_query = urllib.parse.quote(query)
            url = f"https://export.arxiv.org/api/query?search_query=all:{encoded_query}&start=0&max_results=100"
            
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/atom+xml'
            })
            
            with urllib.request.urlopen(req, timeout=60) as response:
                xml_data = response.read().decode('utf-8')
                
            root = ET.fromstring(xml_data)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            
            for entry in root.findall('atom:entry', ns):
                title = entry.find('atom:title', ns)
                authors = entry.findall('atom:author/atom:name', ns)
                published = entry.find('atom:published', ns)
                summary = entry.find('atom:summary', ns)
                pdf_link = entry.find('atom:link[@title="pdf"]', ns)
                
                if title is not None:
                    papers.append({
                        'title': title.text.strip().replace('\n', ' '),
                        'authors': [a.text for a in authors],
                        'year': int(published.text[:4]) if published else None,
                        'venue': 'arXiv',
                        'abstract': summary.text.strip() if summary else '',
                        'pdf': pdf_link.get('href') if pdf_link else None,
                        'source': 'arXiv',
                        'is_oa': True
                    })
            
            if papers:
                print(f"   ✅ arXiv: {len(papers)} 篇")
                return papers
                
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print(f"   ⚠️ arXiv 429限制")
                continue
            else:
                print(f"   ⚠️ arXiv HTTP错误: {e.code}")
                break
        except urllib.error.URLError as e:
            print(f"   ⚠️ arXiv 连接错误: {e}")
            break
        except Exception as e:
            print(f"   ⚠️ arXiv 失败: {str(e)[:50]}")
            break
    
    if not papers:
        print(f"   ⚠️ arXiv 不可用，将使用其他来源补充")
    return papers

def search_semantic_scholar(query, need):
    if need <= 0:
        return []
    print(f"⏳ Semantic Scholar 补充 {need} 篇...")
    papers = []
    
    # Semantic Scholar 速率限制：建议添加延迟和重试
    max_retries = 3
    retry_delay = 3  # 初始延迟3秒
    
    for attempt in range(max_retries):
        try:
            import urllib.request
            import urllib.parse
            
            # 添加延迟避免429
            if attempt > 0:
                print(f"   🔄 第{attempt+1}次重试，等待{retry_delay}秒...")
                time.sleep(retry_delay)
                retry_delay *= 2  # 指数退避
            
            # 分批获取，每批最多100篇
            batch_size = min(need, 100)
            encoded_query = urllib.parse.quote(query)
            url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={encoded_query}&limit={batch_size}&fields=title,authors,year,citationCount,venue,abstract,openAccessPdf"
            
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json'
            })
            
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode('utf-8'))
            
            for item in data.get('data', []):
                papers.append({
                    'title': item.get('title', ''),
                    'authors': [a.get('name', '') for a in item.get('authors', [])],
                    'year': item.get('publicationYear'),
                    'citations': item.get('citationCount', 0),
                    'venue': item.get('venue') or 'Unknown',
                    'abstract': item.get('abstract', ''),
                    'pdf': item.get('openAccessPdf', {}).get('url') if item.get('openAccessPdf') else None,
                    'source': 'Semantic Scholar',
                    'is_oa': item.get('openAccessPdf') is not None
                })
            
            if papers:
                print(f"   ✅ Semantic Scholar: {len(papers)} 篇")
                return papers
                
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print(f"   ⚠️ Semantic Scholar 429限制，等待重试...")
                continue
            else:
                print(f"   ⚠️ Semantic Scholar HTTP错误: {e.code}")
                break
        except Exception as e:
            print(f"   ⚠️ Semantic Scholar 失败: {e}")
            break
    
    if not papers:
        print(f"   ⚠️ Semantic Scholar 最终失败，返回0篇")
    return papers

def search_openalex(query, need):
    if need <= 0:
        return []
    print(f"⏳ OpenAlex 补充 {need} 篇...")
    papers = run_python_script("search-openalex.py", "--query", query, "--max_results", str(need), "--json", timeout=120)
    print(f"   ✅ OpenAlex: {len(papers)} 篇")
    return papers

def translate_keyword(query):
    translations = {
        '强化学习': 'reinforcement learning',
        '深度学习': 'deep learning',
        '神经网络': 'neural network',
        '数字孪生': 'digital twin',
        '无人机': 'UAV drone',
        '人工智能': 'artificial intelligence',
        '机器学习': 'machine learning',
    }
    return translations.get(query, query)

def is_chinese(text):
    chinese_chars = len([c for c in text if '\u4e00' <= c <= '\u9fff'])
    return chinese_chars > len(text) * 0.3

def save_results(query, zh_papers, en_papers):
    RESULTS_DIR.mkdir(exist_ok=True)
    timestamp = time.strftime("%Y-%m-%dT%H-%M-%S")
    
    result_file = RESULTS_DIR / f"search-results-{timestamp}.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump({
            'query': query,
            'timestamp': timestamp,
            'zh_count': len(zh_papers),
            'en_count': len(en_papers),
            'total': len(zh_papers) + len(en_papers),
            'zh_papers': zh_papers,
            'en_papers': en_papers
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 结果已保存: {result_file}")
    return result_file

def load_existing_results(query):
    """加载已有搜索结果"""
    # 查找最新的匹配文件
    pattern = f"search-results-{query.replace(' ', '_')}-*.json"
    files = list(RESULTS_DIR.glob("search-results-*.json"))
    
    if not files:
        return None
    
    # 按时间排序，取最新
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    
    for f in files:
        try:
            with open(f, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                if data.get('query') == query:
                    print(f"📂 找到已有结果: {f.name}")
                    print(f"   中文: {data.get('zh_count', 0)} 篇")
                    print(f"   英文: {data.get('en_count', 0)} 篇")
                    return data
        except:
            continue
    return None

def search_more_zh(query, existing_zh, target_total=200):
    """搜索更多中文文献"""
    current = len(existing_zh)
    need = target_total - current
    if need <= 0:
        return []
    
    print(f"\n📖 继续搜索中文文献（当前{current}篇，目标{target_total}篇）:")

    # 先用万方深页补充（覆盖学位论文，与百度学术互补）
    existing_titles = {p['title'] for p in existing_zh}
    papers = []
    wanfang_papers = search_wanfang_zh(query, need)
    papers.extend([p for p in wanfang_papers if p['title'] not in existing_titles])
    existing_titles.update(p['title'] for p in papers)

    # 再从百度第10页继续翻页
    start_page = 10
    max_pages = 20

    for page in range(start_page, max_pages):
        if len(papers) >= need:
            break
        result = run_python_script(
            "search-baidu.py",
            "--query", query,
            "--page", str(page),
            "--json",
            timeout=30
        )
        # 去重
        new_papers = [p for p in result if p['title'] not in existing_titles]
        papers.extend(new_papers)
        existing_titles.update(p['title'] for p in new_papers)
        print(f"   第{page}页: +{len(new_papers)} 篇新文献")
        time.sleep(0.3)

    print(f"   ✅ 新增中文: {len(papers)} 篇")
    return papers

def search_more_en(query, existing_en, target_total=200):
    """搜索更多英文文献"""
    current = len(existing_en)
    need = target_total - current
    if need <= 0:
        return []
    
    print(f"\n📖 继续搜索英文文献（当前{current}篇，目标{target_total}篇）:")
    
    papers = []
    
    # 尝试获取更多OpenAlex
    print(f"⏳ OpenAlex 补充 {need} 篇...")
    # 使用offset获取更多
    result = run_python_script(
        "search-openalex.py",
        "--query", query,
        "--max_results", str(need + 50),  # 多获取一些用于去重
        "--json",
        timeout=120
    )
    
    # 去重
    existing_titles = {p['title'].lower() for p in existing_en}
    new_papers = [p for p in result if p['title'].lower() not in existing_titles]
    papers.extend(new_papers[:need])  # 只取需要的数量
    
    print(f"   ✅ 新增英文: {len(papers)} 篇")
    return papers

def main():
    if len(sys.argv) < 2:
        print("用法: python run-search.py <关键词> [--continue]")
        print("示例:")
        print("  python run-search.py 强化学习          # 首次搜索")
        print("  python run-search.py 强化学习 --continue  # 搜索更多")
        sys.exit(1)
    
    query = sys.argv[1]
    continue_mode = "--continue" in sys.argv
    
    load_env()
    
    print("="*60)
    if continue_mode:
        print(f"🔍 继续搜索更多: {query}")
    else:
        print(f"🔍 多源学术搜索: {query}")
    print("="*60)

    is_zh = is_chinese(query)
    print(f"🌐 语言: {'中文' if is_zh else '英文'}")
    print()
    
    zh_papers = []
    en_papers = []
    
    # 检查是否继续模式
    existing_data = None
    if continue_mode:
        existing_data = load_existing_results(query)
        if not existing_data:
            print("⚠️ 未找到已有结果，执行首次搜索")
            continue_mode = False
    
    if continue_mode and existing_data:
        # 继续搜索模式
        print("📚 继续搜索模式: 补充更多文献")
        print()
        
        zh_papers = existing_data.get('zh_papers', [])
        en_papers = existing_data.get('en_papers', [])
        
        # 继续搜索中文
        new_zh = search_more_zh(query, zh_papers, 200)
        zh_papers = zh_papers + new_zh
        
        # 继续搜索英文
        en_query = translate_keyword(query)
        new_en = search_more_en(en_query, en_papers, 200)
        en_papers = en_papers + new_en
        
    elif is_zh:
        print("📚 中文关键词策略: 100篇中文 + 100篇英文")
        print()
        
        # 中文部分：百度 → 万方 → Crossref
        print("📖 中文文献（目标100篇）:")
        zh_papers = search_baidu_100(query)
        if len(zh_papers) < 100:
            need = 100 - len(zh_papers)
            wanfang_papers = search_wanfang_zh(query, need)
            # 去重合并
            existing_titles = {p['title'] for p in zh_papers}
            wanfang_papers = [p for p in wanfang_papers if p['title'] not in existing_titles]
            zh_papers = zh_papers + wanfang_papers
        if len(zh_papers) < 100:
            need = 100 - len(zh_papers)
            crossref_papers = search_crossref_zh(query, need)
            zh_papers = zh_papers + crossref_papers
        print(f"   📊 中文总计: {len(zh_papers)} 篇\n")
        
        # 英文部分
        en_query = translate_keyword(query)
        print(f"📖 英文文献（目标100篇）:")
        print(f"   翻译: '{query}' → '{en_query}'")
        
        # 策略调整：由于arXiv限制严格，先尝试Semantic Scholar
        print("   📝 搜索策略: Semantic Scholar → arXiv → OpenAlex")
        
        en_papers = search_semantic_scholar(en_query, 100)
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            # arXiv和Semantic Scholar之间添加延迟
            print("   ⏱️ 等待5秒后搜索arXiv...")
            time.sleep(5)
            arxiv_papers = search_arxiv_100(en_query)
            # 合并时优先保留arXiv（权重更高）
            existing_titles = {p['title'].lower() for p in en_papers}
            new_arxiv = [p for p in arxiv_papers if p['title'].lower() not in existing_titles]
            en_papers = new_arxiv + en_papers  # arXiv放前面
            en_papers = en_papers[:100]  # 截断到100篇
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            openalex_papers = search_openalex(en_query, need)
            en_papers = en_papers + openalex_papers
        print(f"   📊 英文总计: {len(en_papers)} 篇\n")
    else:
        # 英文关键词
        print("📚 英文关键词策略: 100篇英文")
        print()
        en_papers = search_arxiv_100(query)
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            semantic_papers = search_semantic_scholar(query, need)
            en_papers = en_papers + semantic_papers
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            openalex_papers = search_openalex(query, need)
            en_papers = en_papers + openalex_papers
        print(f"   📊 英文总计: {len(en_papers)} 篇\n")
    
    # 汇总
    print("="*60)
    print("📊 搜索结果汇总:")
    print(f"   中文文献: {len(zh_papers)} 篇")
    print(f"   英文文献: {len(en_papers)} 篇")
    print(f"   总计: {len(zh_papers) + len(en_papers)} 篇")
    print("="*60)
    
    # 保存结果
    save_results(query, zh_papers, en_papers)

if __name__ == "__main__":
    main()