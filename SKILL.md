---
name: "general-academic-search"
version: "2.9.1"
display_name: "全学科学术文献多源检索"
display_name_en: "Multi-source Academic Literature Search"
description: "多源学术文献检索与全文获取技能（万方/PubMed/OpenAlex 等 7 源，医学循证 + 全科双模式）。当用户说「查文献」「找论文」「文献综述」「查指南」「检索学术」「下论文」「找参考文献」「查 SCI/核心期刊」或 「find papers「 「literature review「 「search literature「，需要批量文献清单导出（CSV/RIS/BibTeX/GB-T 7714）、生成文献检索报告（docx）、或免费下载论文全文 PDF 时，使用本技能——即使用户没有明说「检索「二字，凡涉及收集/整理/下载学术文献的任务都应触发。医学检索自动循证分维度（RCT/Meta/指南）+ 万方中文正典（中华医学会独家刊）；非医学全学科覆盖（财务/市场营销/AI/工程等）。检索前生成专业检索式（药物名/同义词 OR 扩展），检索后交付查询报告 docx + 文献清单 csv 两个文件。"
description_zh: "多源学术文献检索：万方中文正典（中华医学会独家刊）+ PubMed 循证分维度 + OpenAlex 全科覆盖，七源双模式自动切换；检索式专业扩展，十级 OA 渠道免费下载全文 PDF；交付 Word 查询报告 + 文献清单 CSV（另附 RIS/BibTeX/GB-T 格式）。医学、财务、市场营销等任何专业可用。"
description_en: "Multi-source academic literature search: Wanfang Chinese canonical journals (CMA exclusive) + PubMed evidence-based dimensions + OpenAlex all-discipline coverage, 7 sources with dual-mode auto-switching; professional query expansion; 10-channel free OA full-text download; delivers Word search report + literature CSV (plus RIS/BibTeX/GB-T). Works for medicine, finance, marketing and any discipline."
---

# general-academic-search 多源学术搜索（v2.7）

一个技能覆盖任何专业的文献查询与全文获取：自动识别领域和语言选最优源组合，检索式专业扩展，完成后交付「查询报告 docx + 文献清单 csv」双文件，并可十级 OA 渠道免费下载全文。

## 双模式（核心设计）

| 模式 | 触发 | 英文主力 | 中文主力 | 跳过 |
|------|------|----------|----------|------|
| **医学 pharma** | 自动（医学词检测）或 `--pharma` | PubMed 循证分维度（RCT 40% / Meta·SR 30% / 指南 15% / 综合补充） | 万方数据（中华医学会独家刊 + 学位论文） | 百度学术、arXiv |
| **全科 general** | 默认或 `--general` | OpenAlex（全学科覆盖最全）→ Semantic Scholar → arXiv | 百度学术 → 万方 → Crossref | — |

医学词自动检测：150+ 中文医学词典（translations.py）+ 英文医学词表；英文全科检索检测到医学词自动追加 PubMed。Crossref 两模式均可作 DOI 校验。

## 检索式生成规范（pharma 必读——AI 调用前必须自己生成中英双式）

run-search.py 内部翻译只做**词级**转换（词典/LLM），**不做同义词、缩写、药物名扩展**。专业检索的 OR 扩展必须由 AI（你）在调用前生成：英文式经 `--en-query`、中文式经 `--zh-query` 传入。

**英文式规则（PubMed）：**
1. 核心概念 = 通用名 + 缩写 + 同义词，短语加引号，OR 连接放同一括号
2. 药物类检索必须列全代表药物（通用名 + 研发代号），如 GLP-1RA：semaglutide / tirzepatide / liraglutide / dulaglutide / exenatide / retatrutide / orforglipron
3. **不要自己加年份和 [pt]**（脚本按循证维度自动加）；控制年限用 `--years`
4. 多概念组之间用 AND

**中文式规则（万方，PQ 语法已实测）：**
1. 同样做药物中文名/机制名/缩写 OR 扩展，如：GLP-1 OR 司美格鲁肽 OR 度拉糖肽 OR 利拉鲁肽 OR 胰高血糖素样肽-1
2. **不要自己加年份**（`--years` 自动追加 `AND PublishYear:[起 TO 止]`）
3. 不要加字段限定（裸词 OR 组=全字段，最接近主题词检索）

**完整示例（GLP-1 临床研究、指南，近 5 年）：**
```bash
python scripts/run-search.py "GLP-1受体激动剂" --pharma --years 5 \
  --en-query '("GLP-1" OR "glucagon-like peptide-1" OR "GLP-1RA" OR semaglutide OR tirzepatide OR retatrutide OR orforglipron)' \
  --zh-query 'GLP-1 OR 司美格鲁肽 OR 度拉糖肽 OR 利拉鲁肽 OR 胰高血糖素样肽-1'
```

实测收益：PubMed GLP-1 裸词 12051 → 专业式 19275 篇（**召回 +59%**）；万方裸词 6684 → 中文 OR 组 11925 篇（**+78%**）。检索式会原样展示在对话摘要与查询报告中。

## 快速开始

```bash
# 自动模式（医学词自动切 pharma，其余 general）
python scripts/run-search.py "缺铁性贫血"
python scripts/run-search.py "财务报表分析"

# 强制指定 + 年限 + 专业检索式
python scripts/run-search.py "GLP-1受体激动剂" --pharma --years 3 --en-query '...' --zh-query '...'

# 继续补充到 200+ 篇
python scripts/run-search.py "深度学习" --continue
```

## 检索链路

```
pharma: 中文词→万方(100:期刊70%+学位论文30%)→Crossref中文补充
        →AI翻译/检索式→PubMed分维度(RCT/Meta/指南,[pt])→S2补充
general: 中文词→百度学术(100)→万方→Crossref
        →AI翻译/检索式→S2→arXiv→OpenAlex
英文词: OpenAlex(100)→S2→arXiv→(医学词自动+PubMed)
```

## 搜索源配置

| 搜索源 | 语言 | API Key | 角色 |
|--------|------|---------|------|
| 万方数据 | 中文 | WANFANG_APP_KEY | **中文主力（医学模式）**。中华医学会系列独家库（约320种独家刊，知网无新版全文）+学位论文 |
| PubMed | 英文 | 免费（NCBI_API_KEY 可选加速） | **医学主力**。[pt] 循证过滤器、MeSH、PMID |
| OpenAlex | 英文 | 免费（OPENALEX_EMAIL 可选） | **全科主力**。2.5亿+works 全学科覆盖 |
| 百度学术 | 中文 | BAIDU_API_KEY | 中文兜底（全科模式）；也用于 LLM 翻译 |
| Crossref | 中英文 | 免费 | DOI 校验补充 |
| Semantic Scholar | 英文 | 免费 | 引用数据补充 |
| arXiv | 英文 | 免费 | 预印本（仅全科模式） |

## API Key 配置

复制 `.env.example` 为 `.env`：

```bash
BAIDU_API_KEY=xxx      # 百度学术+LLM翻译（千帆）https://console.bce.baidu.com/ai-search/qianfan/ais/console/apiKey
WANFANG_APP_KEY=xxx    # 万方（医学模式中文主力）https://ai.wfdata.com/
NCBI_API_KEY=xxx       # 可选，PubMed 3次/秒→10次/秒 https://www.ncbi.nlm.nih.gov/account/settings/
OPENALEX_EMAIL=xxx     # 可选，OpenAlex 进入 polite pool
```

## 万方开通引导（未配置时自动降级，不影响其他源）

**自动化工具**：`python scripts/setup-wanfang.py --guide`（步骤卡+自动开浏览器）/ `--key X`（写入+验证）/ `--check`（体检）

人工路径：访问 [ai.wfdata.com](https://ai.wfdata.com/) 注册（个人手机号即可）→ 点击屏幕左侧「技能·API」→ 屏幕上方「我的订阅」→ 屏幕最下方「App Key」→ 右侧「申请App Key」→ 把 APPKEY 发给 AI 自动写入验证。

用户问充值/额度/配额时，按 [references/recharge-guide.md](references/recharge-guide.md) 呈现。

## 交付物（用户直接收到两个文件）

| 交付物 | 内容 |
|--------|------|
| **查询报告 .docx**（主交付） | 七章结构：检索概要 → 策略与来源（含实际检索式）→ 结果统计（年份/证据类型分布表）→ 质量闸报告 → 重点文献 TOP5（可解释评分+推荐理由）→ 全文获取指引 → 下一步操作 + 附录清单 |
| **文献清单 .csv** | 15 列全字段（utf-8-sig，Excel 直开） |
| md 版报告 / xlsx / bib / ris | 内部留档与可选增强（Zotero 用 .bib / NoteExpress 用 .ris / GB-T 7714 中文投稿） |

## 对话呈现规范（AI 在对话中按此模板输出，不用表情符号）

检索完成后，AI 除文件交付外，须在对话内按以下模板呈现（加粗用 markdown，排版对齐情报简报风格）：

```
**检索目标**
  「{query}」——命中 {N} 篇（中文 {n1} / 英文 {n2}），核心期刊 {n3} 篇

**检索策略**
  英文主力：{按 mode 填 pharma=PubMed 循证分维度（RCT 40%/Meta·SR 30%/指南 15%/综合补充）或 general=OpenAlex→S2→arXiv}
  中文主力：{pharma=万方（中华医学会独家刊+学位论文）或 general=百度学术→万方→Crossref}
  英文检索式：{en_query}
  中文检索式：{zh_query}
  年份限定：{起}-{止}（近 {n} 年）

**标志性研究**
  {证据类型}：**{文献标题}**（{期刊} {年份}，被引{n}）
  …TOP3…

**交付物**
  查询报告：{docx 路径}
  文献清单：{csv 路径}

**计费提示**
  万方 API 本次消耗 {n} 次（免费额度内零成本）

**下一步可选**
  1) 回复文献编号，查看摘要与详情
  2) 说「下载全文」——十级 OA 渠道探测免费 PDF
  3) 说「继续检索」——扩充至 200+ 篇
  4) 文献管理——.ris 导入 NoteExpress / .bib 导入 Zotero
```

规则：禁用表情符号；标志性研究行格式为「证据类型：标题（期刊 年份，被引N）」；用户触发对应意图后才执行后续操作，不主动代做。

## 全文下载（十级 OA 决策树）

```bash
python scripts/download.py --doi "10.1038/s41591-025-03671-1"          # 单篇
python scripts/download.py --file search-results/xxx.json --limit 20   # 从检索结果批量
python scripts/download.py --pmid 40159279                             # PMID 自动解析
```

十级渠道按优先级找到即停：ArXiv直链 → Unpaywall（closed 提前终止标付费）→ CORE → OpenAlex → Semantic Scholar → Crossref → DOI.org → Europe PMC → bioRxiv/medRxiv（CDP 浏览器需服务器，跳过）。全部免费合法渠道，不消耗任何付费配额。实测 2/3 命中（Nature Medicine 全文经 OpenAlex 渠道真拿到）。

五态标记：`[全文:已获取 ✓]` / `[全文:在线 📖]` / `[全文:付费 💰]` / `[全文:手动 🔍]` / `[全文:未尝试 -]`，附出版商排障表与下载台账 JSON。

## 质量闸（保存/导出前自动过滤）

三道规则防垃圾文献：A 语言一致性（英文池只留英文标题，跨语言错配=检索无效证据）；B 元数据完整性（标题必有 + year/venue/摘要/关键词/DOI 至少 2 项）；C 书评噪声排除（"评《""书评"模式）。实测：错配批次 200→101 条（99 条垃圾被清），高质量批次 100% 保留不误伤。翻译失败时自动警告。

## 综述执笔规范（AI 必读——检索完成后必须撰写综述稿）

检索完成后，AI 必须基于真实数据撰写「文献内容综述」（禁止罗列式），存为文本文件并重新生成报告：

```bash
# 1. AI 先跑检索 → 2. 通读 search-results JSON 的主题分布与高分文献摘要 → 3. 撰写综述稿（约500字）→
python scripts/report.py --input search-results/<本次>.json --summary-file <综述稿.md>
```

**执笔标准（对标期刊综述的讨论段）：**
1. **总起一句定调**：这批文献的整体图景/断层线（不是"共N篇"的数字复述）
2. **2-3 条主线**，每条=论断+文献支撑（期刊+年份）+观点间关系（一致/对立/演进）
3. **中外证据分层**：国际与中文研究各自的焦点与差距（中国场景必须写，检索人多为国内用户）
4. **收尾给启示**：2-3 条对检索人 actionable 的判断（证据缺口/趋势/卡位机会）——这是综述的价值所在
5. 禁止：条目罗列、每篇一句话的流水账、无观点的中性描述
6. 每个论断必须能回溯到具体文献（期刊+年份），不确定的不写

**范文**：search-results/司美格鲁肽_综述执笔稿.md（254 篇 GLP-1 检索的执笔示例，三段式+断层线总起+三点启示）

未传 --summary-file 时报告回退到规则聚类综述（保底可用，质量次于执笔版）。

## 单源脚本（可独立调用）

```bash
python scripts/search-pubmed.py --query "IDA AND roxadustat" --article_type "Randomized Controlled Trial" --json
python scripts/search-wanfang.py --query "缺铁性贫血" --rows 50 --years 5 --json
python scripts/search-openalex.py --query "digital marketing" --json
python scripts/download.py --pmid 40159279
python scripts/export.py --input search-results/xxx.json   # 手动导出任意结果
python scripts/report.py --input search-results/xxx.json   # 对已有结果补生成报告
python scripts/setup-wanfang.py --guide                    # 万方智能引导
```

## 详细文档（按需读取）

| 文档 | 内容 | 何时读 |
|------|------|--------|
| [references/wanfang-api-catalog.md](references/wanfang-api-catalog.md) | 万方官方 API 完整目录（122KB，检索/向量/详情接口、字段说明） | 调万方新接口或字段解析出错时 |
| [references/recharge-guide.md](references/recharge-guide.md) | 充值/额度话术模板 | 用户问充值、额度、配额、花钱时 |
| [references/scoring-guide.md](references/scoring-guide.md) | 评分系统（7/8 分制、来源权重） | 调整 TOP5 推荐评分时 |
| [references/api-docs.md](references/api-docs.md) | 各源 API 速查 | 单源脚本参数问题 |
| [references/troubleshooting.md](references/troubleshooting.md) | 故障排除 | 检索失败/乱码/限流时 |

## 依赖

```bash
pip install requests openpyxl python-docx   # openpyxl(xlsx) 与 python-docx(报告) 可选但推荐
```
