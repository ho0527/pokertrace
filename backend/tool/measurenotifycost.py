# -*- coding: utf-8 -*-
"""
TASK-054：量測「場次即將開始」通知在大型場次的寫入成本。

notifysessionstart() 目前對每個收件人各呼叫一次 notifyevent()，也就是**逐筆 INSERT**。
測試機最大的場次只有 7 名報名者，數百人的場次從沒測過。開賽前那一分鐘，
6 個 worker 中會有一個一次寫入數百列。

這支腳本建立一個測試場次，塞入指定人數的報名者，實際跑一次通知並計時，
然後與「同一批資料改用單次交易批次寫入」的耗時對照，最後全部清乾淨。

用法：

    call .\\localenv.cmd && python tool\\measurenotifycost.py [人數]

**會寫入資料**（測試場次、報名者、通知），但結束時依 id 硬刪除並與基準列數對帳。
"""

import os
import sys
import time

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

import django
os.environ.setdefault("DJANGO_SECRET_KEY","tool-only-not-a-real-secret")
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
django.setup()

from function.sql import query,querytransaction
from api.initialize import SETTING
from api import schedulerjob

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]
MARK="[TASK-054 壓測]"
PLAYERCOUNT=int(sys.argv[1]) if len(sys.argv)>1 else 300


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def main():
    print("資料庫：%s"%DBNAME)
    print("人數  ：%s"%PLAYERCOUNT)
    print()

    baseline={}
    for table in ["session","sessionplayer","notification"]:
        baseline[table]=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
    print("基準列數：%s"%baseline)

    sample=rows("""SELECT "userid","clubid" FROM "session" WHERE "deletetime" IS NULL AND "clubid" IS NOT NULL ORDER BY "id" DESC LIMIT 1""")
    ownerid=sample[0]["userid"]
    clubid=sample[0]["clubid"]
    userlist=[r["id"] for r in rows("""SELECT "id" FROM "user" WHERE "deletetime" IS NULL ORDER BY "id" """)]
    print("可用帳號數：%s（人數超過時會重複使用同一批帳號，通知列數不受影響）"%len(userlist))
    print()

    sessionid=None
    try:
        result=querytransaction(DBNAME,[[
            """
            WITH inserted AS (
                INSERT INTO "session"("userid","name","clubid","owned","starttime","createtime")
                VALUES(%s,%s,%s,true,NOW()+INTERVAL '5 minute',NOW())
                RETURNING "id"
            )
            SELECT * FROM inserted
            """,[ownerid,"%s"%MARK,clubid]
        ]],DBSETTING)
        sessionid=result[0][0]["id"]
        print("測試場次 id=%s"%sessionid)

        # 報名者：同一個帳號在同一場次只會被 UNION 去重成一筆，所以要湊出 N 個
        # 不同收件人，必須有 N 個不同的 userid。帳號不夠時就以實際帳號數為上限。
        target=min(PLAYERCOUNT,len(userlist))
        if target<PLAYERCOUNT:
            print("  註：可用帳號只有 %s 個，實際收件人數以此為準"%target)
        sqllist=[]
        for i in range(target):
            sqllist.append(['INSERT INTO "sessionplayer"("sessionid","userid","status","createtime")VALUES(%s,%s,%s,NOW())',[sessionid,userlist[i],"confirmed"]])
        querytransaction(DBNAME,sqllist,DBSETTING)
        recipient=schedulerjob.startnotifyrecipient(sessionid,ownerid)
        print("實際收件人數：%s"%len(recipient))
        print()

        print("=== 目前實作（notifysessionstart 走的路徑）===")
        start=time.perf_counter()
        sent=schedulerjob.notifysessionstart({"id": sessionid,"userid": ownerid,"name": MARK})
        elapsed=(time.perf_counter()-start)*1000.0
        print("  寄出 %s 則，耗時 %.1f ms（每則 %.2f ms）"%(sent,elapsed,elapsed/max(sent,1)))
        written=rows("""SELECT COUNT(*) AS n FROM "notification" WHERE "sessionid"=%s""",[sessionid])[0]["n"]
        print("  實際寫入 %s 列"%written)
        print()

        querytransaction(DBNAME,[['DELETE FROM "notification" WHERE "sessionid"=%s',[sessionid]]],DBSETTING)

        print("=== 對照組：同一批資料自己用單次交易批次寫入 ===")
        batch=[]
        for userid in recipient:
            batch.append(['INSERT INTO "notification"("userid","sessionid","type","title","message","createtime")VALUES(%s,%s,%s,%s,%s,NOW())',[userid,sessionid,"sessionstart",MARK,MARK]])
        start=time.perf_counter()
        querytransaction(DBNAME,batch,DBSETTING)
        elapsed2=(time.perf_counter()-start)*1000.0
        written2=rows("""SELECT COUNT(*) AS n FROM "notification" WHERE "sessionid"=%s""",[sessionid])[0]["n"]
        print("  寫入 %s 列，耗時 %.1f ms（每則 %.2f ms）"%(written2,elapsed2,elapsed2/max(written2,1)))
        print()

        print("=== 結論 ===")
        print("  目前實作 %.1f ms vs 對照組 %.1f ms，差 %.1f 倍"%(elapsed,elapsed2,elapsed/max(elapsed2,0.001)))
        print("  以 %s 名收件人推估 300 人：目前實作約 %.0f ms、對照組約 %.0f ms"%(written,elapsed/max(written,1)*300,elapsed2/max(written2,1)*300))
        print("  （2026-07-29 改批次前的基準：61 名收件人 248.5 ms，推估 300 人約 1222 ms）")

    finally:
        print()
        print("=== 清理 ===")
        if sessionid:
            querytransaction(DBNAME,[
                ['DELETE FROM "notification" WHERE "sessionid"=%s',[sessionid]],
                ['DELETE FROM "sessionplayer" WHERE "sessionid"=%s',[sessionid]],
                ['DELETE FROM "session" WHERE "id"=%s',[sessionid]]
            ],DBSETTING)
            print("  已刪除測試場次 %s 及其附屬資料"%sessionid)
        allsame=True
        for table in ["session","sessionplayer","notification"]:
            now=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
            same=now==baseline[table]
            allsame=allsame and same
            print("  %-14s %s → %s  %s"%(table,baseline[table],now,"一致" if same else "不一致 !!"))
        print()
        print("對帳：%s"%("全部回到基準" if allsame else "有差異 !!"))

    return 0


if __name__=="__main__":
    sys.exit(main())
