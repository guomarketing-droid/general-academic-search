/**
 * 继续搜索功能
 */

import * as fs from 'fs';
import * as path from 'path';

export interface SearchProgress {
  query: string;
  lang: string;
  totalPapers: number;
  searchedSources: string[];
  lastSearchTime: string;
  paperKeys: string[];
}

export function loadSearchProgress(query: string): SearchProgress | null {
  const progressFile = `search-progress-${query.replace(/\s+/g, '_')}.json`;
  if (fs.existsSync(progressFile)) {
    return JSON.parse(fs.readFileSync(progressFile, 'utf-8'));
  }
  return null;
}

export function saveSearchProgress(progress: SearchProgress): void {
  const progressFile = `search-progress-${progress.query.replace(/\s+/g, '_')}.json`;
  fs.writeFileSync(progressFile, JSON.stringify(progress, null, 2), 'utf-8');
}

export function getRemainingSources(searchedSources: string[], isMedical: boolean): string[] {
  const allSources = isMedical 
    ? ['pubmed', 'arxiv', 'semantic', 'openalex']
    : ['baidu', 'crossref', 'arxiv', 'semantic', 'openalex'];
  
  return allSources.filter(s => !searchedSources.includes(s));
}

export function getPaperKey(paper: any): string {
  return `${paper.title?.toLowerCase().trim()}_${paper.year}`;
}

export function filterNewPapers(papers: any[], existingKeys: Set<string>): any[] {
  return papers.filter(p => !existingKeys.has(getPaperKey(p)));
}

export function generateContinueReport(newPapers: number, totalPapers: number): void {
  console.log(`\n📊 继续搜索报告:`);
  console.log(`   新增: ${newPapers} 篇`);
  console.log(`   总计: ${totalPapers} 篇`);
}
