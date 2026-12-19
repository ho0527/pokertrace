# -*- coding: utf-8 -*-
"""
TASK-035 驗證：拿一手真實手牌的資料跑一次 normalizedwritesql()，把產生的 SQL
實際執行，比對正規化表的內容與 hand / handseating 是否一致，最後**清乾淨**。

會寫入資料庫，但只針對一筆手牌，且結束時把該筆的正規化列刪掉，回到原狀。
不動 hand / handseating / handbittingdata 任何一列。
"""

import os
import sys
import json

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

import django
# api.hand 匯入 rest_framework，會連帶要求 Django settings。這裡只是要拿
# normalizedwritesql 這個純函式，不啟服務，所以在缺 DJANGO_SECRET_KEY 時
# 補一把只存在於這個行程記憶體中的臨時值；不寫檔、不影響任何服務。
os.environ.setdefault("DJANGO_SECRET_KEY","tool-only-not-a-real-secret")
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
django.setup()

from function.sql import query,querytransaction
from api.initialize import SETTING
from api.hand import normalizedwritesql

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def pickhand():
    """挑一手「有完整公牌且有多個贏家」的，最能檢驗分配。找不到就退而求其次。"""
    result=rows("""
        SELECT h."id"
        FROM "hand" h
        WHERE h."deletetime" IS NULL AND h."boardcard" LIKE '%%river%%'
          AND (SELECT COUNT(*) FROM "handseating" s WHERE s."handid"=h."id" AND s."winnered"=true)>1
        ORDER BY h."id" DESC LIMIT 1
    """)
    if result:
        return result[0]["id"],"多贏家"
    result=rows("""SELECT "id" FROM "hand" WHERE "deletetime" IS NULL ORDER BY "id" DESC LIMIT 1""")
    return result[0]["id"],"一般"


def main():
    handid,kind=pickhand()
    print("測試對象：hand.id=%s（%s）"%(handid,kind))
    print()

    hand=rows("""SELECT "id","boardcard","totalpot" FROM "hand" WHERE "id"=%s""",[handid])[0]
    boardcard=json.loads(hand["boardcard"]) if hand["boardcard"] else {}
    totalpot=hand["totalpot"]
    print("hand.boardcard = %s"%json.dumps(boardcard,ensure_ascii=False))
    print("hand.totalpot  = %s"%totalpot)
    print()

    seats=rows("""SELECT "seatno","winnered","chipchange","endchip","chip" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" """,[handid])
    allocationlist=[]
    print("handseating 的贏家：")
    for s in seats:
        if s["winnered"]:
            # 與 persisthand 一致：分到的錢 = endchip - chip + chipchange
            amount=int((s["endchip"] or 0)-(s["chip"] or 0)+(s["chipchange"] or 0))
            allocationlist.append({"seatno": s["seatno"],"amount": amount})
            print("  seat %s  分得 %s"%(s["seatno"],amount))
    if not allocationlist:
        print("  （這手沒有贏家）")
    print()

    sqllist=normalizedwritesql(handid,boardcard,totalpot,allocationlist)
    print("normalizedwritesql 產生 %d 條 SQL："%len(sqllist))
    for item in sqllist:
        print("  "+" ".join(item[0].split())[:110])
    print()

    print("=== 實際執行 ===")
    result=querytransaction(DBNAME,sqllist,DBSETTING)
    if result is None:
        print("執行失敗（交易已回退）")
        return 1
    print("執行成功")
    print()

    print("=== 寫入結果 ===")
    print("communitycard：")
    for r in rows("""SELECT "runno","street","cards" FROM "communitycard" WHERE "handid"=%s ORDER BY "id" """,[handid]):
        print("  runno=%s  street=%-6s cards=%s"%(r["runno"],r["street"],r["cards"]))
    print("handpot：")
    potlist=rows("""SELECT "id","runno","potno","amount","ismain" FROM "handpot" WHERE "handid"=%s""",[handid])
    for r in potlist:
        print("  runno=%s potno=%s amount=%s ismain=%s"%(r["runno"],r["potno"],r["amount"],r["ismain"]))
    print("handpotallocation：")
    for r in rows("""SELECT a."seatno",a."amount",a."winnerplayerid" FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s ORDER BY a."seatno" """,[handid]):
        print("  seat=%s amount=%s winnerplayerid=%s"%(r["seatno"],r["amount"],r["winnerplayerid"]))
    print()

    print("=== 一致性比對 ===")
    ok=True
    boardcount=len([1 for k in ["flop","turn","river"] if (isinstance(boardcard.get(k),list) and boardcard.get(k)) or (not isinstance(boardcard.get(k),list) and boardcard.get(k))])
    actual=len(rows("""SELECT 1 FROM "communitycard" WHERE "handid"=%s""",[handid]))
    print("  公共牌街數  預期 %s / 實際 %s  %s"%(boardcount,actual,"一致" if boardcount==actual else "不一致 !!"))
    ok=ok and boardcount==actual
    potsum=sum([int(x["amount"]) for x in allocationlist])
    potrow=potlist[0]["amount"] if potlist else 0
    print("  獎池金額    hand.totalpot %s / handpot %s  %s"%(int(totalpot or 0),int(potrow),"一致" if int(totalpot or 0)==int(potrow) else "不一致 !!"))
    ok=ok and int(totalpot or 0)==int(potrow)
    alloccount=len(rows("""SELECT 1 FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s""",[handid]))
    print("  分配筆數    預期 %s / 實際 %s  %s"%(len(allocationlist),alloccount,"一致" if len(allocationlist)==alloccount else "不一致 !!"))
    ok=ok and len(allocationlist)==alloccount
    print("  分配總額    %s（獎池 %s）"%(potsum,int(potrow)))
    print()

    print("=== 冪等性：再執行一次應該不會變多 ===")
    querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,allocationlist),DBSETTING)
    again=len(rows("""SELECT 1 FROM "communitycard" WHERE "handid"=%s""",[handid]))
    againalloc=len(rows("""SELECT 1 FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s""",[handid]))
    print("  公共牌 %s（應維持 %s）  分配 %s（應維持 %s）  %s"%(again,actual,againalloc,alloccount,"一致" if again==actual and againalloc==alloccount else "不一致 !!"))
    ok=ok and again==actual and againalloc==alloccount
    print()

    print("=== 清理：把這次寫入的列刪掉，回到原狀 ===")
    querytransaction(DBNAME,[
        ['DELETE FROM "handpotallocation" WHERE "handpotid" IN (SELECT "id" FROM "handpot" WHERE "handid"=%s)',[handid]],
        ['DELETE FROM "handpot" WHERE "handid"=%s',[handid]],
        ['DELETE FROM "communitycard" WHERE "handid"=%s',[handid]]
    ],DBSETTING)
    for table in ["communitycard","handpot","handpotallocation"]:
        n=rows("""SELECT COUNT(*) AS n FROM "%s" """%table)[0]["n"]
        print("  %-20s %s 列"%(table,n))
    print()
    print("結果：%s"%("全部一致" if ok else "有不一致，見上方 !!"))
    return 0 if ok else 1


if __name__=="__main__":
    sys.exit(main())
