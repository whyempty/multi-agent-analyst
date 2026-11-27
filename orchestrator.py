# -*- coding: utf-8 -*-
"""编排器：状态机调度四个 Agent + Critic 打回重试循环。

流程：
Planner 拆题 → SQLAgent 生成执行 → Analyst 解读 → Critic 校验
                                      ↑______________│ 不通过(≤RETRY_LIMIT 次)
                                            打回+错误上下文

设计要点（面试讲点）：
1. 显式状态机而非自由 ReAct：每步去向确定，可控可调试，不会无限循环。
2. MAX_AGENT_STEPS 硬上限：任何 LLM 驱动的循环必须有步数熔断。
3. 错误回传自愈：SQL 执行失败时把错误信息附在重试提示词里，模型自修。
4. trace 全程记录：每个 Agent 的输入输出可追溯（排障与评测的基础）。
"""
import time
from config import MAX_AGENT_STEPS, RETRY_LIMIT
from agents.roles import planner, sql_agent, analyst, critic


def analyze(question: str) -> dict:
    trace = []
    steps = 0
    error_ctx = ""

    t0 = time.time()
    plan = planner(question)
    steps += 1
    trace.append({"agent": "Planner", "output": plan})

    final_answer, verdict, sql_info = None, None, None
    retries = 0
    # 多任务支持：Planner 拆出的每个子任务独立走 SQL→Analyst→Critic 闭环，
    # 各任务独立计数重试（踩坑记录：共享 retries 会让后面任务失去自修机会）
    answers = []
    any_error = None

    for task in plan.get("tasks", [question]):
        task_retries = 0
        while True:  # refine loop，由 RETRY_LIMIT 和 MAX_AGENT_STEPS 双保险控制
            if steps >= MAX_AGENT_STEPS:
                answers.append("分析失败：超出最大步数限制（防循环熔断触发）。")
                any_error = "max_steps"
                break

            sres = sql_agent(task, error_ctx)
            steps += 1
            trace.append({"agent": "SQLAgent", "task": task, "sql": sres["sql"], "raw": sres["result"][:500]})

            if sres["result"].startswith("ERROR:"):
                error_ctx = sres["result"]
                if task_retries >= RETRY_LIMIT:
                    answers.append(f"子任务「{task}」查询执行失败，已达重试上限。")
                    any_error = "sql_failed"
                    break
                task_retries += 1
                continue  # SQL 自修重试

            answer = analyst(question, sres)
            steps += 1
            trace.append({"agent": "Analyst", "output": answer})

            verdict = critic(question, sres, answer)
            steps += 1
            trace.append({"agent": "Critic", "verdict": verdict})

            if verdict.get("pass"):
                answers.append(answer)
                sql_info = {"sql": sres["sql"], "retries": task_retries}
                error_ctx = ""
                break
            # Critic 打回：带上原因重新生成 SQL 与分析
            error_ctx = verdict.get("reason", "")
            task_retries += 1
            if task_retries > RETRY_LIMIT:
                answers.append(answer + "\n（注：质检未完全通过，仅供参考）")  # 诚实标注
                sql_info = {"sql": sres["sql"], "retries": task_retries - 1, "critic_overruled": True}
                break

    final_answer = "\n\n".join(answers) if answers else None
    return {
        "answer": final_answer,
        "sql": sql_info,
        "plan": plan,
        "trace": trace,
        "steps": steps,
        "elapsed_s": round(time.time() - t0, 2),
        "error": any_error,
    }
