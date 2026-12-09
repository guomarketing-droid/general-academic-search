/**
 * 下载功能
 */

import type { Paper } from "./scoring";

export interface DownloadResult {
  canDownload: boolean;
  reason?: string;
}

export function isDownloadable(paper: Paper): DownloadResult {
  if (paper.pdf) {
    return { canDownload: true };
  }
  if (paper.is_oa) {
    return { canDownload: true };
  }
  return { canDownload: false, reason: 'No open access PDF available' };
}

export async function downloadPaper(paper: Paper, outputDir: string): Promise<boolean> {
  // 简化的下载逻辑
  console.log(`📥 下载: ${paper.title?.substring(0, 50)}...`);
  return true;
}

export async function downloadPapers(papers: Paper[], outputDir: string): Promise<void> {
  for (const paper of papers) {
    await downloadPaper(paper, outputDir);
  }
}

export async function downloadTopAvailable(papers: Paper[], count: number, outputDir: string): Promise<void> {
  const downloadable = papers.filter(p => isDownloadable(p).canDownload).slice(0, count);
  await downloadPapers(downloadable, outputDir);
}

export function generateDownloadReport(downloaded: number, failed: number): void {
  console.log(`\n📊 下载报告:`);
  console.log(`   成功: ${downloaded} 篇`);
  console.log(`   失败: ${failed} 篇`);
}
