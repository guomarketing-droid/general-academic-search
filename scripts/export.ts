/**
 * 导出功能
 */

import type { Paper } from "./scoring";

export function exportToCSV(papers: Paper[], filename: string): void {
  const fs = require('fs');
  
  const headers = ['Title', 'Authors', 'Year', 'Citations', 'Venue', 'Source', 'URL'];
  const rows = papers.map(p => [
    `"${p.title?.replace(/"/g, '""')}"`,
    `"${p.authors?.join('; ')?.replace(/"/g, '""')}"`,
    p.year || '',
    p.citations || 0,
    `"${p.venue || ''}"`,
    p.source || '',
    p.url || p.pdf || ''
  ]);
  
  const csv = [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
  fs.writeFileSync(filename, csv, 'utf-8');
  console.log(`✅ CSV导出完成: ${filename}`);
}

export function exportToBibTeX(papers: Paper[], filename: string): void {
  const fs = require('fs');
  
  const entries = papers.map((p, i) => {
    const key = `paper${i + 1}`;
    const authors = p.authors?.join(' and ') || 'Unknown';
    return `@article{${key},
  title = {${p.title}},
  author = {${authors}},
  year = {${p.year || 'n.d.'}},
  journal = {${p.venue || 'Unknown'}},
  url = {${p.url || p.pdf || ''}}
}`;
  });
  
  fs.writeFileSync(filename, entries.join('\n\n'), 'utf-8');
  console.log(`✅ BibTeX导出完成: ${filename}`);
}

export function saveResults(data: any, filename: string): void {
  const fs = require('fs');
  fs.writeFileSync(filename, JSON.stringify(data, null, 2), 'utf-8');
}
