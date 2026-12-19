# -*- coding: utf-8 -*-
"""
TASK-049 驗證：hand.gametype 的正規化。

檢查三件事：

  1. normalizehandgametype() 對各種輸入的結果
  2. 既有 527 手經過讀取端正規化後，還有沒有非法代碼流到前端
  3. 正規化後的代碼與該手實際底牌張數是否相符
     （奧馬哈家族應該 4~5 張、其餘 2 張；不符就代表分支還是在猜）

全部唯讀，不修改任何資料。
"""

import os
import sys
import json

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

import django
os.environ.setdefault("DJANGO_SECRET_KEY","tool-only-not-a-real-secret")
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
django.setup()

from function.sql import query
from api.initialize import SETTING
from api.hand import normalizehandgametype,HANDGAMECODELIST,equityomahaed,equityholecount

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def main():
    print("=== 1. normalizehandgametype() 各種輸入 ===")
    cases=[
        ("OM","OM","合法代碼原樣保留"),
        ("om","OM","小寫會轉大寫"),
        (" HE ","HE","前後空白會去掉"),
        ("tournament","HE","場次類型 → 德州（實測那 50 手就是 2 張底牌）"),
        ("holdem","HE","舊的預設字面值也不是合法代碼"),
        ("","HE","空值"),
        (None,"HE","None"),
        ("SD","SD","短牌"),
        ("O8","O8","hi-lo（equity 端點用，前端尚未註冊）"),
        ("XX","HE","認不得的代碼")
    ]
    ok=True
    for value,expect,note in cases:
        result=normalizehandgametype(value)
        same=result==expect
        ok=ok and same
        print("  %s %-14r → %-4s  %s"%("OK " if same else "NG ",value,result,note))
    print()

    print("=== 2. 既有資料經過正規化後的分布 ===")
    before={}
    after={}
    for row in rows("""SELECT "gametype",COUNT(*) AS n FROM "hand" WHERE "deletetime" IS NULL GROUP BY "gametype" """):
        before[row["gametype"]]=row["n"]
        code=normalizehandgametype(row["gametype"])
        after[code]=after.get(code,0)+row["n"]
    print("  正規化前：%s"%before)
    print("  正規化後：%s"%after)
    illegal=[k for k in after if k not in HANDGAMECODELIST]
    print("  正規化後仍有非法代碼：%s"%(illegal or "無"))
    ok=ok and not illegal
    print()

    print("=== 3. 代碼與實際底牌張數是否相符 ===")
    seatrows=rows("""
        SELECT h."gametype",s."handcard"
        FROM "handseating" s JOIN "hand" h ON h."id"=s."handid"
        WHERE s."deletetime" IS NULL AND h."deletetime" IS NULL
          AND s."handcard" IS NOT NULL AND s."handcard"<>'null'
    """)
    mismatch=0
    total=0
    detail={}
    for row in seatrows:
        try:
            data=json.loads(row["handcard"]) or {}
        except Exception:
            continue
        count=len([k for k in data if str(k).startswith("card") and data[k]])
        if count<1:
            continue
        total=total+1
        code=normalizehandgametype(row["gametype"])
        expect=equityholecount(code)
        key=(row["gametype"],code,count,expect)
        detail[key]=detail.get(key,0)+1
        # 奧馬哈家族允許 4~5 張，其餘應為 2 張
        good=(count==expect)
        if equityomahaed(code) and count in (4,5):
            good=True
        if not good:
            mismatch=mismatch+1
    for key in sorted(detail,key=lambda x:str(x)):
        raw,code,count,expect=key
        flag=""
        if not (count==expect or (equityomahaed(code) and count in (4,5))):
            flag="  不相符 !!"
        print("  原值 %-12s → %-3s  實際底牌 %s 張（該代碼預期 %s 張）  %s 筆%s"%(raw,code,count,expect,detail[key],flag))
    print()
    print("  檢查座位數 %s，代碼與底牌張數不符 %s"%(total,mismatch))
    ok=ok and mismatch==0
    print()
    print("結果：%s"%("全部一致" if ok else "有不一致，見上方 !!"))
    return 0 if ok else 1


if __name__=="__main__":
    sys.exit(main())
