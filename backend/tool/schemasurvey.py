# -*- coding: utf-8 -*-
"""
一次性調查（唯讀）：確認 org/player 那一套第一代 schema 是不是全都沒在用，
以及實際在用的 user/sessionplayer 那一套各表的量。

只跑 SELECT COUNT(*) 與 information_schema 查詢。
"""

import os
import sys

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

from function.sql import query
from api.initialize import SETTING

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def count(table):
    try:
        result=query(DBNAME,"""SELECT COUNT(*) AS n FROM "%s" """%table,[],DBSETTING)
        return result[0]["n"]
    except Exception as error:
        return "查詢失敗：%s"%str(error)[:60]


FIRSTGEN=["org","player","handcategory","handplayercard","playerstatdaily","playerstatistic","importsource","communitycard","handpot","handpotallocation"]
LIVE=["user","session","sessionplayer","hand","handseating","handbittingdata","pokertable"]

print("=== 第一代 schema（org / player 家族 + 正規化手牌表）===")
for t in FIRSTGEN:
    print("  %-22s %s"%(t,count(t)))

print()
print("=== 實際在用的表 ===")
for t in LIVE:
    print("  %-22s %s"%(t,count(t)))

print()
print("=== handseating 的鍵結構（決定分配表該用什麼當對象）===")
rows=query(DBNAME,"""
    SELECT c.column_name,c.data_type,c.is_nullable
    FROM information_schema.columns c
    WHERE c.table_schema='public' AND c.table_name='handseating'
    ORDER BY c.ordinal_position
""",[],DBSETTING)
for r in rows:
    print("  %-20s %-24s nullable=%s"%(r["column_name"],r["data_type"],r["is_nullable"]))

print()
print("=== handseating.sessionplayerid 有多少是空的（臨時選手）===")
total=query(DBNAME,"""SELECT COUNT(*) AS n FROM "handseating" """,[],DBSETTING)[0]["n"]
nullcount=query(DBNAME,"""SELECT COUNT(*) AS n FROM "handseating" WHERE "sessionplayerid" IS NULL""",[],DBSETTING)[0]["n"]
usernull=query(DBNAME,"""SELECT COUNT(*) AS n FROM "handseating" WHERE "userid" IS NULL""",[],DBSETTING)[0]["n"]
print("  handseating 總列數        %s"%total)
print("  sessionplayerid IS NULL   %s"%nullcount)
print("  userid IS NULL            %s"%usernull)

print()
print("=== 贏家分佈（分配表要能表達的東西）===")
rows=query(DBNAME,"""
    SELECT "handid",COUNT(*) AS winners
    FROM "handseating" WHERE "winnered"=true
    GROUP BY "handid" HAVING COUNT(*)>1
""",[],DBSETTING)
print("  多贏家（分池）的手牌數    %s"%len(rows))
