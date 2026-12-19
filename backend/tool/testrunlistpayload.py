# -*- coding: utf-8 -*-
"""
TASK-038 端到端驗證：用前端 collectRunList() 會送出的那種 payload 形狀，
直接呼叫 persisthand 走過的那段轉換邏輯，確認 runlist -> 正規化表的結果正確。

不經過 HTTP（那需要登入 token 與整組合法的手牌資料），而是重現 persisthand
裡「把 runlist 的 winner / winnerprice 陣列換成 allocationlist」那段，
再交給同一支 normalizedwritesql() 產生 SQL 並實際執行、檢查、還原。

測試對象是既有的一手真實手牌，測完會還原成原本的單 board。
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
from api.hand import normalizedwritesql,boardlistread,intval

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def buildwriterunlist(data):
    """逐字重現 persisthand 裡的那段轉換，確保測的是同一套規則。"""
    writerunlist=[]
    if isinstance(data.get("runlist"),list) and len(data.get("runlist"))>0:
        for runitem in data.get("runlist"):
            runwinner=runitem.get("winner") or []
            runwinnerprice=runitem.get("winnerprice") or []
            runallocationlist=[]
            for seatno in range(len(runwinner)):
                runwinnered=True if runwinner[seatno]==True else False
                runamount=runwinnerprice[seatno] if seatno<len(runwinnerprice) and runwinnerprice[seatno] is not None and runwinnerprice[seatno] is not False else 0
                if runwinnered and intval(runamount,0)>0:
                    runallocationlist.append({"seatno": seatno,"amount": intval(runamount,0)})
            writerunlist.append({"board": runitem.get("board"),"amount": runitem.get("amount"),"allocationlist": runallocationlist})
    return writerunlist


def show(handid,title):
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    community=rows("""SELECT * FROM "communitycard" WHERE "handid"=%s ORDER BY "runno","id" """,[handid])
    pot=rows("""SELECT * FROM "handpot" WHERE "handid"=%s ORDER BY "runno","potno" """,[handid])
    allocation=rows("""SELECT a.*,p."runno" AS "runno" FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s ORDER BY p."runno",a."seatno" """,[handid])
    print(title)
    for item in boardlistread(hand,community,pot,allocation):
        board=item["board"]
        cards=list(board["flop"])
        if board["turn"]:
            cards.append(board["turn"])
        if board["river"]:
            cards.append(board["river"])
        winner=",".join(["seat%s 得 %s"%(a["seatno"],a["amount"]) for a in item["allocationlist"]]) or "（無）"
        print("  run %s  獎池 %-7s %-26s %s"%(item["runno"],item["amount"],"/".join(cards),winner))
    print()
    return boardlistread(hand,community,pot,allocation)


def main():
    result=rows("""
        SELECT h."id",h."totalpot" FROM "hand" h
        WHERE h."deletetime" IS NULL AND h."totalpot">0
          AND (SELECT COUNT(*) FROM "communitycard" c WHERE c."handid"=h."id")=3
        ORDER BY h."id" DESC LIMIT 1
    """)
    handid=result[0]["id"]
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    boardcard=json.loads(hand["boardcard"]) if hand["boardcard"] else {}
    totalpot=int(hand["totalpot"] or 0)
    seatlist=rows("""SELECT "seatno" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" LIMIT 2""",[handid])
    seata=seatlist[0]["seatno"]
    seatb=seatlist[1]["seatno"] if len(seatlist)>1 else seatlist[0]["seatno"]
    maxseat=9

    print("測試載體：hand.id=%s  底池 %s  座位 %s / %s"%(handid,totalpot,seata,seatb))
    print()

    # ── 前端 collectRunList() 會送出的形狀：每個 board 一筆，winner / winnerprice
    #    以座位號為索引，index 0 是 null（與既有 collectWinnerArray 一致）
    base=totalpot//2
    remain=totalpot-base*2
    sharelist=[base+1 if remain>0 else base,base]

    def seatarray(seat,amount):
        winner=[None]
        winnerprice=[None]
        for no in range(1,maxseat+1):
            winner.append(no==seat)
            winnerprice.append(amount if no==seat else 0)
        return winner,winnerprice

    winner1,price1=seatarray(seata,sharelist[0])
    winner2,price2=seatarray(seatb,sharelist[1])
    payload={
        "runlist": [
            {"board": {"flop": boardcard.get("flop"),"turn": boardcard.get("turn"),"river": boardcard.get("river")},"winner": winner1,"winnerprice": price1},
            {"board": {"flop": ["2c","7d","9h"],"turn": "Jh","river": "3s"},"winner": winner2,"winnerprice": price2}
        ]
    }
    print("前端送出的 runlist（節錄）：")
    print("  run1 board=%s  贏家 seat%s 分 %s"%(json.dumps(payload["runlist"][0]["board"],ensure_ascii=False),seata,sharelist[0]))
    print("  run2 board=%s  贏家 seat%s 分 %s"%(json.dumps(payload["runlist"][1]["board"],ensure_ascii=False),seatb,sharelist[1]))
    print()

    writerunlist=buildwriterunlist(payload)
    querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,[],writerunlist),DBSETTING)
    boardlist=show(handid,"=== 寫入結果 ===")

    print("=== 檢查 ===")
    ok=True
    ok=ok and len(boardlist)==2
    print("  board 數        %s（預期 2）"%len(boardlist))
    potsum=sum([item["amount"] for item in boardlist])
    print("  各 run 獎池總和 %s（預期 %s）%s"%(potsum,totalpot,"" if potsum==totalpot else "  不符 !!"))
    ok=ok and potsum==totalpot
    allocsum=sum([a["amount"] for item in boardlist for a in item["allocationlist"]])
    print("  各 run 分配總和 %s（預期 %s）%s"%(allocsum,totalpot,"" if allocsum==totalpot else "  不符 !!"))
    ok=ok and allocsum==totalpot
    run1seat=[a["seatno"] for a in boardlist[0]["allocationlist"]]
    run2seat=[a["seatno"] for a in boardlist[1]["allocationlist"]]
    print("  分頭贏          run1=%s run2=%s %s"%(run1seat,run2seat,"" if run1seat==[seata] and run2seat==[seatb] else "  不符 !!"))
    ok=ok and run1seat==[seata] and run2seat==[seatb]
    print()

    print("=== 還原成原本的單 board ===")
    allocationlist=[]
    for seat in rows("""SELECT "seatno","winnered","chip","chipchange","endchip" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL""",[handid]):
        if seat["winnered"]:
            amount=int((seat["endchip"] or 0)-(seat["chip"] or 0)+(seat["chipchange"] or 0))
            if amount>0:
                allocationlist.append({"seatno": seat["seatno"],"amount": amount})
    querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,allocationlist),DBSETTING)
    show(handid,"還原後：")
    print("結果：%s"%("全部一致" if ok else "有不一致，見上方 !!"))
    return 0 if ok else 1


if __name__=="__main__":
    sys.exit(main())
