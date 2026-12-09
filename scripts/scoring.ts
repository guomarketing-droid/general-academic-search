/**
 * 评分系统
 */

export interface Paper {
  title: string;
  authors: string[];
  year?: number;
  citations?: number;
  venue?: string;
  abstract?: string;
  pdf?: string;
  url?: string;
  source?: string;
  is_oa?: boolean;
}

export interface ScoredPaper extends Paper {
  score: number;
  maxScore: number;
  isSCI?: boolean;
  isEI?: boolean;
  isCore?: boolean;
}

// 来源权重
const sourceWeights: Record<string, number> = {
  'arXiv': 3.0,
  'PubMed': 2.8,
  'Semantic Scholar': 2.5,
  '百度学术': 2.0,
  'Crossref': 1.8,
  'OpenAlex': 1.5
};

// SCI期刊列表
const sciJournals = ['Nature', 'Science', 'IEEE', 'ACM', 'Cell', 'NeurIPS', 'ICML'];

export function detectJournalLevel(venue: string): { isSCI: boolean; isEI: boolean; isCore: boolean } {
  const upperVenue = venue?.toUpperCase() || '';
  const isSCI = sciJournals.some(j => upperVenue.includes(j.toUpperCase()));
  const isEI = upperVenue.includes('CONFERENCE') || upperVenue.includes('PROC');
  const isCore = isSCI || isEI;
  
  return { isSCI, isEI, isCore };
}

export function scorePapers(papers: Paper[], query: string, isChinese: boolean): ScoredPaper[] {
  const maxScore = isChinese ? 7 : 8;
  const currentYear = new Date().getFullYear();
  
  return papers.map(paper => {
    let score = 0;
    
    // 标题匹配 (3分)
    const titleLower = paper.title?.toLowerCase() || '';
    const queryLower = query.toLowerCase();
    if (titleLower.includes(queryLower)) {
      score += 3;
    } else if (titleLower.includes(queryLower.split(' ')[0])) {
      score += 1;
    }
    
    // 来源权重 (2-3分)
    const sourceWeight = sourceWeights[paper.source || ''] || 1.5;
    score += Math.min(sourceWeight, isChinese ? 2 : 3);
    
    // 时间新鲜度 (1分)
    if (paper.year && currentYear - paper.year <= 3) {
      score += 1;
    } else if (paper.year && currentYear - paper.year <= 10) {
      score += 0.5;
    }
    
    // 引用/质量 (1分)
    if ((paper.citations || 0) > 10) {
      score += 1;
    }
    
    const { isSCI, isEI, isCore } = detectJournalLevel(paper.venue || '');
    
    return {
      ...paper,
      score: Math.min(score, maxScore),
      maxScore,
      isSCI,
      isEI,
      isCore
    };
  });
}

export function sortByScore(papers: ScoredPaper[]): ScoredPaper[] {
  return papers.sort((a, b) => b.score - a.score);
}
