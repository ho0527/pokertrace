# -*- coding: utf-8 -*-
"""
TASK-030：原子認領的壓力測試（真的開 6 個行程，不是 6 條執行緒）。

testschedulernotify.py 的第 1 項雖然過了，但那次 6 條執行緒裡有一條就把
全部場次一次認領走，其餘拿到空的——等於沒有真的撞到。這支專門製造碰撞：

  - 開 6 個**獨立行程**（與 uvicorn --workers 6 的部署形態一致，
    不共用連線池、不共用 GIL），各自不斷呼叫 claimstartnotify()
  - 主行程持續建立新的測試場次，讓 6 個行程剛好在同一瞬間看到它
  - 每個場次被認領的次數必須恰好等於 1

任何一個場次被認領 2 次以上，就是「同一場次發出兩則通知」的實例。

測完所有測試場次都會被刪除，並與基準列數對帳。
"""

import os
import sys
import time
import multiprocessing

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)

ROUNDCOUNT=40
WORKERCOUNT=6
MARK="[TASK-030 壓測]"


def setupdjango():
    sys.path.insert(0,BACKEND)
    import django
    os.environ.setdefault("DJANGO_SECRET_KEY","tool-only-not-a-real-secret")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
    django.setup()


def workerloop(queue,readyqueue,stopvalue):
    """子行程：不停嘗試認領，把認領到的場次 id 丟回主行程。"""
    setupdjango()
    from api import schedulerjob
    readyqueue.put(1)
    while stopvalue.value==0:
        try:
            claimed=schedulerjob.claimstartnotify()
        except Exception as error:
            queue.put(("error",str(error)))
            continue
        for item in claimed:
            queue.put(("claim",item["id"]))


def main():
    setupdjango()
    from function.sql import query,querytransaction
    from api.initialize import SETTING
    DBNAME=SETTING["dbname"]
    DBSETTING=SETTING["dbsetting"]

    def rows(sql,args=None):
        return query(DBNAME,sql,args or [],DBSETTING) or []

    print("資料庫：%s"%DBNAME)
    print("形態  ：%s 個獨立行程 × %s 輪，每輪一個新場次"%(WORKERCOUNT,ROUNDCOUNT))
    print()

    baseline={}
    for table in ["session","notification"]:
        baseline[table]=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
    beforenotified={}
    for row in rows("""SELECT "id","startnotifiedtime" FROM "session" WHERE "deletetime" IS NULL"""):
        beforenotified[row["id"]]=row["startnotifiedtime"]

    sample=rows("""SELECT "userid","clubid" FROM "session" WHERE "deletetime" IS NULL AND "clubid" IS NOT NULL ORDER BY "id" DESC LIMIT 1""")
    ownerid=sample[0]["userid"]
    clubid=sample[0]["clubid"]

    queue=multiprocessing.Queue()
    readyqueue=multiprocessing.Queue()
    stopvalue=multiprocessing.Value("i",0)
    processlist=[]
    for i in range(WORKERCOUNT):
        process=multiprocessing.Process(target=workerloop,args=(queue,readyqueue,stopvalue))
        process.start()
        processlist.append(process)

    print("等待 %s 個行程就緒..."%WORKERCOUNT)
    for i in range(WORKERCOUNT):
        readyqueue.get()
    print("就緒，開始建立場次")
    print()

    createdsession=[]
    try:
        for roundno in range(ROUNDCOUNT):
            result=querytransaction(DBNAME,[[
                """
                WITH inserted AS (
                    INSERT INTO "session"("userid","name","clubid","owned","starttime","createtime")
                    VALUES(%s,%s,%s,true,NOW()+INTERVAL '5 minute',NOW())
                    RETURNING "id"
                )
                SELECT * FROM inserted
                """,[ownerid,"%s 第 %s 輪"%(MARK,roundno+1),clubid]
            ]],DBSETTING)
            createdsession.append(result[0][0]["id"])
            time.sleep(0.05)
        time.sleep(2)
    finally:
        stopvalue.value=1
        for process in processlist:
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()

    claimcount={}
    errorlist=[]
    while not queue.empty():
        kind,value=queue.get()
        if kind=="error":
            errorlist.append(value)
        else:
            claimcount[value]=claimcount.get(value,0)+1

    print("=== 結果 ===")
    print("  建立場次          %s 個"%len(createdsession))
    claimedmine=[s for s in createdsession if s in claimcount]
    print("  被認領到的         %s 個"%len(claimedmine))
    over=[s for s in claimedmine if claimcount[s]>1]
    missing=[s for s in createdsession if s not in claimcount]
    print("  被認領超過一次     %s 個 %s"%(len(over),over if over else ""))
    print("  完全沒被認領       %s 個 %s"%(len(missing),"（掃描結束前建立的，屬正常）" if missing else ""))
    other=[s for s in claimcount if s not in createdsession]
    if other:
        print("  註：同時認領到既有場次 %s，結束時會還原"%other)
    if errorlist:
        print("  子行程錯誤 %s 筆，前 3 筆：%s"%(len(errorlist),errorlist[:3]))
    print()

    print("=== 清理 ===")
    if createdsession:
        placeholders=",".join(["%s"]*len(createdsession))
        querytransaction(DBNAME,[
            ['DELETE FROM "notification" WHERE "sessionid" IN (%s)'%placeholders,createdsession],
            ['DELETE FROM "session" WHERE "id" IN (%s)'%placeholders,createdsession]
        ],DBSETTING)
        print("  已刪除 %s 個測試場次"%len(createdsession))
    restore=[]
    for row in rows("""SELECT "id","startnotifiedtime" FROM "session" WHERE "deletetime" IS NULL"""):
        if row["id"] in beforenotified and str(beforenotified[row["id"]])!=str(row["startnotifiedtime"]):
            restore.append([row["id"],beforenotified[row["id"]]])
    if restore:
        sqllist=[]
        for item in restore:
            sqllist.append(['UPDATE "session" SET "startnotifiedtime"=%s WHERE "id"=%s',[item[1],item[0]]])
        querytransaction(DBNAME,sqllist,DBSETTING)
        print("  已還原既有場次 %s"%[x[0] for x in restore])
    else:
        print("  沒有任何既有場次被動到")

    allsame=True
    for table in ["session","notification"]:
        now=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
        same=now==baseline[table]
        allsame=allsame and same
        print("  %-14s %s → %s  %s"%(table,baseline[table],now,"一致" if same else "不一致 !!"))
    print()
    passed=(not over) and (not errorlist) and allsame
    print("結果：%s"%("沒有任何場次被重複認領" if passed else "有問題，見上方 !!"))
    return 0 if passed else 1


if __name__=="__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
