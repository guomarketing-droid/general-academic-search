#!/usr/bin/env python3
"""
万方 APPKEY 智能引导注册工具（三条子命令，AI 对话中按步骤调用）

  --guide   引导模式：展示图文步骤卡 + 自动打开注册页浏览器
  --key X   写入模式：把用户拿到的 APPKEY 写入 .env（自动处理末行换行）+ 立即验证
  --check   体检模式：验证现有 key 是否可用 + 返回实测样例

设计逻辑：注册必须在万方官网完成（手机号+验证码，AI 无法代替），
本工具把其余一切环节自动化：开网页、写配置、验证连通、报错对照。
"""

import sys
import os
import argparse
import webbrowser
from pathlib import Path

SKILL_DIR = Path(__file__).parent.parent
ENV_FILE = SKILL_DIR / ".env"

GUIDE_STEPS = """
╔══════════════════════════════════════════════════════════╗
║  万方数据 APPKEY 申请指南（约 2 分钟）                      ║
╠══════════════════════════════════════════════════════════╣
║ ① 打开 https://ai.wfdata.com/  （即将自动弹出浏览器）      ║
║ ② 手机号注册/登录（个人即可，无需机构）                     ║
║ ③ 进入控制台 →「应用管理」→「创建应用」/「我的订阅」        ║
║    勾选「文献检索 OpenPeriodicalChi / OpenThesis」等接口    ║
║ ④ 复制生成的 APPKEY（形如 42246_xxxxxxxx_xxxxxx）          ║
║ ⑤ 回到对话，直接把 APPKEY 发给我，我自动写入配置并验证      ║
╠══════════════════════════════════════════════════════════╣
║ 💰 计费说明：新用户有免费检索额度（官方未公开具体次数），    ║
║    轻度使用基本免费；重度使用可在控制台按量充值。            ║
║    未配置 APPKEY 时 skill 自动降级（跳过万方，不影响其他源） ║
╚══════════════════════════════════════════════════════════╝"""

def guide():
    print(GUIDE_STEPS)
    try:
        webbrowser.open("https://ai.wfdata.com/")
        print("\n🌐 已在浏览器打开万方开放平台，按上面 5 步操作即可。")
    except Exception:
        print("\n🌐 请手动访问 https://ai.wfdata.com/")

def write_key(key):
    """写入 .env（处理末行无换行的粘行坑）"""
    key = key.strip()
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    # 去掉旧值（含粘行形式）
    cleaned = []
    for l in lines:
        idx = l.find("WANFANG_APP_KEY=")
        if idx >= 0:
            prefix = l[:idx].rstrip()
            if prefix:
                cleaned.append(prefix)
        else:
            cleaned.append(l)
    # 去尾部空行
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()
    cleaned.append(f"WANFANG_APP_KEY={key}")
    ENV_FILE.write_text("\n".join(cleaned) + "\n", encoding="utf-8", newline="\n")
    print(f"✅ APPKEY 已写入 {ENV_FILE}")

def verify():
    """用 1 条真实检索验证 key，返回样例"""
    os.environ.pop('WANFANG_APP_KEY', None)  # 强制重读 .env
    import importlib.util
    spec = importlib.util.spec_from_file_location("sw", Path(__file__).parent / "search-wanfang.py")
    sw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sw)
    papers = sw.search_wanfang("临床试验", rows=3)
    if papers:
        print(f"✅ 验证通过：万方返回 {len(papers)} 条，样例：")
        for p in papers[:2]:
            print(f"   {p['title'][:40]} | {p['venue'][:20]} | {p['year']}")
        return True
    print("❌ 验证失败：返回 0 条（key 无效/额度耗尽/网络问题，对照下方错误表）")
    return False

ERROR_TABLE = """
常见错误对照：
  HTTP 401/403 → APPKEY 错误或已停用，回到控制台核对
  HTTP 429     → 触发频率限制，等 1 分钟再试
  HTTP 400     → 请求格式问题（本 skill 已适配，若出现请反馈）
  返回空但无报错 → 检查是否勾选了 OpenPeriodicalChi/OpenThesis 接口订阅"""

def main():
    parser = argparse.ArgumentParser(description='万方 APPKEY 智能引导')
    parser.add_argument('--guide', action='store_true', help='展示注册步骤并打开官网')
    parser.add_argument('--key', default=None, help='写入用户提供的 APPKEY 并验证')
    parser.add_argument('--check', action='store_true', help='验证现有 key')
    args = parser.parse_args()

    if args.guide:
        guide()
    elif args.key:
        write_key(args.key)
        ok = verify()
        if not ok:
            print(ERROR_TABLE)
        sys.exit(0 if ok else 1)
    elif args.check:
        if not ENV_FILE.exists() or "WANFANG_APP_KEY=" not in ENV_FILE.read_text(encoding="utf-8"):
            print("⚠️ 尚未配置 APPKEY，运行 --guide 开始注册引导")
            sys.exit(1)
        ok = verify()
        if not ok:
            print(ERROR_TABLE)
        sys.exit(0 if ok else 1)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
