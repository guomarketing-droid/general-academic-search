# API 文档

## 搜索源 API

### 百度学术
- **类型**：Python脚本
- **文件**：`scripts/search-baidu.py`
- **参数**：`--query`, `--page`, `--json`
- **限制**：需要 BAIDU_API_KEY

### OpenAlex
- **类型**：Python脚本
- **文件**：`scripts/search-openalex.py`
- **参数**：`--query`, `--max_results`, `--json`
- **限制**：免费，无需API Key

### Crossref
- **类型**：Python脚本
- **文件**：`scripts/search-crossref.py`
- **参数**：`--query`, `--rows`, `--json`
- **限制**：免费，无需API Key

### arXiv
- **类型**：TypeScript/Bun
- **文件**：`scripts/search-arxiv.ts`
- **限制**：可能有429速率限制

### Semantic Scholar
- **类型**：TypeScript/Bun
- **文件**：`scripts/search-semantic.ts`
- **限制**：可能有429速率限制

## 推荐执行方式

使用 `run-search.py`（Python脚本）：
```bash
python3 run-search.py "关键词"
python3 run-search.py "关键词" --continue
```
