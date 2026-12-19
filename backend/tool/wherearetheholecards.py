# -*- coding: utf-8 -*-
"""底牌到底存在哪裡？唯讀。

起因：`handplayercard` 只有 `card1`、`card2` 兩個牌欄位，
但資料庫裡有 476 手 OM（奧馬哈，4 張底牌）與 1 手 O8（也是 4 張）。
兩張以上的底牌不可能塞進兩個欄位，所以底牌一定還有別的存放處。

查三件事：
1. `handplayercard` 有幾列、card1/card2 有沒有值
2. `hand.handcard`（JSON 欄）長什麼樣、實際存了幾張
3. `handseating` 有沒有牌欄位
"""
import json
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


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def columnsof(tablename):
    return [x["column_name"] for x in rows("""SELECT "column_name" FROM information_schema.columns
                                              WHERE "table_schema"='public' AND "table_name"=%s
                                              ORDER BY "ordinal_position" """,[tablename])]


print("=== 1. handplayercard ===")
print("  欄位：%s"%", ".join(columnsof("handplayercard")))
total=rows("""SELECT COUNT(*) AS n FROM "handplayercard" WHERE "deletetime" IS NULL""")[0]["n"]
filled=rows("""SELECT COUNT(*) AS n FROM "handplayercard" WHERE "deletetime" IS NULL AND ("card1" IS NOT NULL AND "card1"<>'')""")[0]["n"]
print("  有效列 %d，其中 card1 有值的 %d"%(total,filled))

print("")
print("=== 2. hand.handcard（JSON 欄）===")
sample=rows("""SELECT h."id",h."gametype",h."handcard" FROM "hand" h
               WHERE h."deletetime" IS NULL AND h."handcard" IS NOT NULL AND h."handcard"<>''
               ORDER BY h."id" DESC LIMIT 3""")
for item in sample:
    raw=item["handcard"]
    print("  hand %s（%s）原始值前 200 字元："%(item["id"],item["gametype"]))
    print("    %s"%str(raw)[:200])

print("")
print("  按 gametype 統計 handcard 裡每位玩家的底牌張數：")
allrow=rows("""SELECT "id","gametype","handcard" FROM "hand" WHERE "deletetime" IS NULL""")
bucket={}
for item in allrow:
    gametype=item["gametype"]
    raw=item["handcard"]
    maxcard=0
    if raw:
        try:
            data=json.loads(raw) if isinstance(raw,str) else raw
        except Exception:
            data=None
        if isinstance(data,dict):
            for key in data:
                value=data[key]
                if isinstance(value,list):
                    count=len([x for x in value if x])
                    if count>maxcard:
                        maxcard=count
                elif isinstance(value,dict):
                    count=len([k for k in value if value[k]])
                    if count>maxcard:
                        maxcard=count
    key=(gametype,maxcard)
    bucket[key]=bucket.get(key,0)+1
for key in sorted(bucket,key=lambda x:(x[0],x[1])):
    print("    %-14s 底牌 %d 張：%4d 筆"%(key[0],key[1],bucket[key]))

print("")
print("=== 3. handseating 有沒有牌欄位 ===")
seatcol=columnsof("handseating")
cardcol=[x for x in seatcol if "card" in x.lower()]
print("  欄位共 %d 個，含 card 的：%s"%(len(seatcol),cardcol if cardcol else "（沒有）"))

print("")
print("=== 4. handseating.handcard 才是真的存放處 ===")
sample=rows("""SELECT s."handid",h."gametype",s."handcard" FROM "handseating" s
               JOIN "hand" h ON h."id"=s."handid"
               WHERE s."deletetime" IS NULL AND s."handcard" IS NOT NULL AND s."handcard"<>''
               ORDER BY s."handid" DESC LIMIT 3""")
for item in sample:
    print("  hand %s（%s）：%s"%(item["handid"],item["gametype"],str(item["handcard"])[:120]))

print("")
print("  按 gametype 統計每位玩家的底牌張數（取該手最多的一位）：")
seatrow=rows("""SELECT s."handid",h."gametype",s."handcard" FROM "handseating" s
                JOIN "hand" h ON h."id"=s."handid"
                WHERE s."deletetime" IS NULL AND h."deletetime" IS NULL""")
byhand={}
for item in seatrow:
    raw=item["handcard"]
    count=0
    if raw:
        try:
            data=json.loads(raw) if isinstance(raw,str) else raw
        except Exception:
            data=None
        if isinstance(data,list):
            count=len([x for x in data if x])
        elif isinstance(data,dict):
            count=len([k for k in data if data[k]])
    key=item["handid"]
    if key not in byhand or count>byhand[key][1]:
        byhand[key]=(item["gametype"],count)
bucket2={}
for key in byhand:
    bucket2[byhand[key]]=bucket2.get(byhand[key],0)+1
for key in sorted(bucket2,key=lambda x:(x[0],x[1])):
    print("    %-14s 底牌 %d 張：%4d 筆"%(key[0],key[1],bucket2[key]))

