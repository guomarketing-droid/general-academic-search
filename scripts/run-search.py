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
    cmd = ["python", "-X", "utf8", str(script_path)] + list(args)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout,
                                encoding='utf-8', errors='replace')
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

WANFANG_CALLS = 0  # 本次会话万方 API 调用计数（计费意识提示用）
ZH_QUERY_USED = ''  # 万方实际使用的检索式（含年份限定，报告/摘要展示用）

def _build_zh_expr(query, expr, years):
    """组装万方最终检索式：AI 扩展式（或原词）+ 年份限定（PQ 语法已实测）"""
    global ZH_QUERY_USED
    base = expr or query
    if years and 'PublishYear' not in base and '年份' not in base:
        from datetime import datetime
        this_year = datetime.now().year
        base = f"({base}) AND PublishYear:[{this_year - years + 1} TO {this_year}]"
    ZH_QUERY_USED = base
    return base

def search_wanfang_zh(query, need, expr=None, years=None):
    """万方数据中文检索（需 WANFANG_APP_KEY，未配置时自动跳过）"""
    global WANFANG_CALLS
    if need <= 0:
        return []
    if not os.getenv('WANFANG_APP_KEY'):
        print("   ⏭️ 万方源未配置 WANFANG_APP_KEY，跳过（运行 python scripts/setup-wanfang.py --guide 智能引导注册）")
        return []
    zh_expr = _build_zh_expr(query, expr, years)
    print(f"⏳ 万方数据补充 {need} 篇...")
    papers = []
    # 万方官方建议 rows≤50，分页拉取
    start = 0
    while len(papers) < need:
        want = min(50, need - len(papers))
        WANFANG_CALLS += 1
        batch = run_python_script(
            "search-wanfang.py",
            "--query", zh_expr,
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
    """中文关键词→英文：词典精确/子串匹配 → 千帆 LLM 翻译 → 原词"""
    if not is_chinese(query):
        return query
    from translations import MEDICAL_DICT, GENERAL_DICT
    merged = {**GENERAL_DICT, **MEDICAL_DICT}
    # 1) 词典精确匹配
    if query in merged:
        return merged[query]
    # 2) 词典子串匹配：取 query 中包含的最长词典键，逐段替换（"财务报表分析"→"financial statement 分析"…）
    hit = None
    for k in sorted(merged, key=len, reverse=True):
        if k in query:
            hit = k
            break
    if hit:
        # 只有当命中词覆盖 query 大部分内容时才替换（避免"财务报表分析"只换掉"报表"类碎片）
        if len(hit) >= max(2, len(query) - 2):
            print(f"   📖 词典翻译: '{query}' → '{merged[hit]}'")
            return merged[hit]
    # 3) 千帆 LLM 翻译（AI-Search key 有 LLM 权限时可用，401 则回退）
    api_key = os.getenv('BAIDU_API_KEY')
    if api_key:
        try:
            import urllib.request
            payload = {
                'messages': [{'role': 'user', 'content': f'把以下中文检索词翻译成英文学术检索词（PubMed/Crossref 用）。只返回英文翻译本身，不要解释、不要引号、不要句号。如果是多个概念用 AND 连接。检索词：{query}'}],
                'model': 'ernie-4.5-turbo-32k',
                'stream': False,
                'max_completion_tokens': 100,
            }
            req = urllib.request.Request(
                'https://qianfan.baidubce.com/v2/chat/completions',
                data=json.dumps(payload).encode(), method='POST',
                headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'})
            with urllib.request.urlopen(req, timeout=30) as r:
                result = json.loads(r.read().decode())
            en = result.get('choices', [{}])[0].get('message', {}).get('content', '').strip().strip('"\'。.')
            if en and not is_chinese(en):
                print(f"   🌐 LLM翻译: '{query}' → '{en}'")
                return en
        except Exception as e:
            print(f"   ⚠️ LLM翻译失败({str(e)[:40]})，使用原词")
    else:
        print("   ⚠️ 未配置 BAIDU_API_KEY，无法自动翻译，英文源将使用原中文词（建议配置）")
    return query

def is_chinese(text):
    chinese_chars = len([c for c in text if '\u4e00' <= c <= '\u9fff'])
    return chinese_chars > len(text) * 0.3

# \u82f1\u6587\u533b\u5b66\u5173\u952e\u8bcd\uff08pharma \u6a21\u5f0f\u81ea\u52a8\u68c0\u6d4b\u7528\uff09
EN_MEDICAL_WORDS = [
    'anemia', 'leukemia', 'lymphoma', 'cancer', 'tumor', 'diabetes', 'hypertension',
    'stroke', 'dialysis', 'chemotherapy', 'immunotherapy', 'vaccine', 'infection',
    'clinical trial', 'patient', 'disease', 'therapy', 'drug', 'dose', 'efficacy',
    'safety', 'adverse', 'diagnosis', 'treatment', 'medical', 'medicine', 'nursing',
    'pubmed', 'mesh', 'randomized', 'placebo', 'oncology', 'cardiology', 'nephrology',
]

def is_medical(query):
    """\u533b\u5b66\u5173\u952e\u8bcd\u68c0\u6d4b\uff08\u4e2d\u82f1\u6587\uff09"""
    from translations import MEDICAL_DICT
    if any(zh in query for zh in MEDICAL_DICT):
        return True
    q = query.lower()
    return any(w in q for w in EN_MEDICAL_WORDS)

def search_pubmed_dimensions(en_query, total=100, years=10):
    """PubMed \u5faa\u8bc1\u5206\u7ef4\u5ea6\u68c0\u7d22\uff1aRCT/Meta/SR \u2192 \u6307\u5357 \u2192 \u7efc\u5408\u8865\u5145\uff08[pt] \u8fc7\u6ee4\u5668\uff09
    en_query \u652f\u6301\u5b8c\u6574 PubMed \u68c0\u7d22\u5f0f\uff08AI \u751f\u6210\u7684 OR \u6269\u5c55\u5f0f\u76f4\u901a\uff09"""
    print(f"\u23f3 PubMed \u5faa\u8bc1\u5206\u7ef4\u5ea6\u68c0\u7d22...")
    papers = []
    seen_pmids = set()
    dimensions = [
        ('Randomized Controlled Trial[pt] OR Clinical Trial[pt]', round(total * 0.4)),
        ('Systematic Review[pt] OR Meta-Analysis[pt]', round(total * 0.3)),
        ('Practice Guideline[pt] OR Guideline[pt]', round(total * 0.15)),
        (None, total),  # \u7efc\u5408\u8865\u5145\u5230\u76ee\u6807
    ]
    for pt_filter, quota in dimensions:
        if len(papers) >= total:
            break
        label = pt_filter.split('[')[0].strip() if pt_filter else '\u7efc\u5408'
        batch = run_python_script(
            "search-pubmed.py",
            "--query", en_query,
            "--max_results", str(quota),
            "--years", str(years),
            "--article_type", pt_filter,
            "--json",
            timeout=90,
        ) if pt_filter else run_python_script(
            "search-pubmed.py", "--query", en_query, "--max_results", str(total),
            "--years", str(years), "--json", timeout=90)
        new = [p for p in batch if p.get('pmid') and p['pmid'] not in seen_pmids]
        seen_pmids.update(p.get('pmid') for p in new)
        papers.extend(new)
        print(f"   \u2705 PubMed[{label}]: +{len(new)} \u7bc7")
        time.sleep(0.4)
    print(f"    PubMed \u5206\u7ef4\u5ea6\u5408\u8ba1: {len(papers)} \u7bc7")
    return papers

def auto_export(query, zh_papers, en_papers):
    """\u641c\u7d22\u5b8c\u6210\u540e\u81ea\u52a8\u5bfc\u51fa CSV/xlsx/BibTeX/GB-T/RIS"""
    try:
        from export import export_all
        all_papers = zh_papers + en_papers
        stem = query.replace(' ', '_')[:40] + '_' + time.strftime('%m%d')
        out_dir = str(RESULTS_DIR / "exports")
        files = export_all(all_papers, out_dir, stem)
        return files
    except Exception as e:
        print(f"\u26a0\ufe0f \u81ea\u52a8\u5bfc\u51fa\u5931\u8d25: {e}")
        return {}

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

def quality_gate(zh_papers, en_papers, query):
    """
    质量闸：进入保存/导出前的三道过滤
    A) 语言一致性：英文池只留英文标题，中文池只留中文标题（跨语言错配=检索无效证据）
    B) 元数据完整性：title 必有 + (year/venue/abstract/keywords/doi 至少2项)，venue='Unknown' 归空
    C) 噪声排除：书评（评《…》/书评）、无作者无年份无来源的三无记录
    返回 (zh, en, stats)
    """
    stats = {'zh_in': len(zh_papers), 'en_in': len(en_papers),
             'dropped': {'lang_mismatch': 0, 'thin_metadata': 0, 'noise': 0}}
    NOISE_PATTERNS = ('评《', '书评', '读《', '荐书')

    def _has_zh(text):
        return sum(1 for c in (text or '') if '一' <= c <= '鿿') > 1

    def _clean(p):
        if p.get('venue') in ('Unknown', 'unknown'):
            p['venue'] = ''
        return p

    def _keep(p, expect_zh):
        title = p.get('title') or ''
        if not title:
            return False, 'thin_metadata'
        # C) 噪声
        if any(pat in title for pat in NOISE_PATTERNS):
            return False, 'noise'
        # A) 语言一致性
        is_zh = _has_zh(title)
        if is_zh != expect_zh:
            return False, 'lang_mismatch'
        # B) 元数据完整性：除标题外至少 2 项实质内容
        filled = sum(1 for f in ('year', 'venue', 'abstract', 'keywords', 'doi', 'pmid', 'authors') if p.get(f))
        if filled < 2:
            return False, 'thin_metadata'
        return True, None

    zh_out, en_out = [], []
    for p in zh_papers:
        ok, why = _keep(p, expect_zh=True)
        if ok: zh_out.append(_clean(p))
        else: stats['dropped'][why] += 1
    for p in en_papers:
        ok, why = _keep(p, expect_zh=False)
        if ok: en_out.append(_clean(p))
        else: stats['dropped'][why] += 1

    # 翻译失败检测：英文池被大量语言错配过滤 → 提示检索词翻译有问题
    if stats['en_in'] > 20 and stats['dropped']['lang_mismatch'] > stats['en_in'] * 0.5:
        print(f"   ⚠️ 英文池 {stats['dropped']['lang_mismatch']}/{stats['en_in']} 条为中文标题——中文词未成功翻译，英文源检索基本无效")

    total_drop = sum(stats['dropped'].values())
    if total_drop:
        print(f"   🧹 质量闸: 丢弃 {total_drop} 条"
              f"（语言错配 {stats['dropped']['lang_mismatch']} / 元数据过薄 {stats['dropped']['thin_metadata']} / 噪声 {stats['dropped']['noise']}）")
    return zh_out, en_out, stats

def search_more_zh(query, existing_zh, target_total=200, expr=None, years=None):
    """搜索更多中文文献"""
    current = len(existing_zh)
    need = target_total - current
    if need <= 0:
        return []
    
    print(f"\n📖 继续搜索中文文献（当前{current}篇，目标{target_total}篇）:")

    # 先用万方深页补充（覆盖学位论文，与百度学术互补）
    existing_titles = {p['title'] for p in existing_zh}
    papers = []
    wanfang_papers = search_wanfang_zh(query, need, expr, years)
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
        print("用法: python run-search.py <关键词> [--pharma|--general] [--en-query \"专业检索式\"] [--years N] [--continue]")
        print("示例:")
        print("  python run-search.py 强化学习              # 全科模式（自动检测医学词切 pharma）")
        print("  python run-search.py 缺铁性贫血 --pharma   # 强制医学模式")
        print('  python run-search.py "GLP-1受体激动剂" --pharma --years 3 \\')
        print('       --en-query "(\'GLP-1\' OR \'glucagon-like peptide-1\' OR semaglutide OR tirzepatide OR retatrutide OR orforglipron)"')
        print("")
        print("说明:")
        print("  --en-query  AI 预生成的 PubMed 专业检索式（同义词/缩写/药物名 OR 扩展），覆盖内部翻译")
        print("  --years     PubMed 回溯年限（默认 10）")
        print("  pharma 医学模式: PubMed[pt]分维度(英文主力) + 万方(中文主力) + Crossref校验；跳过百度学术/arXiv")
        print("  general 全科模式: OpenAlex(英文主力) + S2/arXiv + 百度学术+万方(中文) + Crossref校验")
        sys.exit(1)

    query = sys.argv[1]
    continue_mode = "--continue" in sys.argv
    force_pharma = "--pharma" in sys.argv
    force_general = "--general" in sys.argv
    # AI 预生成的专业检索式（同义词/缩写/药物名 OR 扩展），覆盖内部翻译——专业检索的正确入口
    en_query_override = None
    if "--en-query" in sys.argv:
        en_query_override = sys.argv[sys.argv.index("--en-query") + 1]
    zh_query_override = None
    if "--zh-query" in sys.argv:
        zh_query_override = sys.argv[sys.argv.index("--zh-query") + 1]
    if zh_query_override:
        print(f"📝 使用 AI 生成中文检索式: {zh_query_override[:60]}...")
    years = 10
    if "--years" in sys.argv:
        years = int(sys.argv[sys.argv.index("--years") + 1])
    if en_query_override:
        print(f"📝 使用 AI 生成检索式: {en_query_override[:80]}{'...' if len(en_query_override) > 80 else ''}")

    load_env()

    # profile 决策：显式指定 > 医学词自动检测
    if force_pharma:
        profile = 'pharma'
    elif force_general:
        profile = 'general'
    else:
        profile = 'pharma' if is_medical(query) else 'general'

    print("="*60)
    if continue_mode:
        print(f"🔍 继续搜索更多: {query}")
    else:
        print(f"🔍 多源学术搜索: {query}")
    print(f"📋 模式: {'医学 pharma' if profile=='pharma' else '全科 general'}"
          + ('（检测到医学关键词，可用 --general 强制全科）' if profile=='pharma' and not force_pharma else ''))
    print("="*60)

    is_zh = is_chinese(query)
    print(f"🌐 语言: {'中文' if is_zh else '英文'}")
    print()

    start_time = time.time()
    en_query = query  # 默认同原词；中文分支会被翻译覆盖（防英文全科分支未定义）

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

        new_zh = search_more_zh(query, zh_papers, 200, zh_query_override, years)
        zh_papers = zh_papers + new_zh

        en_query = translate_keyword(query)
        new_en = search_more_en(en_query, en_papers, 200)
        en_papers = en_papers + new_en

    elif profile == 'pharma':
        # ===== 医学模式：PubMed 英文主力 + 万方中文主力 + Crossref 校验 =====
        print("📚 医学模式: PubMed(英文主力) + 万方(中文主力) + Crossref(校验)")
        print("   ⏭️ 跳过: 百度学术（元数据质量差，万方为中文正典库）、arXiv（医学无预印本价值）")
        print()

        if is_zh:
            # 中文主力：万方（中华医学会系列等独家刊）
            print("📖 中文文献（万方主力，目标100篇）:")
            zh_papers = search_wanfang_zh(query, 100, zh_query_override, years)
            if len(zh_papers) < 100:
                need = 100 - len(zh_papers)
                crossref_papers = search_crossref_zh(query, need)
                zh_papers = zh_papers + crossref_papers
            print(f"   📊 中文总计: {len(zh_papers)} 篇\n")

            en_query = translate_keyword(query)
        else:
            en_query = query
        if en_query_override:
            en_query = en_query_override

        # 英文主力：PubMed 循证分维度
        print(f"📖 英文文献（PubMed 分维度，目标100篇）:")
        print(f"   检索词: '{en_query}'")
        en_papers = search_pubmed_dimensions(en_query, 100, years)
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            semantic_papers = search_semantic_scholar(en_query, need)
            existing_pmids = {p.get('pmid') for p in en_papers if p.get('pmid')}
            semantic_papers = [p for p in semantic_papers if not p.get('pmid') or p['pmid'] not in existing_pmids]
            en_papers = en_papers + semantic_papers
        print(f"   📊 英文总计: {len(en_papers)} 篇\n")

    elif is_zh:
        # ===== 全科模式·中文关键词 =====
        print("📚 全科模式·中文关键词: 100篇中文 + 100篇英文")
        print()

        # 中文部分：百度 → 万方 → Crossref
        print("📖 中文文献（目标100篇）:")
        zh_papers = search_baidu_100(query)
        if len(zh_papers) < 100:
            need = 100 - len(zh_papers)
            wanfang_papers = search_wanfang_zh(query, need, zh_query_override, years)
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
        if en_query_override:
            en_query = en_query_override
        print(f"📖 英文文献（目标100篇）:")
        print(f"   检索词: '{en_query}'")

        print("   📝 搜索策略: Semantic Scholar → arXiv → OpenAlex")

        en_papers = search_semantic_scholar(en_query, 100)
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            print("   ⏱️ 等待5秒后搜索arXiv...")
            time.sleep(5)
            arxiv_papers = search_arxiv_100(en_query)
            existing_titles = {p['title'].lower() for p in en_papers}
            new_arxiv = [p for p in arxiv_papers if p['title'].lower() not in existing_titles]
            en_papers = new_arxiv + en_papers
            en_papers = en_papers[:100]
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            openalex_papers = search_openalex(en_query, need)
            en_papers = en_papers + openalex_papers
        print(f"   📊 英文总计: {len(en_papers)} 篇\n")
    else:
        # ===== 全科模式·英文关键词 =====
        print("📚 全科模式·英文关键词: 100篇英文")
        print("   📝 搜索策略: OpenAlex(全科主力) → Semantic Scholar → arXiv(预印本)")
        print()
        en_papers = search_openalex(query, 100)
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            semantic_papers = search_semantic_scholar(query, need)
            en_papers = en_papers + semantic_papers
        if len(en_papers) < 100:
            need = 100 - len(en_papers)
            en_papers = en_papers + search_arxiv_100(query)
        # 医学词自动补 PubMed
        if is_medical(query):
            print("   🏥 检测到医学关键词，追加 PubMed")
            en_papers = search_pubmed_dimensions(en_query_override or query, 100, years) + en_papers
        print(f"   📊 英文总计: {len(en_papers)} 篇\n")

    # 质量闸（保存/导出前过滤）
    print("\n🚪 质量闸:")
    zh_papers, en_papers, qstats = quality_gate(zh_papers, en_papers, query)

    # 汇总
    print("="*60)
    print("📊 搜索结果汇总:")
    print(f"   中文文献: {len(zh_papers)} 篇")
    print(f"   英文文献: {len(en_papers)} 篇")
    print(f"   总计: {len(zh_papers) + len(en_papers)} 篇")
    print("="*60)

    # 保存 JSON
    json_file = save_results(query, zh_papers, en_papers)

    # 自动导出 CSV/xlsx/BibTeX/GB-T/RIS
    print("\n📤 自动导出:")
    export_files = auto_export(query, zh_papers, en_papers)

    # 生成查询报告（docx 用户主交付 + md 内部版）+ 对话摘要（双交付物：查询报告.docx + 文献清单.csv）
    try:
        from report import generate_report, generate_report_docx, print_dialog_summary
        report_meta = {
            'mode': profile, 'duration': f"{time.time() - start_time:.0f}",
            'en_query': en_query, 'zh_query': ZH_QUERY_USED or query, 'years': years,
            'wanfang_calls': WANFANG_CALLS,
            'quality_stats': qstats, 'export_files': export_files, 'json_file': json_file,
        }
        report_md = generate_report(query, zh_papers, en_papers, report_meta,
                                    str(RESULTS_DIR / "exports"))
        report_meta['report_docx'] = '（生成中）'
        report_docx = generate_report_docx(query, zh_papers, en_papers, report_meta,
                                           str(RESULTS_DIR / "exports"))
        report_meta['report_docx'] = report_docx
        export_files['report_docx'] = report_docx
        print(f"\n📄 查询报告(docx): {report_docx}")
        print(f"   查询报告(md):  {report_md}")
        print_dialog_summary(query, zh_papers, en_papers, report_meta, report_docx, report_md)
    except Exception as e:
        print(f"⚠️ 报告生成失败: {e}")

if __name__ == "__main__":
    main()