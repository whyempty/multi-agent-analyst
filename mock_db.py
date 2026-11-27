# -*- coding: utf-8 -*-
"""业务数据库：模拟电商销售数据（智能体的分析对象）。

设计意图（面试讲点）：给 Agent 一个「真实的业务库」而不是玩具表——
订单/商品/用户三表关联，才能产生有分析价值的多表查询任务。
"""
import random
import sqlite3
from pathlib import Path

from config import DB_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT,
    category TEXT,
    price REAL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT,
    city TEXT,
    register_date TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    amount REAL,
    order_date TEXT,
    status TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(product_id) REFERENCES products(id)
);
"""

CITIES = ["北京", "上海", "广州", "深圳", "杭州", "成都", "西安", "雄安"]
CATEGORIES = ["数码", "家居", "服饰", "食品", "图书"]


def init_db(force: bool = False):
    db_path = DB_URL.replace("sqlite:///", "")
    if Path(db_path).exists() and not force:
        return
    random.seed(42)  # 可复现
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)

    products = [(i, f"{cat}商品{i:03d}", cat, round(random.uniform(19, 999), 2))
                for i, cat in enumerate(
                    (random.choice(CATEGORIES) for _ in range(30)), start=1)]
    users = [(i, f"用户{i:04d}", random.choice(CITIES),
              f"2025-{random.randint(1,12):02d}-{random.randint(1,28):02d}")
             for i in range(1, 81)]

    orders = []
    for i in range(1, 401):
        uid, pid = random.randint(1, 80), random.randint(1, 30)
        qty = random.randint(1, 5)
        price = products[pid - 1][3]
        amt = round(qty * price, 2)
        status = random.choices(["已完成", "已退款", "配送中"], weights=[8, 1, 1])[0]
        date = f"2026-{random.randint(1,11):02d}-{random.randint(1,28):02d}"
        orders.append((i, uid, pid, qty, amt, date, status))

    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
    conn.executemany("INSERT INTO users VALUES (?,?,?,?)", users)
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", orders)
    conn.commit()
    conn.close()


SCHEMA_DOC = """数据库为电商销售库，三张表：
- products(id, name 商品名, category 类别[数码/家居/服饰/食品/图书], price 单价)
- users(id, name, city 城市, register_date 注册日期)
- orders(id, user_id, product_id, quantity 数量, amount 订单金额, order_date 下单日期, status 状态[已完成/已退款/配送中])
关联：orders.user_id → users.id；orders.product_id → products.id"""


if __name__ == "__main__":
    init_db(force=True)
    conn = sqlite3.connect(DB_URL.replace("sqlite:///", ""))
    for t in ["products", "users", "orders"]:
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t}: {n} rows")
    conn.close()
