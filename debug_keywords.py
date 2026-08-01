# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, 'C:/Users/xingyun/WorkBuddy/2026-07-09-22-51-24/website_manager')

import json
import sqlite3

DB_PATH = 'C:/Users/xingyun/WorkBuddy/2026-07-09-22-51-24/website_manager/data.db'

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

# 查看数据库中的原始存储
row = conn.execute("SELECT value FROM settings WHERE key = 'violation_keywords'").fetchone()
if row:
    raw = row['value']
    print("=== 数据库原始值 (前200字符) ===")
    print(repr(raw[:200]))
    print()
    
    # 尝试解析
    try:
        kw_list = json.loads(raw)
        print(f"=== 解析成功，共 {len(kw_list)} 个关键词 ===")
        for i, kw in enumerate(kw_list[:10]):
            print(f"  {i+1}. {kw} (type={type(kw).__name__}, bytes={kw.encode('utf-8')})")
    except Exception as e:
        print(f"解析失败: {e}")
else:
    print("数据库中没有找到 violation_keywords")

# 检查数据库编码
print("\n=== 数据库编码信息 ===")
print(f"PRAGMA encoding: {conn.execute('PRAGMA encoding').fetchone()[0]}")

conn.close()

# 测试从 app 模块获取
from app import get_violation_keywords
keywords = get_violation_keywords()
print(f"\n=== get_violation_keywords() 返回 {len(keywords)} 个关键词 ===")
for i, kw in enumerate(keywords[:10]):
    print(f"  {i+1}. [{kw}] bytes={kw.encode('utf-8')}")
