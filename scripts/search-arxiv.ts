/**
 * arXiv 搜索
 */

export async function searchArxiv(query: string, limit: number = 100): Promise<any[]> {
  const url = `http://export.arxiv.org/api/query?search_query=all:${encodeURIComponent(query)}&start=0&max_results=${limit}`;
  
  try {
    const response = await fetch(url);
    const text = await response.text();
    
    // 解析 XML
    const entries = text.split('<entry>');
    const papers = [];
    
    for (let i = 1; i < Math.min(entries.length, limit + 1); i++) {
      const entry = entries[i];
      const titleMatch = entry.match(/<title>([^<]+)<\/title>/);
      const authorMatch = entry.match(/<name>([^<]+)<\/name>/g);
      const yearMatch = entry.match(/<published>(\d{4})/);
      const summaryMatch = entry.match(/<summary>([^<]+)<\/summary>/);
      const pdfMatch = entry.match(/<link[^>]+href="([^"]+\.pdf)"/);
      
      if (titleMatch) {
        papers.push({
          title: titleMatch[1].replace(/\n/g, ' ').trim(),
          authors: authorMatch ? authorMatch.map(a => a.replace(/<\/?name>/g, '')) : [],
          year: yearMatch ? parseInt(yearMatch[1]) : new Date().getFullYear(),
          citations: 0,
          venue: 'arXiv',
          abstract: summaryMatch ? summaryMatch[1].trim() : '',
          pdf: pdfMatch ? pdfMatch[1] : undefined
        });
      }
    }
    
    return papers;
  } catch (error) {
    console.error("arXiv 搜索失败:", error);
    return [];
  }
}

// CLI 入口
if (import.meta.main) {
  const args = process.argv.slice(2);
  const queryIndex = args.indexOf("--query");
  const query = queryIndex >= 0 ? args[queryIndex + 1] : "";
  
  if (!query) {
    console.error("Usage: bun search-arxiv.ts --query 'your query' --limit 100");
    process.exit(1);
  }

  const limitIndex = args.indexOf("--limit");
  const limit = limitIndex >= 0 ? parseInt(args[limitIndex + 1]) : 100;

  console.log(`🔍 Searching arXiv for: ${query}`);
  const papers = await searchArxiv(query, limit);
  console.log(`✅ Found ${papers.length} papers`);
  
  papers.slice(0, 10).forEach((paper, i) => {
    console.log(`\n[${i + 1}] ${paper.title}`);
    console.log(`    Authors: ${paper.authors.join(", ")}`);
    console.log(`    Year: ${paper.year}`);
  });
}
