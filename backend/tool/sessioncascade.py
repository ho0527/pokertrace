# -*- coding: utf-8 -*-
"""deletesession 的連動軟刪缺了哪些表。唯讀。

列出所有「有 sessionid 欄且有 deletetime 欄」的表，對照 session.py 的 deletesession
實際 UPDATE 了哪幾張，差集就是缺漏。順便統計每張表現在有幾筆「父場次已刪、自己還有效」。
"""
import io
import os
import re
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


# 1. 哪些表同時有 sessionid 與 deletetime
candidate=[]
for item in rows("""SELECT "table_name" FROM information_schema.columns
                    WHERE "table_schema"='public' AND "column_name"='sessionid'
                    ORDER BY "table_name" """):
    name=item["table_name"]
    cols=[x["column_name"] for x in rows("""SELECT "column_name" FROM information_schema.columns
                                            WHERE "table_schema"='public' AND "table_name"=%s""",[name])]
    if "deletetime" in cols:
        candidate.append(name)

print("有 sessionid 且有 deletetime 的表共 %d 張："%len(candidate))
print("  %s"%", ".join(candidate))
print("")

# 2. deletesession 實際 UPDATE 了哪幾張
source=io.open(os.path.join(BACKEND,"api","session.py"),encoding="utf-8").read()
start=source.index("def deletesession")
segment=source[start:start+4000]
# **不可以要求 "deletetime" 是 SET 的第一個欄位。** 欄位順序在 SQL 沒有語意，
# 依賴它就會漏看 —— 2026-08-06 的 tablestaff 就是這樣被漏掉的
# （它寫成 SET "endtime"=…,"endsource"=…,"deletetime"=NOW()，deletetime 排第三）。
# 改成：抓出每一句 UPDATE "表" SET … 到 WHERE 為止的內容，再看裡面有沒有寫 deletetime。
cascaded=set()
for name,body in re.findall(r"""UPDATE\s+"([a-z_]+)"\s+SET\s+(.*?)\s+WHERE""",segment,re.DOTALL):
    if re.search(r""""deletetime"\s*=""",body):
        cascaded.add(name)
cascaded.discard("session")
print("deletesession 目前連動軟刪：%s"%", ".join(sorted(cascaded)))
print("")

# 刻意不連動的表，以及理由。列在這裡是為了讓「缺漏」清單只剩下真正該處理的 ——
# 不然每次跑都會看到同樣幾張，久了就沒有人在看那個清單了。
DELIBERATE={
    "table": "deletetable 明文只軟刪那一張牌桌、不連動手牌；從場次刪下來要不要連整棵 hand 一起刪是獨立決策",
    "notification": "通知是**使用者的紀錄**，場次被刪就把使用者收到的通知一起刪掉可能是錯的，需要產品決策",
    "staffworklog": "工時是**已經發生的事實**，人真的做了那些小時要照付；deletesession 只關掉未結束的段，不軟刪（2026-08-06）"
}

missing=[t for t in candidate if t not in cascaded and t not in DELIBERATE]
skiped=[t for t in candidate if t not in cascaded and t in DELIBERATE]

print("=== 刻意不連動：%d 張 ==="%len(skiped))
for name in skiped:
    print("  %-26s %s"%(name,DELIBERATE[name]))
print("")

print("=== 缺漏的表：%d 張 ==="%len(missing))
for name in missing:
    total=rows("""SELECT COUNT(*) AS n FROM "%s" c JOIN "session" p ON p."id"=c."sessionid"
                  WHERE c."deletetime" IS NULL AND p."deletetime" IS NOT NULL"""%name)[0]["n"]
    orphan=rows("""SELECT COUNT(*) AS n FROM "%s" c LEFT JOIN "session" p ON p."id"=c."sessionid"
                   WHERE c."sessionid" IS NOT NULL AND p."id" IS NULL AND c."deletetime" IS NULL"""%name)[0]["n"]
    alive=rows("""SELECT COUNT(*) AS n FROM "%s" WHERE "deletetime" IS NULL"""%name)[0]["n"]
    mark="   ← **目前就有殘留**" if (total or orphan) else ""
    print("  %-26s 有效列 %5d，其中父場次已刪 %3d，父場次不存在 %3d%s"%(name,alive,total,orphan,mark))
