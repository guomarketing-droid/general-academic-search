# 故障排除指南

## 常见问题

### 1. 429 速率限制

**症状**：arXiv 或 Semantic Scholar 返回 429 错误

**原因**：
- 请求频率过高
- 网络环境限制

**解决**：
- 已内置重试机制（3次 + 指数退避）
- 自动 fallback 到 OpenAlex

### 2. 百度学术 API Key 错误

**症状**：百度学术搜索失败

**解决**：
```bash
# 创建 .env 文件
echo "BAIDU_API_KEY=your_key_here" > .env
```

### 3. bun 执行无输出

**症状**：`bun scripts/main.ts` 无输出

**解决**：
使用 Python 版本：
```bash
python3 run-search.py "关键词"
```

## 网络问题

如果 arXiv 和 Semantic Scholar 都不可用：
- 依赖 OpenAlex 保底（100篇英文）
- 中文部分不受影响（百度学术）
