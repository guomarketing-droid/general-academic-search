#!/usr/bin/env python3
"""
摘要 LLM 编译式中译（智谱 glm-5.1 coding 端点；MyMemory 免费通道已被 B 实测证伪，禁用）
编译式=压缩提炼要点（保留关键数字/结论/设计），非逐句机翻；缓存键=pmid/doi
"""
import json
import os
import urllib.request
from pathlib import Path

CACHE = Path(__file__).parent.parent / "search-results" / "trans_cache.json"

def _key():
    for env in [Path(__file__).parent.parent / ".env", Path.home() / ".vibe-trading" / ".env"]:
        if env.exists():
            for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("ZHIPU_API_KEY="):
                    return line.split("=", 1)[1].strip()
    return os.environ.get("ZHIPU_API_KEY", "")

def compile_zh(text, cache_key=""):
    """英文摘要 → 中文编译要点（3-5 句）。命中缓存零成本。"""
    if not text:
        return ""
    cache_key = cache_key or text[:60]
    if CACHE.exists():
        try:
            c = json.loads(CACHE.read_text(encoding="utf-8"))
            if cache_key in c:
                return c[cache_key]
        except Exception:
            c = {}
    else:
        c = {}
    key = _key()
    if not key:
        return ""
    def _has_cjk(s):
        return sum(1 for ch in s if chr(0x4e00) <= ch <= chr(0x9fff)) >= 15
    zh = ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://open.bigmodel.cn/api/coding/paas/v4/chat/completions",
                data=json.dumps({
                    "model": "glm-5.1",
                    "messages": [
                        {"role": "system", "content": "你是医学文献编译助手。用户给出英文文献摘要，你输出3-5句中文编译要点（保留研究设计、关键数字、结论与安全信号），直接输出中文正文，不要标题格式。"},
                        {"role": "user", "content": "编译：" + text[:2500]}],
                    "max_tokens": 600, "temperature": 0.3 + attempt * 0.2, "stream": False,
                }).encode(),
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=150) as r:
                out = json.loads(r.read().decode())
            cand = (out.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            while cand.startswith("#"):
                cand = cand.lstrip("# ").strip()
            if _has_cjk(cand):
                zh = cand
                break
        except Exception:
            continue
    if zh:
        c[cache_key] = zh
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    return zh  # 空则调用方标注翻译暂不可用，不阻塞报告
