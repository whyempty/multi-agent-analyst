# -*- coding: utf-8 -*-
"""四个 Agent 的角色定义与执行逻辑。

角色设计（面试讲点）：
- Planner：把模糊的自然语言问题拆解为可执行的子任务序列
- SQLAgent：根据 schema 生成只读 SQL 并执行
- Analyst：对查询结果做统计解读，输出结论
- Critic：独立校验「SQL 是否回答了问题」「结论是否有数据支撑」，
  不通过则打回并附原因（refine loop）——这是可靠性的关键

每个 Agent 都是「提示词 + 单一职责」：提示词里写明输入输出契约，
状态机（orchestrator）负责调度，Agent 之间只通过 state 传递数据。
"""
import json
import re
import sqlite3

from llm import chat
from config import DB_URL, RETRY_LIMIT
from mock_db import SCHEMA_DOC

DB_PATH = DB_URL.replace("sqlite:///", "")


# ---------- 工具：SQL 只读执行 ----------
def run_sql(sql: str) -> str:
    """只读白名单 + 错误回传（把错误信息喂回模型让它自修，是 Agent 自愈的关键）。"""
    s = sql.strip().rstrip(";")
    if not s.lower().startswith("select"):
        return "ERROR: 仅允许 SELECT 查询"
    forbidden = ["drop", "delete", "insert", "update", "alter", "create", "attach"]
    if any(k in s.lower() for k in forbidden):
        return "ERROR: 检测到写操作关键词，已拦截"
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.execute(s)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(50)
        conn.close()
        return json.dumps({"columns": cols, "rows": rows}, ensure_ascii=False)
    except Exception as e:
        return f"ERROR: {e}"


# ---------- Agent 1: Planner ----------
def planner(question: str) -> dict:
    prompt = f"""你是任务规划师。数据库结构：
{SCHEMA_DOC}

用户问题：{question}

请把问题拆解为 1-3 个按序执行的子任务，每个子任务注明需要什么数据。
输出 JSON：{{"tasks": ["任务1", "任务2"], "needs_sql": true/false}}
只输出 JSON。"""
    out = chat([{"role": "user", "content": prompt}], temperature=0)
    try:
        return json.loads(out[out.index("{"): out.rindex("}") + 1])
    except Exception:
        return {"tasks": [question], "needs_sql": True}


# ---------- Agent 2: SQLAgent ----------
def sql_agent(task: str, error_context: str = "") -> dict:
    sys_prompt = f"""你是 SQL 专家。数据库结构：
{SCHEMA_DOC}

规则：
1. 只输出一条 SQLite SELECT 语句，不要解释。
2. 金额统计用 ROUND；日期比较用字符串比较（YYYY-MM-DD 格式可直接比较）。
3. 注意排除已退款订单（status != '已退款'）当题目涉及真实销量/收入。
{('上次执行失败信息，必须修正：' + error_context) if error_context else ''}"""
    out = chat([{"role": "system", "content": sys_prompt},
                {"role": "user", "content": f"任务：{task}\n只输出 SQL。"}], temperature=0)
    sql = out.strip().strip("`")
    sql = re.sub(r"^sql\s*", "", sql, flags=re.I).strip().rstrip(";")
    result = run_sql(sql)
    return {"sql": sql, "result": result, "task": task}


# ---------- Agent 3: Analyst ----------
def analyst(question: str, sql_result: dict) -> str:
    prompt = f"""你是数据分析师。根据 SQL 查询结果回答用户问题，要求：
1. 先给出直接结论（数字），再给 1-2 句解读。
2. 数字保留两位小数，不要编造结果里没有的数据。

用户问题：{question}
查询语句：{sql_result['sql']}
查询结果：{sql_result['result']}

用中文简洁回答。"""
    return chat([{"role": "user", "content": prompt}])


# ---------- Agent 4: Critic ----------
def critic(question: str, sql_result: dict, answer: str) -> dict:
    prompt = f"""你是质检员。判断下面的回答是否合格：
标准 A：SQL 语义与用户问题匹配（查对了表和字段）。
标准 B：回答中的数字与查询结果一致，无编造。
标准 C：回答直接回应了问题（不是答非所问）。

用户问题：{question}
SQL：{sql_result['sql']}
查询结果：{sql_result['result'][:600]}
回答：{answer}

输出 JSON：{{"pass": true/false, "reason": "不通过原因及修正建议，通过则为空"}}
只输出 JSON。"""
    out = chat([{"role": "user", "content": prompt}], temperature=0)
    try:
        return json.loads(out[out.index("{"): out.rindex("}") + 1])
    except Exception:
        return {"pass": True, "reason": ""}
