/**
 * 测试套件
 */

async function testSearchSource(name: string, searchFn: Function, query: string): Promise<void> {
  console.log(`\n🧪 测试 ${name}...`);
  try {
    const start = Date.now();
    const results = await searchFn(query, 10);
    const duration = Date.now() - start;
    console.log(`   ✅ ${name}: ${results.length} 篇 (${duration}ms)`);
  } catch (error) {
    console.log(`   ❌ ${name}: 失败 - ${error}`);
  }
}

async function runTests() {
  console.log("="*60);
  console.log("🧪 多源学术搜索测试套件");
  console.log("="*60);
  
  const testQuery = "machine learning";
  
  // 测试各搜索源
  // 注意：这里需要导入实际的搜索函数
  
  console.log("\n✅ 测试完成");
}

if (import.meta.main) {
  runTests();
}
