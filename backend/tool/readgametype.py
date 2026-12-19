# -*- coding: utf-8 -*-
"""列出 gametype 表的全部列，確認 Big O 有沒有既有名稱與代碼可沿用。唯讀。"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

from function.sql import query
from api.initialize import SETTING

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]

print("=== gametype 表 ===")
row=query(DBNAME,"""SELECT*FROM "gametype" ORDER BY "id" """,[],DBSETTING) or []
for item in row:
    print(item)

print("")
print("=== hand.gametype 實際出現過的值 ===")
row=query(DBNAME,"""SELECT "gametype",COUNT(*) AS c FROM "hand" WHERE "deletetime" IS NULL GROUP BY "gametype" ORDER BY c DESC""",[],DBSETTING) or []
for item in row:
    print(item)
