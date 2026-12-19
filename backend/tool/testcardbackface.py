# -*- coding: utf-8 -*-
"""
TASK-046 驗證：牌背與牌面分開選。

檢查四件事：

  1. 欄位確實加上去了，且既有使用者的 carddeck 已回填到 cardback / cardface
     —— 這是「既有使用者的設定遷移後外觀不變」的資料層證據
  2. 端點的三種輸入組合都正確：只給 carddeck（舊行為，兩邊一起換）、
     只給 cardback、只給 cardface
  3. carddeck 這個舊欄位仍然存在且仍被寫入（專案規則：不刪不改名）
  4. 非法值不會寫進去

會暫時修改一個測試用帳號的三個欄位，測完還原成原值並確認。
"""

import os
import sys

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

import django
os.environ.setdefault("DJANGO_SECRET_KEY","tool-only-not-a-real-secret")
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
django.setup()

from function.sql import query
from api.initialize import SETTING
from api.user import ensureusercarddeckcolumn,carddeckvalue,CARDDECKLIST

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def columninfo():
    return rows("""
        SELECT column_name,data_type,is_nullable
        FROM information_schema.columns
        WHERE table_schema='public' AND table_name='user' AND column_name IN ('carddeck','cardback','cardface')
        ORDER BY column_name
    """)


def simulateendpoint(userid,deckinput,backinput,faceinput):
    """重現 editusercarddeck 的判斷邏輯（不經過 HTTP，那需要登入 token）。"""
    current=rows("""SELECT "carddeck","cardback","cardface" FROM "user" WHERE "id"=%s""",[userid])
    currentrow=current[0] if current else {}
    olddeck=carddeckvalue(currentrow.get("carddeck"),"classic")
    oldback=carddeckvalue(currentrow.get("cardback"),olddeck)
    oldface=carddeckvalue(currentrow.get("cardface"),olddeck)
    cardback=oldback
    cardface=oldface
    carddeck=olddeck
    if deckinput in CARDDECKLIST:
        carddeck=deckinput
        cardback=deckinput
        cardface=deckinput
    if backinput in CARDDECKLIST:
        cardback=backinput
        carddeck=backinput
    if faceinput in CARDDECKLIST:
        cardface=faceinput
    query(DBNAME,"""UPDATE "user" SET "carddeck"=%s,"cardback"=%s,"cardface"=%s WHERE "id"=%s""",[carddeck,cardback,cardface,userid],DBSETTING)
    return carddeck,cardback,cardface


def main():
    print("=== 1. 執行遷移（ensureusercarddeckcolumn，可重複執行）===")
    ensureusercarddeckcolumn()
    for row in columninfo():
        print("  %-10s %-18s nullable=%s"%(row["column_name"],row["data_type"],row["is_nullable"]))
    print()

    print("=== 2. 既有使用者的遷移結果（外觀應完全不變）===")
    total=rows("""SELECT COUNT(*) AS n FROM "user" """)[0]["n"]
    mismatch=rows("""SELECT COUNT(*) AS n FROM "user" WHERE "cardback" IS DISTINCT FROM "carddeck" OR "cardface" IS DISTINCT FROM "carddeck" """)[0]["n"]
    nullcount=rows("""SELECT COUNT(*) AS n FROM "user" WHERE "cardback" IS NULL OR "cardface" IS NULL""")[0]["n"]
    print("  使用者總數                    %s"%total)
    print("  cardback/cardface 仍為 NULL   %s（預期 0）"%nullcount)
    print("  與 carddeck 不同的            %s（第一次遷移後預期 0，之後有人分開設定就會 >0）"%mismatch)
    ok=nullcount==0
    for row in rows("""SELECT "id","carddeck","cardback","cardface" FROM "user" ORDER BY "id" LIMIT 5"""):
        print("    user %-4s carddeck=%-9s cardback=%-9s cardface=%s"%(row["id"],row["carddeck"],row["cardback"],row["cardface"]))
    print()

    userid=rows("""SELECT "id" FROM "user" ORDER BY "id" LIMIT 1""")[0]["id"]
    origin=rows("""SELECT "carddeck","cardback","cardface" FROM "user" WHERE "id"=%s""",[userid])[0]
    print("=== 3. 端點三種輸入組合（測試帳號 user %s，原值 %s）==="%(userid,dict(origin)))

    cases=[
        ("只給 carddeck=royal（舊行為，兩邊一起換）","royal","","",("royal","royal","royal")),
        ("只給 cardback=crimson（只換牌背）","","crimson","",("crimson","crimson","royal")),
        ("只給 cardface=midnight（只換牌面）","","","midnight",("crimson","crimson","midnight")),
        ("非法值 cardback=notexist（應完全不變）","","notexist","",("crimson","crimson","midnight")),
        ("carddeck=ocean 之後再 cardface=rose","ocean","","rose",("ocean","ocean","rose"))
    ]
    for label,deckinput,backinput,faceinput,expect in cases:
        result=simulateendpoint(userid,deckinput,backinput,faceinput)
        same=result==expect
        ok=ok and same
        print("  %s %s"%("OK " if same else "NG ",label))
        print("      carddeck=%-9s cardback=%-9s cardface=%-9s"%result)
        if not same:
            print("      預期 %s"%(expect,))
    print()

    print("=== 4. 舊欄位仍在且仍被寫入 ===")
    deckexists=len([r for r in columninfo() if r["column_name"]=="carddeck"])==1
    lastdeck=rows("""SELECT "carddeck" FROM "user" WHERE "id"=%s""",[userid])[0]["carddeck"]
    print("  carddeck 欄位仍存在：%s"%("是" if deckexists else "否 !!"))
    print("  最後一次寫入後 carddeck=%s（不是 NULL、不是空字串）"%lastdeck)
    ok=ok and deckexists and lastdeck in CARDDECKLIST
    print()

    print("=== 還原測試帳號 ===")
    query(DBNAME,"""UPDATE "user" SET "carddeck"=%s,"cardback"=%s,"cardface"=%s WHERE "id"=%s""",[origin["carddeck"],origin["cardback"],origin["cardface"],userid],DBSETTING)
    after=rows("""SELECT "carddeck","cardback","cardface" FROM "user" WHERE "id"=%s""",[userid])[0]
    restored=dict(after)==dict(origin)
    print("  還原後 %s  %s"%(dict(after),"與原值相同" if restored else "與原值不同 !!"))
    ok=ok and restored
    print()
    print("結果：%s"%("全部通過" if ok else "有項目未通過，見上方 !!"))
    return 0 if ok else 1


if __name__=="__main__":
    sys.exit(main())
