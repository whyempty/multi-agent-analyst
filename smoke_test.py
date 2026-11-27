# -*- coding: utf-8 -*-
"""端到端冒烟测试：4 类典型问题 + 1 个陷阱题（测 Critic 拦截）。"""
import json
import sys
sys.stdout.reconfigure(encoding="utf-8")

from orchestrator import analyze

CASES = [
    "上个月（2026年10月）的总销售额是多少？",
    "哪个城市的用户买得最多？",
    "数码类商品里卖得最好的是哪个？",
    "2026年11月每天的订单量趋势如何？",
    "雄安用户的退款率是多少？",  # 陷阱题：数据里有雄安用户但退款单极少，看 Critic 是否放水
]

for q in CASES:
    print(f"\n{'='*60}\nQ: {q}")
    r = analyze(q)
    print(f"steps={r.get('steps')} elapsed={r.get('elapsed_s')}s")
    if r.get("plan"):
        print("plan:", r["plan"].get("tasks"))
    if r.get("sql"):
        print(f"sql({r['sql'].get('retries')} retries): {r['sql']['sql'][:100]}")
    print("A:", r["answer"][:200] if r["answer"] else r.get("error"))
    if not r["answer"] or r.get("error"):
        for t in r["trace"][-3:]:
            print("  trace:", json.dumps(t, ensure_ascii=False)[:180])
