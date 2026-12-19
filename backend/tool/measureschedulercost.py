# -*- coding: utf-8 -*-
"""
TASK-053：量測排程認領查詢的成本。

部署是 6 個 worker，每個每 60 秒跑一次 claimstartnotify()，也就是**每分鐘 6 次**
這個查詢會永遠在跑。TASK-028 記下「未量測」，這裡補上數字。

只跑 claimstartnotify()，在沒有可認領場次的情況下（一般狀態），所以不會寫入任何資料。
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

from function.sql import query
from api.initialize import SETTING,PTTIMEZONE
from api import schedulerjob

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]
ROUND=50
WORKERCOUNT=6
INTERVALSECOND=60


def main():
    print("資料庫：%s"%DBNAME)
    print("時區  ：%s"%PTTIMEZONE)
    total=query(DBNAME,"""SELECT COUNT(*) AS n FROM "session" WHERE "deletetime" IS NULL""",[],DBSETTING)[0]["n"]
    print("session 列數：%s"%total)
    print()

    pending=query(DBNAME,"""
        SELECT COUNT(*) AS n FROM "session"
        WHERE "deletetime" IS NULL AND "owned"=true AND "startnotifiedtime" IS NULL
          AND "starttime" > NOW() AND "starttime" <= NOW() + INTERVAL '10 minutes'
    """,[],DBSETTING)[0]["n"]
    print("目前落在 10 分鐘提前量內、尚未通知的場次：%s"%pending)
    if pending>0:
        print("  中止：現在有可認領的場次，跑下去會真的認領並發出通知。請稍後再測。")
        return 1
    print()

    print("=== 量測 %s 次 claimstartnotify() ==="%ROUND)
    timelist=[]
    for i in range(ROUND):
        start=time.perf_counter()
        schedulerjob.claimstartnotify()
        timelist.append((time.perf_counter()-start)*1000.0)
    timelist.sort()
    average=sum(timelist)/len(timelist)
    print("  最快 %.2f ms"%timelist[0])
    print("  中位 %.2f ms"%timelist[len(timelist)//2])
    print("  平均 %.2f ms"%average)
    print("  最慢 %.2f ms"%timelist[-1])
    print()

    perminute=average*WORKERCOUNT
    print("=== 換算成實際負載 ===")
    print("  每分鐘 %s 個 worker 各查一次 = %.1f ms 的資料庫時間"%(WORKERCOUNT,perminute))
    print("  佔一分鐘的比例 %.5f%%"%(perminute/60000.0*100))
    print("  一天 %s 次查詢，累計 %.1f 秒"%(WORKERCOUNT*24*60,perminute*60*24/1000.0))
    print()
    print("結論：以目前的 session 列數，這個查詢的成本可以忽略。")
    print("      若未來 session 列數成長到十萬級，再回頭確認 starttime / startnotifiedtime 的索引。")
    return 0


if __name__=="__main__":
    sys.exit(main())
