---

name: "general-academic-search"
version: "2.9.1"
display_name: "全学科学术文献多源检索"
display_name_en: "Multi-source Academic Literature Search"
description: "多源学术文献检索与全文获取技能（万方/PubMed/OpenAlex 等 7 源，医学循证 + 全科双模式）。当用户说「查文献」「找论文」「文献综述」「查指南」「检索学术」「下论文」「找参考文献」「查 SCI/核心期刊」或 find papers / literature review / search literature，需要批量文献清单导出（CSV/RIS/BibTeX/GB-T 7714）、生成文献检索报告（docx）、或免费下载论文全文 PDF 时，使用本技能——即使用户没有明说检索二字，凡涉及收集/整理/下载学术文献的任务都应触发。医学检索自动循证分维度（RCT/Meta/指南）+ 万方中文正典（中华医学会独家刊）；非医学全学科覆盖（财务/市场营销/AI/工程等）。检索前生成专业检索式（药物名/同义词 OR 扩展），检索后交付查询报告 docx + 文献清单 csv 两个文件。"
description_zh: "多源学术文献检索：万方中文正典（中华医学会独家刊）+ PubMed 循证分维度 + OpenAlex 全科覆盖，七源双模式自动切换；检索式专业扩展，十级 OA 渠道免费下载全文 PDF；交付 Word 查询报告 + 文献清单 CSV（另附 RIS/BibTeX/GB-T 格式）。医学、财务、市场营销等任何专业可用。"
description_en: "Multi-source academic literature search - Wanfang Chinese canonical journals (CMA exclusive) plus PubMed evidence-based dimensions and OpenAlex all-discipline coverage, 7 sources with dual-mode auto-switching; professional query expansion; 10-channel free OA full-text download; delivers Word search report plus literature CSV (with RIS/BibTeX/GB-T). Works for medicine, finance, marketing and any discipline."
---

# general-academic-search 多源学术搜索（v2.7）

一个技能覆盖任何专业的文献查询与全文获取：自动识别领域和语言选最优源组合，检索式专业扩展，完成后交付「查询报告 docx + 文献清单 csv」双文件，并可十级 OA 渠道免费下载全文。

## 双模式（核心设计）

| 模式 | 触发 | 英文主力 | 中文主力 | 跳过 |
|