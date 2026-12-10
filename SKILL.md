---
name: general-academic-search
description: 多源学术文献搜索技能，整合万方数据、PubMed、百度学术、Crossref、Semantic Scholar、arXiv、OpenAlex 七大搜索源，双模式自动切换（医学 pharma=PubMed循证分维度+万方中文主力；全科 general=OpenAlex主力+全学科覆盖）。中文关键词自动 LLM 翻译成英文检索词。检索完成自动导出 CSV/xlsx/BibTeX/GB-T 7714/RIS 五种格式。医学、财务、市场营销等任何专业可用。
---

# general-academic-search 多源学术搜索（v2.2：十级OA下载+智能引导+查询报告）

## 概述

一个技能覆盖任何专业的文献查询：自动识别领域和语言，选择最优源组合，检索完成后自动导出五种格式。

## 双模式（核心设计）

| 模式 | 触发 | 英文主力 | 中文主力 | 跳过 |
|------|------|----------|----------|------|
| **医学 pharma** | 自动（检测到医学关键词）或 `--pharma` | PubMed 循证分维度（RCT 40% / Meta·SR 30% / 指南 15% / 综合补充） | 万方数据（中华医学会系列等独家刊 + 学位论文） | 百度学术、arXiv |
| **全科 general** | 默认或 `--general` | OpenAlex（全学科覆盖最全）→ Semantic Scholar → arXiv | 百度学术 → 万方 → Crossref | — |

医学词自动检测：150+ 中文医学词典（translations.py）+ 英文医学关键词表；英文全科检索检测到医学词会自动追加 PubMed。

Crossref 两种模式都可用作 DOI 校验补充。

## 检索式生成规范（pharma 模式必读——AI 调用前必须自己生成中英双式）

run-search.py 内部翻译只做**词级**转换（词典/LLM），**不做同义词、缩写、药物名扩展**。专业检索的 OR 扩展必须由 AI（你）在调用前生成：英文式经 `--en-query`、中文式经 `--zh-query` 传入。

**英文式规则（PubMed）：**
1. 核心概念 = 通用名 + 缩写 + 同义词，短语加引号，OR 连接放同一括号
2. 药物类检索必须列全代表药物（通用名 + 研发代号），如 GLP-1RA：semaglutide / tirzepatide / liraglutide / dulaglutide / exenatide / retatrutide / orforglipron
3. **不要自己加年份和 [pt]**（脚本按循证维度自动加）；控制年限用 `--years`
4. 多概念组之间用 AND

**中文式规则（万方，PQ 语法已实测）：**
1. 同样做药物中文名/机制名/缩写 OR 扩展，如：GLP-1 OR 司美格鲁肽 OR 度拉糖肽 OR 利拉鲁肽 OR 胰高血糖素样肽-1
2. **不要自己加年份**（`--years` 自动追加 `AND PublishYear:[起 TO 止]`，实测生效）
3. 不要加字段限定（裸词 OR 组=全字段，最接近主题词检索）

**完整示例（GLP-1 临床研究、指南，近 5 年）：**
```bash
python scripts/run-search.py "GLP-1受体激动剂" --pharma --years 5 \
  --en-query '("GLP-1" OR "glucagon-like peptide-1" OR "GLP-1RA" OR semaglutide OR tirzepatide OR retatrutide OR orforglipron)' \
  --zh-query 'GLP-1 OR 司美格鲁肽 OR 度拉糖肽 OR 利拉鲁肽 OR 胰高血糖素样肽-1'
```

实测收益：PubMed GLP-1 裸词 12051 → 专业式 19275 篇（2023-2026，**召回 +59%**）；万方裸词 6684 → 中文 OR 组 11925 篇（**+78%**）。检索式会原样展示在对话摘要「检索策略」段与查询报告「检索策略与来源」章。

## 快速开始

```bash
# 自动模式（医学词自动切 pharma，其余 general）
python scripts/run-search.py "缺铁性贫血"
python scripts/run-search.py "财务报表分析"

# 强制指定
python scripts/run-search.py "iron deficiency anemia" --pharma
python scripts/run-search.py "糖尿病" --general

# 继续补充到 200+ 篇
python scripts/run-search.py "深度学习" --continue
```

## 检索链路

### 医学 pharma 模式
```
中文词 → 万方(100篇: 期刊70%+学位论文30%) → Crossref中文补充
       → LLM翻译(千帆) → PubMed分维度(RCT/Meta/指南, [pt]过滤器) → Semantic Scholar补充
```

### 全科 general 模式
```
中文词 → 百度学术(100) → 万方补充 → Crossref中文补充
       → LLM翻译/词典 → Semantic Scholar → arXiv → OpenAlex
英文词 → OpenAlex(100) → Semantic Scholar → arXiv → (医学词自动+PubMed)
```

## 搜索源配置

| 搜索源 | 语言 | API Key | 角色 |
|--------|------|---------|------|
| 万方数据 | 中文 | WANFANG_APP_KEY | **中文主力（医学模式）**。中华医学会系列期刊独家库（2008年起约320种独家刊，知网无新版全文）+学位论文 |
| PubMed | 英文 | 免费（NCBI_API_KEY 可选加速） | **医学主力**。[pt] 循证过滤器、MeSH、PMID |
| OpenAlex | 英文 | 免费（OPENALEX_EMAIL 可选） | **全科主力**。2.5亿+works 全学科覆盖 |
| 百度学术 | 中文 | BAIDU_API_KEY | 中文兜底（全科模式）；也用于 LLM 翻译 |
| Crossref | 中英文 | 免费 | DOI 校验补充 |
| Semantic Scholar | 英文 | 免费 | 引用数据补充 |
| arXiv | 英文 | 免费 | 预印本（仅全科模式，AI/方法类） |

## 万方数据开通引导（医学模式必读）

医学模式下万方是中文主力。未配置时自动跳过并降级到百度学术。引导用户：

1. 访问 [ai.wfdata.com](https://ai.wfdata.com/) 注册（个人手机号即可）
2. 点击屏幕左侧「技能·API」→ 屏幕上方「我的订阅」→ 屏幕最下方「App Key」→ 右侧「申请App Key」
3. 额度与充值见 [references/recharge-guide.md](references/recharge-guide.md)（用户说「充值/额度/配额」时按该文件呈现）
4. 写入 `.env`：`WANFANG_APP_KEY=你的key`（或运行 `python scripts/setup-wanfang.py --key <key>` 自动写入+验证）

**自动化工具**：`setup-wanfang.py --guide`（展示步骤卡+自动开浏览器）/ `--key X`（写入+验证）/ `--check`（体检）。

## API Key 配置

复制 `.env.example` 为 `.env`：

```bash
BAIDU_API_KEY=xxx      # 百度学术+LLM翻译（千帆）https://console.bce.baidu.com/ai-search/qianfan/ais/console/apiKey
WANFANG_APP_KEY=xxx    # 万方（医学模式中文主力）https://ai.wfdata.com/
NCBI_API_KEY=xxx       # 可选，PubMed 3次/秒→10次/秒 https://www.ncbi.nlm.nih.gov/account/settings/
OPENALEX_EMAIL=xxx     # 可选，OpenAlex 进入 polite pool
```

## 输出（v2.0 自动导出）

检索完成自动导出到 `search-results/exports/`：

| 格式 | 文件 | 用途 |
|------|------|------|
| CSV | `.csv`（utf-8-sig BOM） | Excel 直开无乱码 |
| Excel | `.xlsx`（需 openpyxl） | 带格式表头，直接交付 |
| BibTeX | `.bib` | Zotero/LaTeX |
| GB/T 7714 | `.gbt` | 中文期刊投稿参考文献 |
| RIS | `.ris` | NoteExpress/EndNote |

统一字段（15列）：title / title_en / authors / year / venue / **publication_type**（循证分级）/ keywords / **doi** / **pmid** / citations / is_core（核心期刊）/ is_oa / source / url / abstract

结构化摘要保留标签（BACKGROUND:/METHODS:/RESULTS:），PubMed 结果含 MeSH 主题词。

## 详细文档

- 评分系统：[references/scoring-guide.md](references/scoring-guide.md)
- 万方 API：[references/wanfang-api-catalog.md](references/wanfang-api-catalog.md)
- 故障排除：[references/troubleshooting.md](references/troubleshooting.md)

## 依赖

```bash
pip install requests openpyxl   # openpyxl 可选（xlsx 导出）
```

## 全文下载（十级 OA 决策树）

```bash
python scripts/download.py --doi "10.1038/s41591-025-03671-1"          # 单篇
python scripts/download.py --file search-results/xxx.json --limit 20   # 从检索结果批量
python scripts/download.py --pmid 40159279                             # PMID 自动解析
```

十级渠道按优先级找到即停：ArXiv直链 → Unpaywall（closed 提前终止标付费）→ CORE → OpenAlex → Semantic Scholar → Crossref → DOI.org → Europe PMC → bioRxiv/medRxiv（CDP 浏览器需服务器，跳过）。全部免费合法渠道，不消耗任何付费配额。

五态标记：`[全文:已获取 ✓]` / `[全文:在线 📖]` / `[全文:付费 💰]` / `[全文:手动 🔍]` / `[全文:未尝试 -]`，附出版商排障表与下载台账 JSON。

## 万方 APPKEY 智能引导注册

用户未配置万方 key 时，AI 按此流程引导（注册须用户在官网完成手机号验证，其余全自动）：

```bash
python scripts/setup-wanfang.py --guide        # 展示图文步骤卡 + 自动打开官网
python scripts/setup-wanfang.py --key <APPKEY> # 写入 .env（自动处理换行坑）+ 立即验证
python scripts/setup-wanfang.py --check        # 体检现有 key
```

未配置时 skill 自动降级（跳过万方源，不影响其他源）。

## 交付物（用户直接收到两个文件）

| 交付物 | 内容 |
|--------|------|
| **查询报告 .docx**（主交付） | 七章结构：检索概要 → 策略与来源 → 结果统计（年份/证据类型分布表）→ 质量闸报告 → 重点文献 TOP5（可解释评分+推荐理由）→ 全文获取指引 → 下一步操作 + 附录清单 |
| **文献清单 .csv** | 15 列全字段（utf-8-sig，Excel 直开） |
| md 版报告 / xlsx / bib / ris | 内部留档与可选增强 |

## 对话呈现规范（AI 在对话中按此模板输出，不用表情符号）

检索完成后，AI 除文件交付外，须在对话内按以下模板呈现（加粗用 markdown，排版对齐情报简报风格）：

```
**检索目标**
  「{query}」——命中 {N} 篇（中文 {n1} / 英文 {n2}），核心期刊 {n3} 篇

**检索策略**
  英文主力：{按 mode 填 pharma=PubMed 循证分维度（RCT 40%/Meta·SR 30%/指南 15%/综合补充）或 general=OpenAlex→S2→arXiv}
  中文主力：{pharma=万方（中华医学会独家刊+学位论文）或 general=百度学术→万方→Crossref}
  英文检索词：{en_query（中文词已自动翻译）}

**标志性研究**
  {证据类型}：**{文献标题}**（{期刊} {年份}，被引{n}）
  …TOP3…

**交付物**
  查询报告：{docx 路径}
  文献清单：{csv 路径}

**计费提示**
  万方 API 本次消耗 {n} 次（免费额度内零成本；充值与额度说明按 references/recharge-guide.md 呈现）

**下一步可选**
  1) 回复文献编号，查看摘要与详情
  2) 说「下载全文」——十级 OA 渠道探测免费 PDF
  3) 说「继续检索」——扩充至 200+ 篇
  4) 文献管理——.ris 导入 NoteExpress / .bib 导入 Zotero
```

规则：禁用表情符号；标志性研究的行格式为「证据类型：标题（期刊 年份，被引N）」；用户触发对应意图（如「下载全文」）后才执行后续操作，不主动代点。

## 单源脚本（可独立调用）

```bash
python scripts/search-pubmed.py --query "IDA AND (roxadustat OR FG-4592)" --article_type "Randomized Controlled Trial" --json
python scripts/search-wanfang.py --query "缺铁性贫血" --rows 50 --json
python scripts/search-openalex.py --query "digital marketing" --json
python scripts/export.py --input search-results/xxx.json   # 手动导出任意结果
python scripts/report.py --input search-results/xxx.json   # 对已有结果补生成报告
```
