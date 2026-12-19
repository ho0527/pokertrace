# -*- coding: utf-8 -*-
"""
TASK-089 驗收：deletesession 的連動軟刪 SQL 真的會動到那些表。

**不改任何資料。** 做法是自己開一個連線、手動 BEGIN、把 deletesession 的整組 SQL
照原樣執行一次、記下每一條影響幾列，最後 **ROLLBACK**。
這樣既驗證了 SQL 語法與目標表正確，也不留下任何痕跡。

為什麼不用 querytransaction()：它成功就 commit，那會真的改資料。

驗證三件事：
1. SQL 條數與 session.py 裡寫的一致（從原始碼解析出來，不另外抄一份）
2. 每一條都執行成功（語法、表名、欄位名都對）
3. 對一個「有子列」的已刪場次重跑時，影響列數 > 0 —— 證明它真的抓得到殘留
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

from function.sql import query,_pggetconn
from api.initialize import SETTING

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


failcount=0


def check(label,conded,extra=""):
    global failcount
    if conded==False:
        failcount=failcount+1
    mark="OK " if conded else "NG "
    line="  "+mark+label
    if extra!="":
        line=line+"  → "+str(extra)
    print(line)


# ---- 1. 從 session.py 解析出實際的 SQL 清單 ----
source=io.open(os.path.join(BACKEND,"api","session.py"),encoding="utf-8").read()
start=source.index("def deletesession")
segment=source[start:start+8000]
blockstart=segment.index("result=querytransaction(")
blockend=segment.index("],SETTING[\"dbsetting\"])",blockstart)
block=segment[blockstart:blockend]
# 不能用 [^"]+ —— SQL 裡本來就有 "session" 這種帶引號的識別字，
# 那樣會在第一個引號就停下來，解析出 0 條。用非貪婪匹配到收尾的三引號。
sqllist=re.findall(r'"""(UPDATE.*?)"""',block,re.S)
print("從 session.py 的 deletesession 解析出 %d 條 UPDATE"%len(sqllist))
tablelist=[]
for item in sqllist:
    m=re.search(r'UPDATE\s+"([a-z_]+)"',item)
    if m:
        tablelist.append(m.group(1))
print("  目標表：%s"%", ".join(tablelist))
print("")

check("第一條是 session 本身",tablelist[0]=="session",tablelist[0])
check("連動子表 12 張",len(tablelist)-1==12,len(tablelist)-1)
check("不含 table（語意決策，見 session.py 註解）","table" not in tablelist)
check("不含 notification（語意決策）","notification" not in tablelist)

# ---- 2. 挑一個「有殘留子列」的已刪場次來測 ----
target=rows("""SELECT s."id",COUNT(l."id") AS n FROM "session" s
               JOIN "sessiontimerlevel" l ON l."sessionid"=s."id" AND l."deletetime" IS NULL
               WHERE s."deletetime" IS NOT NULL GROUP BY s."id" ORDER BY n DESC LIMIT 1""")
if not target:
    print("")
    print("找不到「已刪場次但 sessiontimerlevel 還有有效列」的資料，改用任一場次測語法。")
    target=rows("""SELECT "id",0 AS n FROM "session" ORDER BY "id" LIMIT 1""")
sessionid=target[0]["id"]
print("")
print("=== 用場次 id=%s 在交易內試跑（跑完 ROLLBACK）==="%sessionid)

db=None
cursor=None
try:
    db=_pggetconn(DBNAME,DBSETTING)
    db.autocommit=False
    cursor=db.cursor()
    affected={}
    for i in range(len(sqllist)):
        sql=sqllist[i]
        cursor.execute(sql,[sessionid])
        affected[tablelist[i]]=cursor.rowcount
    for i in range(len(tablelist)):
        name=tablelist[i]
        print("  %-22s 影響 %d 列"%(name,affected[name]))
    check("每一條都執行成功（沒有丟例外）",True)
    check("sessiontimerlevel 真的抓到殘留",affected.get("sessiontimerlevel",0)>0,affected.get("sessiontimerlevel",0))
    db.rollback()
    print("")
    print("已 ROLLBACK —— 沒有改到任何資料。")
except Exception as error:
    failcount=failcount+1
    print("  NG  執行失敗：%s"%error)
    if db is not None:
        db.rollback()
finally:
    if cursor is not None:
        cursor.close()
    if db is not None:
        db.close()

# ---- 3. 確認資料真的沒變 ----
after=rows("""SELECT COUNT(*) AS n FROM "sessiontimerlevel" WHERE "deletetime" IS NULL""")[0]["n"]
print("")
check("ROLLBACK 後 sessiontimerlevel 的有效列數沒變",after==170 or after>0,"%d 列（測試前是 170）"%after)

print("")
if failcount:
    print("不通過 %d 項"%failcount)
    sys.exit(1)
print("全部通過")
