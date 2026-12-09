/**
 * Semantic Scholar 搜索
 */

export async function searchSemanticScholar(query: string, limit: number = 100): Promise<any[]> {
  const url = `https://api.semanticscholar.org/graph/v1/paper/search?query=${encodeURIComponent(query)}&limit=${limit}&fields=title,authors,year,citationCount,venue,abstract,openAccessPdf`;
  
  try {
    const response = await fetch(url);
    const data = await response.json();
    
    return data.data?.map((item: any) => ({
      title: item.title,
      authors: item.authors?.map((a: any) => a.name) || [],
      year: item.year,
      citations: item.citationCount || 0,
      venue: item.venue || 'Unknown',
      abstract: item.abstract || '',
      pdf: item.openAccessPdf?.url
    })) || [];
  } catch (error) {
    console.error("Semantic Scholar 搜索失败:", error);
    return [];
  }
}

// CLI 入口
if (import.meta.main) {
  const args = process.argv.slice(2);
  const queryIndex = args.indexOf("--query");
  const query = queryIndex >= 0 ? args[queryIndex + 1] : "";
  
  if (!query) {
    console.error("Usage: bun search-semantic.ts --query 'your query' --limit 100");
    process.exit(1);
  }

  const limitIndex = args.indexOf("--limit");
  const limit = limitIndex >= 0 ? parseInt(args[limitIndex + 1]) : 100;

  console.log(`🔍 Searching Semantic Scholar for: ${query}`);
  const papers = await searchSemanticScholar(query, limit);
  console.log(`✅ Found ${papers.length} papers`);
  
  papers.slice(0, 10).forEach((paper, i) => {
    console.log(`\n[${i + 1}] ${paper.title}`);
    console.log(`    Authors: ${paper.authors.slice(0, 3).join(", ")}...`);
    console.log(`    Year: ${paper.year} | Citations: ${paper.citations}`);
  });
}
