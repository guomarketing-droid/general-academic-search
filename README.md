# multi-academic-search

多源学术文献搜索 Claude Code Skill：一个关键词并行检索七大文献数据库，智能评分、去重、期刊等级标记，导出 CSV/BibTeX。

## 搜索源

| 搜索源 | 语言 | API Key | 特点 |
|--------|------|---------|------|
| 百度学术 | 中文 | BAIDU_API_KEY（千帆平台） | 中文学术资源 |
| 万方数据 | 中文 | WANFANG_APP_KEY（可选） | 中文期刊 + 学位论文，未配置自动跳过 |
| Crossref | 中英文 | 免费 | DOI 数据库 |
| Semantic Scholar | 英文 | 免费 | 引用数据全 |
| arXiv | 英文 | 免费 | 顶会预印本 |
| OpenAlex | 英文 | 免费 | 开放学术图谱 |
| PubMed | 英文 | 免费 | 医学文献 |

- 中文关键词 → 百度学术 + 万方 + Crossref
- 英文关键词 → arXiv + Semantic Scholar + OpenAlex
- 医学关键词 → 自动追加 PubMed

## 使用

```bash
# 首次搜索（100篇中文 + 100篇英文）
python scripts/run-search.py "深度学习"

# 继续补充到 200+ 篇
python scripts/run-search.py "深度学习" --continue
```

依赖：`pip install requests`

配置：复制 `.env.example` 为 `.env`：
- `BAIDU_API_KEY`：[百度智能云千帆平台](https://console.bce.baidu.com/ai-search/qianfan/ais/console/apiKey) 申请（百度学术源需要）
- `WANFANG_APP_KEY`（可选）：[万方开放平台](https://ai.wfdata.com/) 登录后自助创建（万方源需要，个人可申请；接口文档见 [wanfangdata/wfdata-open-skills](https://github.com/wanfangdata/wfdata-open-skills)）；未配置时自动跳过万方源，不影响其他源

详细文档见 [SKILL.md](SKILL.md) 与 [references/](references/)。

## 出处

原作者：大飞（微信公众号），原文介绍：[太强了！一个Skills同时检索六大文献数据库](https://mp.weixin.qq.com/s/mAWsjUhIs4QccZ-G9RjhkA)

技能包通过公众号后台回复 `multi-academic-search` 获取，本仓库为个人留存 fork（含后续个人改造）。上游非 GitHub 仓库，如原作者开通官方 repo 请以官方为准。

## 中文源现状备注（2026-12）

- **万方已接入**（v1.1）：官方开放 API，个人在 [ai.wfdata.com](https://ai.wfdata.com/) 自助创建 APPKEY 即可使用，覆盖中文期刊 + 学位论文（学位论文库是相对百度学术的主要增量价值）。
- 知网（CNKI）官方仍无个人自助 API；其 [CNKI AI Link MCP](https://library.zuel.edu.cn/2026/1105/c5998a444423/page.htm)（`mcp.cnki.net`）为机构订阅制试用通道，需机构开通。
