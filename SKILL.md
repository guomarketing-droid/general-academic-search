---

name: "general-academic-search"
author: "Medinsight"
version: "2.9.1"
display_name: "全学科学术文献多源检索"
display_name_en: "Multi-source Academic Literature Search"
description: "多源学术文献检索与全文获取技能（万方/PubMed/OpenAlex 等 7 源，医学循证 + 全科双模式）。当用户说「查文献」「找论文」「文献综述」「查指南」「检索学术」「下论文」「找参考文献」「查 SCI/核心期刊」或 find papers / literature review / search literature，需要批量文献清单导出（CSV/RIS/BibTeX/GB-T 7714）、生成文献检索报告（docx）、或免费下载论文全文 PDF 时，使用本技能——即使用户没有明说检索二字，凡涉及收集/整理/下载学术文献的任务都应触发。医学检索自动循证分维度（RCT/Meta/指南）+ 万方中文正典（中华医学会独家刊）；非医学全学科覆盖（财务/市场营销/AI/工程等）。检索前生成专业检索式（药物名/同义词 OR 扩展），检索后交付查询报告 docx + 文献清单 csv 两个文件。"
description_zh: "说一句话，AI 跨七个数据库帮你找文献：中文有万方正典，英文有 PubMed 循证证据，其他学科全学段覆盖。TOP5 重点文献标好影响因子并编译成中文，全文走十个免费渠道自动下载。检索完交付 Word 报告和文献清单，医学、财务、营销任何专业都能用。"
description_en: "One sentence and the AI searches seven databases for you - Wanfang for Chinese canonical journals, PubMed for evidence-based medicine, full coverage for every other discipline. TOP5 papers ranked with impact factors and translated into Chinese; full texts fetched through ten free channels. Delivers a Word report and literature lists. Works for medicine, finance and marketing alike."
---

# general-academic-search 多源学术搜索（v2.7）

一个技能覆盖任何专业的文献查询与全文获取：自动识别领域和语言选最优源组合，检索式专业扩展，完成后交付「查询报告 docx + 文献清单 csv」双文件，并可十级 OA 渠道免费下载全文。

## 双模式（核心设计）

| 模式 | 触发 | 英文主力 | 中文主力 | 跳过 |
|