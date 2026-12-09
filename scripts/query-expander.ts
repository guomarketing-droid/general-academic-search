/**
 * 查询扩展
 */

import { translateKeyword } from "./translate-keyword";

export function generateQueryVariants(query: string, lang: string) {
  const variants = [query];
  
  if (lang === 'zh') {
    const translated = translateKeyword(query);
    if (translated !== query) {
      variants.push(translated);
    }
  }
  
  return { variants };
}

export function isMedicalKeyword(query: string): boolean {
  const medicalTerms = [
    '医学', '疾病', '药物', 'protein', 'gene', 'cancer', 'tumor',
    'virus', 'bacteria', 'treatment', 'therapy'
  ];
  
  const lowerQuery = query.toLowerCase();
  return medicalTerms.some(term => lowerQuery.includes(term.toLowerCase()));
}
