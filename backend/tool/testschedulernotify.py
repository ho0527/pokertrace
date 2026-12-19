# -*- coding: utf-8 -*-
"""
TASK-030：排程通知的實測。

卡片列的五個必驗項目，這裡逐項用真的 PostgreSQL 跑：

  1. 多 worker 同時跑排程時，同一場次只發出一則通知
  2. 服務重啟後不會重發已通知過的場次
  3. 服務停機期間錯過的場次不補發
  4. 同時是報名者與聘用人員的帳號只收到一則
  5. 排程失敗時不影響 web 請求處理

## 會動到資料

會建立自己的測試場次（名稱以 "[TASK-030 測試]" 開頭）與少量報名 / 聘用列，
測完全部依 id 硬刪除並確認回到基準值。**不會**修改任何既有場次；
若測試過程中意外認領到既有場次（starttime 剛好落在 10 分鐘內），
結束時會把它的 startnotifiedtime 還原成原值，並在報告中明講。

執行前請先備份：

    call .\\localenv.cmd && python tool\\dumpdatabase.py 檔名.dump
"""

import os
import sys
import threading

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
MARK="[TASK-030 測試]"
WORKERCOUNT=6


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def createsession(name,minuteoffset,ownerid,clubid):
    """建立一個測試場次。minuteoffset 是相對現在的分鐘數，負數代表已經開始。"""
    result=querytransaction(DBNAME,[[
        """
        WITH inserted AS (
            INSERT INTO "session"("userid","name","clubid","owned","starttime","createtime")
            VALUES(%s,%s,%s,true,NOW()+(%s*INTERVAL '1 minute'),NOW())
            RETURNING "id"
        )
        SELECT * FROM inserted
        """,[ownerid,name,clubid,minuteoffset]
    ]],DBSETTING)
    return result[0][0]["id"]


def main():
    print("資料庫：%s"%DBNAME)
    print()

    sample=rows("""SELECT "userid","clubid" FROM "session" WHERE "deletetime" IS NULL AND "clubid" IS NOT NULL ORDER BY "id" DESC LIMIT 1""")
    ownerid=sample[0]["userid"]
    clubid=sample[0]["clubid"]

    baseline={}
    for table in ["session","sessionplayer","sessionstaff","userstaff","notification"]:
        baseline[table]=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
    print("基準列數：%s"%baseline)

    # 先記下所有既有場次的 startnotifiedtime，結束時比對有沒有被我們動到
    beforenotified={}
    for row in rows("""SELECT "id","startnotifiedtime" FROM "session" WHERE "deletetime" IS NULL"""):
        beforenotified[row["id"]]=row["startnotifiedtime"]

    createdsession=[]
    ok=True
    try:
        # ── 測試 1：多 worker 同時認領
        print()
        print("=== 1. %s 個 worker 同時認領，同一場次只能被認領一次 ==="%WORKERCOUNT)
        targetlist=[]
        for i in range(3):
            sid=createsession("%s 併發 %s"%(MARK,i+1),5,ownerid,clubid)
            targetlist.append(sid)
            createdsession.append(sid)
        print("  建立測試場次：%s（starttime = 現在 +5 分鐘，落在 10 分鐘提前量內）"%targetlist)

        claimresult=[]
        resultlock=threading.Lock()
        barrier=threading.Barrier(WORKERCOUNT)

        def worker():
            # barrier 讓 6 個執行緒盡可能在同一瞬間送出 UPDATE
            barrier.wait()
            claimed=schedulerjob.claimstartnotify()
            with resultlock:
                claimresult.append([item["id"] for item in claimed])

        threadlist=[]
        for i in range(WORKERCOUNT):
            thread=threading.Thread(target=worker)
            threadlist.append(thread)
            thread.start()
        for thread in threadlist:
            thread.join()

        allclaimed=[]
        for item in claimresult:
            allclaimed=allclaimed+item
        print("  各 worker 認領到的場次：%s"%claimresult)
        mine=[x for x in allclaimed if x in targetlist]
        others=[x for x in allclaimed if x not in targetlist]
        duplicate=len(mine)!=len(set(mine))
        print("  測試場次被認領 %s 次，去重後 %s 個  %s"%(len(mine),len(set(mine)),"重複認領 !!" if duplicate else "沒有重複"))
        print("  每個測試場次都被認領到：%s"%("是" if set(mine)==set(targetlist) else "否 !!"))
        ok=ok and not duplicate and set(mine)==set(targetlist)
        if others:
            print("  註：同時認領到既有場次 %s（starttime 剛好在 10 分鐘內），結束時會還原"%others)

        # ── 測試 2：重啟後不重發
        print()
        print("=== 2. 再跑一次（等同服務重啟後再掃）不應該再認領到同一批 ===")
        again=schedulerjob.claimstartnotify()
        againid=[item["id"] for item in again]
        repeat=[x for x in againid if x in targetlist]
        print("  第二次認領到：%s"%againid)
        print("  其中屬於測試場次的：%s（預期 []）%s"%(repeat,"" if not repeat else "  !!"))
        ok=ok and not repeat

        # ── 測試 3：不補發
        print()
        print("=== 3. 已經開始的場次不補發 ===")
        pastid=createsession("%s 已開始"%MARK,-5,ownerid,clubid)
        createdsession.append(pastid)
        pastclaim=[item["id"] for item in schedulerjob.claimstartnotify()]
        print("  建立 starttime = 現在 -5 分鐘的場次 %s"%pastid)
        print("  認領結果：%s（不應包含 %s）%s"%(pastclaim,pastid,"" if pastid not in pastclaim else "  !!"))
        ok=ok and pastid not in pastclaim
        stillnull=rows("""SELECT "startnotifiedtime" FROM "session" WHERE "id"=%s""",[pastid])[0]["startnotifiedtime"]
        print("  該場次 startnotifiedtime 仍為 NULL：%s"%("是" if stillnull is None else "否 !!"))
        ok=ok and stillnull is None

        # ── 測試 4：同一人身兼多重身分只收一則
        print()
        print("=== 4. 同時是報名者與聘用人員（且在兩張聘用表都有）只算一個收件人 ===")
        dupsession=createsession("%s 去重"%MARK,5,ownerid,clubid)
        createdsession.append(dupsession)
        userlist=rows("""SELECT "id" FROM "user" WHERE "deletetime" IS NULL ORDER BY "id" LIMIT 3""")
        useridlist=[r["id"] for r in userlist]
        target=useridlist[0]
        sqllist=[]
        # 同一個人：報名者 + 單場聘用 + 全域聘用（三種身分同時成立）
        sqllist.append(['INSERT INTO "sessionplayer"("sessionid","userid","status","createtime")VALUES(%s,%s,%s,NOW())',[dupsession,target,"confirmed"]])
        sqllist.append(['INSERT INTO "sessionstaff"("sessionid","staffuserid","role","status","createtime")VALUES(%s,%s,%s,%s,NOW())',[dupsession,target,"dealer","active"]])
        sqllist.append(['INSERT INTO "userstaff"("userid","staffuserid","role","status","createtime")VALUES(%s,%s,%s,%s,NOW())',[ownerid,target,"floor","active"]])
        # 另一個人只是報名者，確認不是「全部都被去重成一個」
        if len(useridlist)>1:
            sqllist.append(['INSERT INTO "sessionplayer"("sessionid","userid","status","createtime")VALUES(%s,%s,%s,NOW())',[dupsession,useridlist[1],"advanced"]])
        querytransaction(DBNAME,sqllist,DBSETTING)

        recipient=schedulerjob.startnotifyrecipient(dupsession,ownerid)
        expect=set([target])
        if len(useridlist)>1:
            expect.add(useridlist[1])
        # 擁有者若本身就有全域聘用關係也可能出現，這裡只檢查「不重複」與「該有的都在」
        print("  user %s 同時是報名者 / 單場聘用 / 全域聘用"%target)
        print("  收件清單：%s"%recipient)
        print("  有重複：%s"%("是 !!" if len(recipient)!=len(set(recipient)) else "否"))
        print("  該收到的都在：%s"%("是" if expect.issubset(set(recipient)) else "否 !!"))
        ok=ok and len(recipient)==len(set(recipient)) and expect.issubset(set(recipient))

        # ── 測試 5：實際發出通知並檢查列數
        print()
        print("=== 5. 實際發出通知（檢查 notification 真的寫進去、且一人一則）===")
        before=rows("""SELECT COUNT(*) AS n FROM "notification" WHERE "sessionid"=%s""",[dupsession])[0]["n"]
        sent=schedulerjob.notifysessionstart({"id": dupsession,"userid": ownerid,"name": "%s 去重"%MARK})
        after=rows("""SELECT "userid",COUNT(*) AS n FROM "notification" WHERE "sessionid"=%s GROUP BY "userid" ORDER BY "userid" """,[dupsession])
        print("  notifysessionstart 回報寄出 %s 則（發送前該場次已有 %s 則）"%(sent,before))
        for row in after:
            print("    user %s → %s 則 %s"%(row["userid"],row["n"],"" if row["n"]==1 else "  重複 !!"))
        duplicated=[row for row in after if row["n"]!=1]
        print("  每人恰好一則：%s"%("是" if not duplicated else "否 !!"))
        ok=ok and not duplicated and len(after)==sent
        typerow=rows("""SELECT DISTINCT "type" FROM "notification" WHERE "sessionid"=%s""",[dupsession])
        print("  通知型別：%s（前端要能認得 sessionstart）"%[r["type"] for r in typerow])
        ok=ok and [r["type"] for r in typerow]==["sessionstart"]

        # ── 測試 6：排程失敗不會冒泡
        print()
        print("=== 6. 通知失敗時排程不拋例外（不會影響同行程的 web 請求）===")
        failsession=createsession("%s 失敗隔離"%MARK,5,ownerid,clubid)
        createdsession.append(failsession)
        # TASK-054 起 notifysessionstart 走的是 notifyeventbatch，所以要換掉的是它。
        # （原本換 notifyevent 的版本在改成批次之後就不會再被呼叫，等於測不到東西。）
        originalnotify=schedulerjob.notifyeventbatch

        def brokennotify(*args,**kwargs):
            raise RuntimeError("測試用的假故障")

        schedulerjob.notifyeventbatch=brokennotify
        raised=False
        try:
            schedulerjob.runstartnotify()
        except Exception as error:
            raised=True
            print("  runstartnotify 竟然拋出例外：%s  !!"%error)
        schedulerjob.notifyeventbatch=originalnotify
        print("  runstartnotify 沒有拋出例外：%s"%("是" if not raised else "否 !!"))
        ok=ok and not raised
        # 失敗的場次已被認領（startnotifiedtime 已寫），照設計不會重試
        failnotified=rows("""SELECT "startnotifiedtime" FROM "session" WHERE "id"=%s""",[failsession])[0]["startnotifiedtime"]
        print("  失敗的場次仍被標記為已通知（設計上寧可漏一則也不重複）：%s"%("是" if failnotified is not None else "否"))

    finally:
        # ── 清理
        print()
        print("=== 清理 ===")
        if createdsession:
            placeholders=",".join(["%s"]*len(createdsession))
            querytransaction(DBNAME,[
                ['DELETE FROM "notification" WHERE "sessionid" IN (%s)'%placeholders,createdsession],
                ['DELETE FROM "sessionplayer" WHERE "sessionid" IN (%s)'%placeholders,createdsession],
                ['DELETE FROM "sessionstaff" WHERE "sessionid" IN (%s)'%placeholders,createdsession],
                ['DELETE FROM "userstaff" WHERE "userid"=%s AND "role"=%s AND "status"=%s',[ownerid,"floor","active"]],
                ['DELETE FROM "session" WHERE "id" IN (%s)'%placeholders,createdsession]
            ],DBSETTING)
            print("  已刪除測試場次 %s 及其附屬資料"%createdsession)

        # 既有場次的 startnotifiedtime 還原
        restore=[]
        for row in rows("""SELECT "id","startnotifiedtime" FROM "session" WHERE "deletetime" IS NULL"""):
            if row["id"] in beforenotified and str(beforenotified[row["id"]])!=str(row["startnotifiedtime"]):
                restore.append([row["id"],beforenotified[row["id"]]])
        if restore:
            sqllist=[]
            for item in restore:
                sqllist.append(['UPDATE "session" SET "startnotifiedtime"=%s WHERE "id"=%s',[item[1],item[0]]])
            querytransaction(DBNAME,sqllist,DBSETTING)
            print("  已還原既有場次的 startnotifiedtime：%s"%[x[0] for x in restore])
        else:
            print("  沒有任何既有場次被動到")

        print()
        print("=== 對帳（應與基準完全相同）===")
        allsame=True
        for table in ["session","sessionplayer","sessionstaff","userstaff","notification"]:
            now=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
            same=now==baseline[table]
            allsame=allsame and same
            print("  %-14s %s → %s  %s"%(table,baseline[table],now,"一致" if same else "不一致 !!"))
        print()
        print("結果：%s"%("全部通過" if (ok and allsame) else "有項目未通過，見上方 !!"))

    return 0


if __name__=="__main__":
    sys.exit(main())
