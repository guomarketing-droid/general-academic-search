/**
 * 语言检测
 */

export function detectLanguage(text: string): 'zh' | 'en' {
  // 检测中文字符
  const chineseChars = text.match(/[\u4e00-\u9fa5]/g);
  if (chineseChars && chineseChars.length > text.length * 0.3) {
    return 'zh';
  }
  return 'en';
}
