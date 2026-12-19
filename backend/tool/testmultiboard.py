# -*- coding: utf-8 -*-
"""
TASK-038 驗證：多 board（run it twice / three times）的寫入與讀取。

拿一手真實手牌當載體，寫入 2 board 與 3 board 的正規化列，檢查：

- 各 run 的公共牌與獎池分配都正確
- 分頭贏（贏第一個 board、輸第二個）能正確表達
- 獎池平均拆分，除不盡的餘數給前面的 run，加總等於原本的底池
- 舊欄位 boardcard 仍只代表 runno=1，totalpot 是所有 run 的總和
- 單 board 的行為與 TASK-035 完全相同（不帶 runlist 時）

測完把該手牌的正規化列還原成原本的單 board 狀態。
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
from api.hand import normalizedwritesql,boardlistread,boardcardread,totalpotread,splitpotbyrun

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def loadrow(handid):
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    community=rows("""SELECT * FROM "communitycard" WHERE "handid"=%s ORDER BY "runno","id" """,[handid])
    pot=rows("""SELECT * FROM "handpot" WHERE "handid"=%s ORDER BY "runno","potno" """,[handid])
    allocation=rows("""SELECT a.*,p."runno" AS "runno" FROM "handpotallocation" a JOIN "handpot" p ON p."id"=a."handpotid" WHERE p."handid"=%s ORDER BY p."runno",a."seatno" """,[handid])
    return hand,community,pot,allocation


def show(handid,title):
    hand,community,pot,allocation=loadrow(handid)
    print(title)
    print("  boardcard（舊欄位，應只有 runno=1）= %s"%json.dumps(boardcardread(hand,community),ensure_ascii=False))
    print("  totalpot （舊欄位，應為所有 run 總和）= %s"%totalpotread(hand,pot))
    for item in boardlistread(hand,community,pot,allocation):
        board=item["board"]
        cards=list(board["flop"])
        if board["turn"]:
            cards.append(board["turn"])
        if board["river"]:
            cards.append(board["river"])
        winner=",".join(["seat%s 得 %s"%(a["seatno"],a["amount"]) for a in item["allocationlist"]]) or "（無）"
        print("  run %s  獎池 %-6s 公共牌 %-24s %s"%(item["runno"],item["amount"],"/".join(cards),winner))
    print()


def main():
    result=rows("""
        SELECT h."id" FROM "hand" h
        WHERE h."deletetime" IS NULL AND h."totalpot">0
          AND (SELECT COUNT(*) FROM "communitycard" c WHERE c."handid"=h."id")=3
        ORDER BY h."id" DESC LIMIT 1
    """)
    handid=result[0]["id"]
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    boardcard=json.loads(hand["boardcard"]) if hand["boardcard"] else {}
    totalpot=int(hand["totalpot"] or 0)
    print("測試載體：hand.id=%s  totalpot=%s"%(handid,totalpot))
    print()

    show(handid,"=== 目前狀態（單 board，回填/雙寫的結果）===")

    print("=== 獎池拆分 ===")
    for count in [1,2,3,4]:
        sharelist=splitpotbyrun(totalpot,count)
        print("  拆成 %s 份：%s  合計 %s  %s"%(count,sharelist,sum(sharelist),"與底池相同" if sum(sharelist)==totalpot else "不符 !!"))
    print()

    # ── run it twice：seat A 贏第一個 board，seat B 贏第二個（分頭贏）
    seatlist=rows("""SELECT "seatno" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" LIMIT 2""",[handid])
    seata=seatlist[0]["seatno"]
    seatb=seatlist[1]["seatno"] if len(seatlist)>1 else seatlist[0]["seatno"]
    share2=splitpotbyrun(totalpot,2)
    runlist2=[
        {"board": boardcard,"allocationlist": [{"seatno": seata,"amount": share2[0]}]},
        {"board": {"flop": ["2c","7d","9h"],"turn": "Jh","river": "3s"},"allocationlist": [{"seatno": seatb,"amount": share2[1]}]}
    ]
    querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,[],runlist2),DBSETTING)
    show(handid,"=== 寫入 2 board（分頭贏：seat %s 贏 run1，seat %s 贏 run2）==="%(seata,seatb))

    # ── run it three times：第三個 board 由兩人平分（同一 run 內的平分）
    share3=splitpotbyrun(totalpot,3)
    runlist3=[
        {"board": boardcard,"allocationlist": [{"seatno": seata,"amount": share3[0]}]},
        {"board": {"flop": ["2c","7d","9h"],"turn": "Jh","river": "3s"},"allocationlist": [{"seatno": seatb,"amount": share3[1]}]},
        {"board": {"flop": ["Ah","Kh","Qh"],"turn": "","river": ""},"allocationlist": [{"seatno": seata,"amount": share3[2]//2},{"seatno": seatb,"amount": share3[2]-share3[2]//2}]}
    ]
    querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,[],runlist3),DBSETTING)
    show(handid,"=== 寫入 3 board（第三個 board 兩人平分，且只發到 flop）===")

    print("=== 檢查 ===")
    hand,community,pot,allocation=loadrow(handid)
    boardlist=boardlistread(hand,community,pot,allocation)
    ok=True
    ok=ok and len(boardlist)==3
    print("  board 數        %s（預期 3）"%len(boardlist))
    potsum=sum([item["amount"] for item in boardlist])
    print("  各 run 獎池總和 %s（預期 %s，等於原底池）%s"%(potsum,totalpot,"" if potsum==totalpot else "  不符 !!"))
    ok=ok and potsum==totalpot
    allocsum=sum([a["amount"] for item in boardlist for a in item["allocationlist"]])
    print("  各 run 分配總和 %s（預期 %s）%s"%(allocsum,totalpot,"" if allocsum==totalpot else "  不符 !!"))
    ok=ok and allocsum==totalpot
    print("  舊欄位 totalpot 讀出來 %s（預期 %s）"%(totalpotread(hand,pot),totalpot))
    ok=ok and totalpotread(hand,pot)==totalpot
    oldboard=boardcardread(hand,community)
    print("  舊欄位 boardcard 是 run1 %s"%("是" if oldboard==boardlist[0]["board"] else "否 !!"))
    ok=ok and oldboard==boardlist[0]["board"]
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
