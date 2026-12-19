# -*- coding: utf-8 -*-
"""
TASK-039 驗證：把 hand.boardcard / hand.totalpot 清成 NULL 之後，讀取路徑還對不對。

這是「停寫舊欄位」真正要回答的問題——不是「有沒有人寫」，而是**有沒有人還在讀**。
所以直接把舊欄位清掉，再用正式的讀取函式讀一次，比對清掉之前的結果。

測試對象刻意涵蓋兩種：
  1. 有公共牌的手牌（正規化表有列，應完全不受影響）
  2. 翻牌前就結束的手牌（正規化表 0 列，只能走回退——這種最可能出問題）

**會暫時修改資料**，但每一筆測完立刻還原，並在最後再查一次確認已還原。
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

from function.sql import query,querytransaction
from api.initialize import SETTING
from api.hand import boardcardread,totalpotread,boardlistread

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def readhand(handid):
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    community=rows("""SELECT * FROM "communitycard" WHERE "handid"=%s ORDER BY "runno","id" """,[handid])
    pot=rows("""SELECT * FROM "handpot" WHERE "handid"=%s ORDER BY "runno","potno" """,[handid])
    allocation=rows("""SELECT a.*,p."runno" AS "runno" FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s ORDER BY p."runno",a."seatno" """,[handid])
    return {
        "boardcard": boardcardread(hand,community),
        "totalpot": totalpotread(hand,pot),
        "boardlist": boardlistread(hand,community,pot,allocation)
    }


def check(handid,label):
    origin=rows("""SELECT "boardcard","totalpot" FROM "hand" WHERE "id"=%s""",[handid])[0]
    before=readhand(handid)

    querytransaction(DBNAME,[['UPDATE "hand" SET "boardcard"=NULL,"totalpot"=NULL WHERE "id"=%s',[handid]]],DBSETTING)
    after=readhand(handid)

    querytransaction(DBNAME,[['UPDATE "hand" SET "boardcard"=%s,"totalpot"=%s WHERE "id"=%s',[origin["boardcard"],origin["totalpot"],handid]]],DBSETTING)
    restored=rows("""SELECT "boardcard","totalpot" FROM "hand" WHERE "id"=%s""",[handid])[0]

    same=json.dumps(before,ensure_ascii=False,sort_keys=True)==json.dumps(after,ensure_ascii=False,sort_keys=True)
    print("  %s hand %-5s（%s）"%("OK " if same else "NG ",handid,label))
    print("      清掉前 board=%s totalpot=%s"%(json.dumps(before["boardcard"],ensure_ascii=False),before["totalpot"]))
    print("      清掉後 board=%s totalpot=%s"%(json.dumps(after["boardcard"],ensure_ascii=False),after["totalpot"]))
    restoredok=str(restored["boardcard"])==str(origin["boardcard"]) and str(restored["totalpot"])==str(origin["totalpot"])
    if not restoredok:
        print("      !! 還原失敗，請手動檢查 hand %s"%handid)
    return same,restoredok


def main():
    print("=== 把舊欄位清成 NULL，看讀取結果會不會變 ===")
    print()
    ok=True
    restoreok=True

    print("有公共牌的手牌（正規化表有列）")
    for row in rows("""
        SELECT h."id" FROM "hand" h
        WHERE h."deletetime" IS NULL
          AND (SELECT COUNT(*) FROM "communitycard" c WHERE c."handid"=h."id")>0
        ORDER BY h."id" DESC LIMIT 3
    """):
        same,restored=check(row["id"],"有公共牌")
        ok=ok and same
        restoreok=restoreok and restored
    print()

    print("翻牌前結束的手牌（正規化表 0 列，只能走回退）")
    for row in rows("""
        SELECT h."id" FROM "hand" h
        WHERE h."deletetime" IS NULL
          AND (SELECT COUNT(*) FROM "communitycard" c WHERE c."handid"=h."id")=0
        ORDER BY h."id" DESC LIMIT 3
    """):
        same,restored=check(row["id"],"翻牌前結束")
        ok=ok and same
        restoreok=restoreok and restored
    print()

    print("=== 確認全部已還原 ===")
    nullcount=rows("""SELECT COUNT(*) AS n FROM "hand" WHERE "boardcard" IS NULL OR "totalpot" IS NULL""")[0]["n"]
    print("  boardcard 或 totalpot 為 NULL 的手牌：%s（應為 0）"%nullcount)
    print()
    print("結果：讀取結果%s；還原%s"%("完全相同" if ok else "有變化 !!","正常" if (restoreok and nullcount==0) else "有問題 !!"))
    return 0 if (ok and restoreok and nullcount==0) else 1


if __name__=="__main__":
    sys.exit(main())
