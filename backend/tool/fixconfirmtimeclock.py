# -*- coding: utf-8 -*-
"""把 sessionplayer.confirmtime 裡用真 UTC 寫的舊列，補回本地時鐘。

背景
----
2026-08-06 之前，confirmtime 有三個寫入點，其中兩個用 SQL 的 NOW()（真 UTC）、
一個用 nowtime()（本地牆上時間）。全站慣例是存本地時間、前端原樣顯示，
所以真 UTC 那些列**顯示會早一個時區**，而且與本地那些列排序時互相錯位 ——
排座依 `ORDER BY confirmtime, registertime, id`，真實最早確認的人會被排到最後。

程式碼已在 2026-08-06 統一成 nowtime()（sessionplayer.py 的三處），
所以**新資料不會再混**。這支只處理舊資料。

怎麼分辨哪一列是哪個時鐘寫的
--------------------------
`nowtime()` 是 `strftime("%Y-%m-%d %H:%M:%S")` —— **微秒必為 0**。
SQL 的 `NOW()` 有微秒（剛好為 0 的機率約百萬分之一）。

所以：`confirmtime <> date_trunc('second', confirmtime)` → 真 UTC 寫的，要補。

**這個判準有已知的邊界**：真 UTC 寫的列若微秒剛好是 0 就會被漏掉，
本地寫的列不可能有微秒所以不會被誤改。也就是**寧可漏改，不會改錯**。
漏掉的列數會在報告裡標出估計值。

偏移量怎麼決定
-------------
不寫死 8 小時 —— 用機器當下的本地時區偏移（`nowtime()` 與 SQL `NOW()` 的實測差），
與 `nowtime()` 讀的是同一個來源。**若機器時區在資料寫入期間變動過，這支會算錯**，
所以跑之前先看報告裡的偏移量對不對。

用法
----
    python tool/fixconfirmtimeclock.py            # 乾跑，只看會改幾列、改成什麼
    python tool/fixconfirmtimeclock.py --apply    # 真的改

**跑 --apply 前一定要先備份**：
    call .\\localenv.cmd && python tool\\dumpdatabase.py pokertrace_before_confirmtime.dump
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")))

from function.sql import query
from function.thing import nowtime
from api.initialize import SETTING

DB=SETTING["dbname"]
S=SETTING["dbsetting"]
applyed="--apply" in sys.argv
# 可以指定資料庫名稱（第一個非 -- 開頭的參數），這樣從測試機就能對正式庫先乾跑量化，
# 不必把這支工具複製到正式機。連線設定共用同一台 PostgreSQL。
for arg in sys.argv[1:]:
    if not arg.startswith("--"):
        DB=arg

offsetrow=query(DB,"""SELECT EXTRACT(EPOCH FROM (%s::timestamptz-NOW()))/3600 AS hour""",[nowtime()],S)
if not offsetrow:
    print("連不上資料庫，查不了。查不了不等於沒事。")
    sys.exit(2)
MEASUREDHOUR=round(float(offsetrow[0]["hour"]),4)
# 實測值會夾帶查詢往返的延遲（例如 7.9998 而不是 8.0000）。
# **時區偏移一定是整分鐘**，所以四捨五入到分鐘 —— 不然每一列都會被搬動時差幾秒，
# 而且那個誤差是隨機的、事後看不出來。
OFFSETSECOND=int(round(MEASUREDHOUR*3600/60.0))*60
OFFSETHOUR=OFFSETSECOND/3600.0

print("資料庫：%s"%DB)
print("本地時鐘與 SQL NOW() 的實測差：%.4f 小時 → 對齊到整分鐘後採用 %+d 秒（%.2f 小時）"%(MEASUREDHOUR,OFFSETSECOND,OFFSETHOUR))
if abs(OFFSETHOUR)<0.01:
    print("兩個時鐘一致（機器時區就是 UTC），沒有東西要修。")
    sys.exit(0)
print("")

total=query(DB,"""
    SELECT COUNT(*) AS total,
           COUNT(*) FILTER (WHERE "confirmtime"=date_trunc('second',"confirmtime")) AS localclock,
           COUNT(*) FILTER (WHERE "confirmtime"<>date_trunc('second',"confirmtime")) AS utcclock
    FROM "sessionplayer" WHERE "confirmtime" IS NOT NULL""",[],S)[0]
print("sessionplayer.confirmtime 有值的列 %s："%total["total"])
print("   本地時鐘（微秒=0，不動）      %s 列"%total["localclock"])
print("   真 UTC（有微秒，要補 %+.2f 小時） %s 列"%(OFFSETHOUR,total["utcclock"]))
print("")

# 漏改估計：真 UTC 寫的列若微秒剛好 0 會被誤認成本地。用「本地列裡有多少落在
# 明顯不可能的本地時間」估不出來，只能給機率上界。
missrate=int(total["utcclock"])/1000000.0
print("判準的已知邊界：真 UTC 但微秒剛好為 0 的列會被漏掉，估計 %.4f 列（不會改錯，只會漏改）。"%missrate)
print("")

sessionlist=query(DB,"""
    SELECT "sessionid",
           COUNT(*) FILTER (WHERE "confirmtime"=date_trunc('second',"confirmtime")) AS localclock,
           COUNT(*) FILTER (WHERE "confirmtime"<>date_trunc('second',"confirmtime")) AS utcclock
    FROM "sessionplayer" WHERE "confirmtime" IS NOT NULL AND "deletetime" IS NULL
    GROUP BY "sessionid"
    HAVING 0<COUNT(*) FILTER (WHERE "confirmtime"=date_trunc('second',"confirmtime"))
       AND 0<COUNT(*) FILTER (WHERE "confirmtime"<>date_trunc('second',"confirmtime"))
    ORDER BY "sessionid\"""",[],S)
print("=== 兩種時鐘並存的場次（排座順序目前是錯的）：%d 個 ==="%len(sessionlist or []))
for row in sessionlist or []:
    print("   session %-5s 本地 %s 列 / 真UTC %s 列"%(row["sessionid"],row["localclock"],row["utcclock"]))
print("")

sample=query(DB,"""
    SELECT "id","sessionid","confirmtime",
           date_trunc('second',"confirmtime"+make_interval(secs=>%s)) AS newvalue
    FROM "sessionplayer"
    WHERE "confirmtime" IS NOT NULL AND "confirmtime"<>date_trunc('second',"confirmtime")
    ORDER BY "id" DESC LIMIT 5""",[OFFSETSECOND],S)
print("=== 改動樣本（最新 5 列）===")
for row in sample or []:
    print("   id=%-5s session=%-5s %s  →  %s"%(row["id"],row["sessionid"],row["confirmtime"],row["newvalue"]))
print("")

if applyed and DB=="pokertrace" and "--production" not in sys.argv:
    print("---")
    print("目標是**正式庫**。要真的執行請再加 --production，並確認已經備份：")
    print("    python tool/dumpdatabase.py pokertrace_before_confirmtime.dump")
    sys.exit(2)

if not applyed:
    print("---")
    print("這是**乾跑**，沒有改任何資料。")
    print("確認上面的偏移量與列數無誤後，先備份再加 --apply：")
    print("    call .\\localenv.cmd && python tool\\dumpdatabase.py pokertrace_before_confirmtime.dump")
    print("    call .\\localenv.cmd && python tool\\fixconfirmtimeclock.py --apply")
    sys.exit(0)

print("=== 執行更新 ===")
# 加完偏移後**截到秒**。這有兩個作用：
#   1. 形狀與 nowtime() 寫的列一致（都沒有微秒）
#   2. 讓這支變成**冪等**的 —— 改過的列下次就不符合 WHERE 條件，重跑不會再加一次
# 沒有第 2 點的話，不小心跑兩次就是再偏一個時區，而且看不出來。
result=query(DB,"""
    UPDATE "sessionplayer"
       SET "confirmtime"=date_trunc('second',"confirmtime"+make_interval(secs=>%s))
     WHERE "confirmtime" IS NOT NULL AND "confirmtime"<>date_trunc('second',"confirmtime")""",
    [OFFSETSECOND],S)
print("   query() 回傳：%s"%result)

after=query(DB,"""
    SELECT COUNT(*) FILTER (WHERE "confirmtime"<>date_trunc('second',"confirmtime")) AS utcclock,
           COUNT(*) FILTER (WHERE "confirmtime"=date_trunc('second',"confirmtime")) AS localclock
    FROM "sessionplayer" WHERE "confirmtime" IS NOT NULL""",[],S)[0]
print("   更新後：本地時鐘 %s 列 / 仍帶微秒 %s 列（預期 0）"%(after["localclock"],after["utcclock"]))
print("")
if 0<int(after["utcclock"]):
    print("仍有帶微秒的列 —— 更新沒有全部套用，請查明再處理。")
    sys.exit(1)
print("完成。這支是冪等的（改過的列不再符合條件），重跑是空操作。")
print("接著確認：兩種時鐘並存的場次數應為 0，且畫面上的報到時間與實際一致。")
