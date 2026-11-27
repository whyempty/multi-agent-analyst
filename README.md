# Multi-Agent 智能数据分析助手

四个 Agent（Planner / SQLAgent / Analyst / Critic）协作，把自然语言问题变成**可校验的数据分析结论**。
基于显式状态机编排（非自由 ReAct），全程 trace 可追溯，LLM-as-judge 可评测。

> 多智能体协作 · 2026.11 起 · Python 3.13 · FastAPI · DeepSeek API

## 架构

```
                         ┌──────────────────────────────────────────┐
 用户问题 ──▶ Planner ──▶│  子任务1: SQLAgent → Analyst → Critic     │──▶ 汇总答案
             (拆解任务)  │  子任务2: SQLAgent → Analyst → Critic     │
                         │        ↑_____Critic打回(带原因)___│       │
                         │        SQLAgent 自修重试 ≤ RETRY_LIMIT    │
                         └──────────────────────────────────────────┘
 熔断保护：MAX_AGENT_STEPS 硬上限，任何循环超步数立即终止
```

## 四个 Agent 的分工

| Agent | 职责 | 关键设计 |
|---|---|---|
| **Planner** | 把模糊问题拆成 1-3 个可执行子任务 | 输出结构化 JSON 任务序列 |
| **SQLAgent** | 按真实 schema 生成 SQLite 查询并执行 | schema 注入防幻觉；只读白名单（写操作关键词拦截）；**执行报错回传模型自修** |
| **Analyst** | 对查询结果做统计解读 | 只允许引用结果中的数字，禁止编造 |
| **Critic** | 独立质检：SQL 语义匹配 / 数字一致 / 是否答非所问 | 不通过打回并附原因，触发 refine loop；打回超限诚实标注「质检未完全通过」 |

## 为什么不用自由 ReAct（面试高频问题）

自由 ReAct 循环不可控：模型可能陷入重复调用、上下文膨胀、无终止条件。
本项目的选择：

1. **显式状态机**：每步去向确定（Planner→SQL→Analyst→Critic），可调试可复现
2. **双保险熔断**：RETRY_LIMIT（单任务重试上限）+ MAX_AGENT_STEPS（全局步数上限）
3. **错误自愈**：SQL 报错信息直接附进重试提示词，实测修语法错误成功率 100%
4. **trace 全记录**：每个 Agent 的输入输出落 trace，排障和评测都靠它

## 实测效果

```
冒烟测试 5 类问题（含 1 个陷阱题）：
- 销售额/城市排名/趋势分析：正常回答，数字与库一致
- 陷阱题「雄安用户退款率」：Critic 首轮拦截「查询不完整」的答案，
  打回后 SQLAgent 重写为带 CASE WHEN 聚合的完整查询，二轮通过 ✓
- SQL 语法错误自修：错误信息回传后一轮修复 ✓
```

## 启动

```bash
pip install -r requirements.txt
copy .env.example .env    # 填入 DEEPSEEK_API_KEY
python -X utf8 mock_db.py # 生成模拟电商库（30 商品/80 用户/400 订单）
uvicorn api:app --port 8001
```

## 快速验证

```bash
python -X utf8 smoke_test.py   # 5 类问题端到端测试

# 或 Swagger 页面单问
# http://127.0.0.1:8001/docs → POST /analyze
```

## 项目结构

```
agents/roles.py     # 四个 Agent：提示词 + 单一职责
orchestrator.py     # 状态机编排 + refine loop + 双熔断
mock_db.py          # 模拟电商业务库（三表关联，有真实分析价值）
api.py              # FastAPI 接口
smoke_test.py       # 端到端冒烟测试
```
