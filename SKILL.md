---
name: multi-academic-search
description: 多源学术文献搜索技能，整合百度学术、万方数据、Crossref、Semantic Scholar、arXiv、OpenAlex、PubMed 七大搜索源。自动识别语言选择搜索源（中文→百度学术+万方+Crossref，英文→Semantic Scholar+arXiv+OpenAlex，医学→自动触发PubMed）。提供智能评分、结果去重、期刊等级标记、CSV/BibTeX导出功能。需要设置 BAIDU_API_KEY（百度学术）、WANFANG_APP_KEY（万方，可选）环境变量。
---

# Multi-Academic-Search 多源学术搜索

## 概述

本技能整合 7 大搜索源，自动根据关键词语言选择最优搜索策略，提供智能评分、结果去重、期刊等级标记、多格式导出功能。

## 快速开始

### 推荐方式（稳定可靠）

```bash
# 首次搜索（100篇中文 + 100篇英文）
python3 scripts/run-search.py "深度学习"

# 搜索更多（自动补充到200+篇）
python3 scripts/run-search.py "深度学习" --continue
```

### 备选方式（TypeScript）

```bash
bun scripts/main.ts --query "深度学习" --limit 200
```

## 搜索策略

| 关键词类型 | 中文文献 | 英文文献 |
|------------|----------|----------|
| 中文关键词 | 百度学术(100) → 万方补充 → Crossref补充 | arXiv → Semantic Scholar → OpenAlex |
| 英文关键词 | - | arXiv → Semantic Scholar → OpenAlex |
| 医学关键词 | - | PubMed → arXiv → Semantic Scholar → OpenAlex |

## 搜索源配置

| 搜索源 | 语言 | API Key | 特点 |
|--------|------|---------|------|
| 百度学术 | 中文 | BAIDU_API_KEY | 中文学术资源 |
| 万方数据 | 中文 | WANFANG_APP_KEY（可选） | 中文期刊+学位论文，未配置自动跳过 |
| Crossref | 中英文 | 免费 | DOI数据库 |
| Semantic Scholar | 英文 | 免费 | 引用数据全 |
| arXiv | 英文 | 免费 | 顶会预印本 |
| OpenAlex | 英文 | 免费 | 开放学术图谱 |
| PubMed | 英文 | 免费 | 医学文献 |

## 详细文档

- **评分系统**：见 [references/scoring-guide.md](references/scoring-guide.md)
- **API文档**：见 [references/api-docs.md](references/api-docs.md)
- **故障排除**：见 [references/troubleshooting.md](references/troubleshooting.md)

## 环境配置

```bash
# 创建 .env 文件
echo "BAIDU_API_KEY=your_key_here" > .env
echo "WANFANG_APP_KEY=your_key_here" >> .env   # 可选，万方源
```

获取 BAIDU_API_KEY：[百度智能云千帆平台](https://console.bce.baidu.com/ai-search/qianfan/ais/console/apiKey)

获取 WANFANG_APP_KEY：[万方开放平台](https://ai.wfdata.com/) 登录后自助创建（个人可申请，检索接口可试用；接口文档见 [wanfangdata/wfdata-open-skills](https://github.com/wanfangdata/wfdata-open-skills)）

## 依赖

```bash
pip3 install requests
```

## 输出文件

搜索完成后自动生成于 `search-results/` 目录：
- `search-results-{timestamp}.json` - 完整结果
- `search-results-zh-{timestamp}.json` - 中文结果
- `search-results-en-{timestamp}.json` - 英文结果
