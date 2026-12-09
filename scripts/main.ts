#!/usr/bin/env bun
/**
 * 主搜索入口 - TypeScript版本
 * 整合多源搜索、评分系统、导出功能
 */

import { detectLanguage } from "./detect-language";
import { searchSemanticScholar } from "./search-semantic";
import { searchArxiv } from "./search-arxiv";
import { generateQueryVariants, isMedicalKeyword } from "./query-expander";
import { scorePapers, sortByScore, Paper, ScoredPaper } from "./scoring";
import { exportToCSV, exportToBibTeX, saveResults } from "./export";
import { translateKeyword } from "./translate-keyword";

// 调用 Python 脚本搜索
async function searchWithPython(
  script: string, 
  query: string, 
  limit: number
): Promise<Paper[]> {
  const scriptPath = `${import.meta.dir}/${script}`;
  
  try {
    const proc = Bun.spawn([
      "python3", scriptPath, 
      "--query", query, 
      "--max_results", limit.toString(),
      "--json"
    ], {
      stdout: "pipe",
      stderr: "pipe",
    });
    
    const output = await new Response(proc.stdout).text();
    const exitCode = await proc.exited;
    
    if (exitCode !== 0) return [];
    
    const lines = output.trim().split('\n');
    const jsonLine = lines.find(line => line.startsWith('['));
    if (!jsonLine) return [];
    
    return JSON.parse(jsonLine);
  } catch (error) {
    return [];
  }
}

async function searchBaidu(query: string, limit: number): Promise<Paper[]> {
  const papers: Paper[] = [];
  for (let page = 0; page < 10 && papers.length < limit; page++) {
    const result = await searchWithPython('search-baidu.py', query, 10);
    papers.push(...result);
    await new Promise(r => setTimeout(r, 300));
  }
  return papers.slice(0, limit);
}

async function searchCrossref(query: string, limit: number): Promise<Paper[]> {
  return searchWithPython('search-crossref.py', query, limit);
}

async function searchOpenAlex(query: string, limit: number): Promise<Paper[]> {
  return searchWithPython('search-openalex.py', query, limit);
}

async function searchPubMed(query: string, limit: number): Promise<Paper[]> {
  return searchWithPython('search-pubmed.py', query, limit);
}

function showHelp() {
  console.log("多源学术文献搜索工具\n");
  console.log("用法：bun main.ts --query <关键词> [--limit <数量>]\n");
  console.log("示例：");
  console.log('  bun main.ts --query "深度学习"');
  console.log('  bun main.ts --query "deep learning" --limit 100');
}

async function main() {
  const args = process.argv.slice(2);
  
  if (args.includes("--help") || args.includes("-h")) {
    showHelp();
    process.exit(0);
  }
  
  const queryIndex = args.indexOf("--query");
  const query = queryIndex >= 0 ? args[queryIndex + 1] : "";
  
  if (!query) {
    console.error("❌ 请提供搜索关键词：--query '关键词'");
    process.exit(1);
  }

  const limitIndex = args.indexOf("--limit");
  const limit = limitIndex >= 0 ? parseInt(args[limitIndex + 1]) : 200;

  console.log(`🔍 搜索：${query} (目标 ${limit} 篇)\n`);
  
  // 调用 Python 版本
  console.log("🔄 使用优化版搜索脚本...\n");
  const skillDir = import.meta.dir + "/..";
  
  const proc = Bun.spawn([
    "python3", `${skillDir}/scripts/run-search.py`, query
  ], {
    stdout: "inherit",
    stderr: "inherit",
    cwd: skillDir
  });
  
  const exitCode = await proc.exited;
  process.exit(exitCode);
}

main();
