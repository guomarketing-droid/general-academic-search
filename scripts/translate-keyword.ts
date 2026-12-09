/**
 * 关键词翻译
 */

const translations: Record<string, string> = {
  '强化学习': 'reinforcement learning',
  '深度学习': 'deep learning',
  '神经网络': 'neural network',
  '数字孪生': 'digital twin',
  '无人机': 'UAV drone',
  '人工智能': 'artificial intelligence',
  '机器学习': 'machine learning',
  '自然语言处理': 'natural language processing',
  '计算机视觉': 'computer vision',
};

export function translateKeyword(query: string): string {
  return translations[query] || query;
}

// CLI 入口
if (import.meta.main) {
  const args = process.argv.slice(2);
  const queryIndex = args.indexOf("--query");
  const query = queryIndex >= 0 ? args[queryIndex + 1] : "";
  
  if (!query) {
    console.error("Usage: bun translate-keyword.ts --query '关键词'");
    process.exit(1);
  }

  const translated = translateKeyword(query);
  console.log(`${query} → ${translated}`);
}
