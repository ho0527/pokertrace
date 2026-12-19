# -*- coding: utf-8 -*-
"""
把一手既有的真實手牌暫時改成「多 board」，讓校對時可以直接在畫面上看到效果。

背景：多 board（TASK-034~039）的資料層與畫面都做完了，但**資料庫裡一手多 board 都沒有**，
所以校對清單第 0-1 節的每一項都無從看起。這支工具就是為了解決那個門檻。

做法刻意保守：
  - **不新增手牌**，只在既有的一手上多寫一組 runno=2 的公共牌與獎池分配
  - 不動 hand / handseating / handbittingdata 任何一列
  - 撤銷時依 handseating 的實際贏家還原成單一 board，回到原狀

用法：

    cd backend
    call .\\localenv.cmd && python tool\\makedemohand.py            # 只看會挑哪一手，不寫入
    call .\\localenv.cmd && python tool\\makedemohand.py --apply    # 實際寫入
    call .\\localenv.cmd && python tool\\makedemohand.py --undo     # 還原

--undo 會把該手牌的正規化列重建成「單一 board、贏家與金額照 handseating」，
也就是回填腳本原本就會產生的內容，所以還原後與其他手牌沒有任何差別。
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
from api.initialize import SETTING,BASERUL
from api.hand import normalizedwritesql,boardlistread,splitpotbyrun

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]
APPLYED="--apply" in sys.argv
UNDOED="--undo" in sys.argv
O8ED="--o8" in sys.argv
O8UNDOED="--o8undo" in sys.argv

# 校對 O8 低牌黃光用的示範手牌。挑選依據：高牌與低牌**共用的張數最多**，
# 共用的那幾張才會顯示成「上半綠光、下半黃光」，也就是最該被看一眼的效果。
# hand 523 seat1：公共牌 6h/7c/5s/4c/7d、底牌 As/8h/4h/Js
#   高牌五張 8h/4h/6h/7c/5s（4-5-6-7-8 順子）
#   低牌五張 As/4h/6h/7c/5s（A-4-5-6-7）
#   共用 4 張：4h、6h、7c、5s → 這四張上綠下黃，8h 純綠，As 純黃
O8HANDID=523

# 第二個 board 的牌。刻意挑與常見公共牌不重疊、四種花色都有的組合，
# 校對時比較容易一眼看出「這是另一組牌」。
SECONDBOARD={"flop": ["2c","7d","9h"],"turn": "Jh","river": "3s"}


def rows(sql,args=None):
    return query(DBNAME,sql,args or [],DBSETTING) or []


def pickhand():
    """挑一手有完整公共牌、有明確贏家、且座位夠多的手牌。"""
    result=rows("""
        SELECT h."id",h."token",h."tableid",h."totalpot",t."sessionid"
        FROM "hand" h
        JOIN "table" t ON t."id"=h."tableid"
        WHERE h."deletetime" IS NULL AND h."totalpot">0
          AND (SELECT COUNT(*) FROM "communitycard" c WHERE c."handid"=h."id")=3
          AND (SELECT COUNT(*) FROM "handseating" s WHERE s."handid"=h."id" AND s."deletetime" IS NULL)>=2
        ORDER BY h."id" DESC LIMIT 1
    """)
    if not result:
        return None
    return result[0]


def singleboardallocation(handid):
    """依 handseating 還原「單一 board 的贏家與金額」——與回填腳本同一套算法。"""
    allocationlist=[]
    for seat in rows("""SELECT "seatno","winnered","chip","chipchange","endchip" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" """,[handid]):
        if seat["winnered"]:
            amount=int((seat["endchip"] or 0)-(seat["chip"] or 0)+(seat["chipchange"] or 0))
            if amount>0:
                allocationlist.append({"seatno": seat["seatno"],"amount": amount})
    return allocationlist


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


def o8mode():
    """把一手既有的奧馬哈暫時改成 O8，讓低牌黃光看得到。只動 hand.gametype 一個欄位。"""
    row=rows('SELECT "id","gametype","boardcard","tableid" FROM "hand" WHERE "id"=%s',[O8HANDID])
    if not row:
        print("找不到 hand %s"%O8HANDID)
        return 1
    row=row[0]
    print("對象：hand.id=%s  目前 gametype=%s"%(O8HANDID,row["gametype"]))
    print("看這一手：%shanddetail.html?handid=%s"%(BASERUL,O8HANDID))
    print()
    seat=rows('SELECT "seatno","handcard" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" ',[O8HANDID])
    for item in seat:
        if item["handcard"] and item["handcard"]!="null":
            card=json.loads(item["handcard"])
            text="/".join([card[k] for k in sorted(card) if str(k).startswith("card") and card[k]])
            print("  seat %-2s 底牌 %s"%(item["seatno"],text))
    print()

    target="OM" if O8UNDOED else "O8"
    if row["gametype"]==target:
        print("已經是 %s，不需要改。"%target)
        return 0
    result=querytransaction(DBNAME,[['UPDATE "hand" SET "gametype"=%s,"updatetime"=NOW() WHERE "id"=%s',[target,O8HANDID]]],DBSETTING)
    if result is None:
        print("寫入失敗（交易已回退）")
        return 1
    after=rows('SELECT "gametype" FROM "hand" WHERE "id"=%s',[O8HANDID])[0]["gametype"]
    print("gametype：%s → %s"%(row["gametype"],after))
    print()
    if O8UNDOED:
        print("已還原成奧馬哈，黃光會消失。")
    else:
        print("現在打開手牌明細應該看得到（seat1）：")
        print("  4h、6h、7c、5s  上半綠光、下半黃光（高低共用）")
        print("  8h              只有綠光（只入選高牌）")
        print("  As              只有黃光（只入選低牌）")
        print("  低牌標示應顯示 (低牌 A-4-5-6-7)")
        print()
        print("看完請還原：python tool\\makedemohand.py --o8undo")
    return 0


def main():
    if O8ED or O8UNDOED:
        return o8mode()
    target=pickhand()
    if not target:
        print("找不到合適的手牌（需要有完整公共牌、底池>0、至少兩個座位）")
        return 1
    handid=target["id"]
    hand=rows("""SELECT * FROM "hand" WHERE "id"=%s""",[handid])[0]
    boardcard=json.loads(hand["boardcard"]) if hand["boardcard"] else {}
    totalpot=int(hand["totalpot"] or 0)

    print("對象：hand.id=%s  token=%s  底池 %s"%(handid,target["token"],totalpot))
    print("看這一手：%shanddetail.html?handid=%s"%(BASERUL,handid))
    print()
    show(handid,"=== 目前狀態 ===")

    if UNDOED:
        print("=== 還原成單一 board ===")
        allocationlist=singleboardallocation(handid)
        result=querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,allocationlist),DBSETTING)
        if result is None:
            print("還原失敗（交易已回退）")
            return 1
        show(handid,"還原後：")
        print("完成。這手牌的正規化列已與其他手牌一致。")
        return 0

    seatlist=rows("""SELECT "seatno" FROM "handseating" WHERE "handid"=%s AND "deletetime" IS NULL ORDER BY "seatno" LIMIT 2""",[handid])
    seata=seatlist[0]["seatno"]
    seatb=seatlist[1]["seatno"]
    sharelist=splitpotbyrun(totalpot,2)
    runlist=[
        {"board": boardcard,"allocationlist": [{"seatno": seata,"amount": sharelist[0]}]},
        {"board": SECONDBOARD,"allocationlist": [{"seatno": seatb,"amount": sharelist[1]}]}
    ]

    print("=== 預計寫入 ===")
    print("  run 1  獎池 %-7s 沿用原本的公共牌            seat%s 全拿"%(sharelist[0],seata))
    print("  run 2  獎池 %-7s %s  seat%s 全拿"%(sharelist[1],"/".join(SECONDBOARD["flop"]+[SECONDBOARD["turn"],SECONDBOARD["river"]]),seatb))
    print("  （分頭贏：兩個 board 各由不同座位拿下，最能檢驗顯示）")
    print()

    if not APPLYED:
        print("以上為乾跑，沒有寫入任何一列。要實際寫入請加 --apply。")
        print("寫入後若要還原，執行：python tool\\makedemohand.py --undo")
        return 0

    result=querytransaction(DBNAME,normalizedwritesql(handid,boardcard,totalpot,[],runlist),DBSETTING)
    if result is None:
        print("寫入失敗（交易已回退）")
        return 1
    show(handid,"=== 寫入後 ===")
    print("完成。現在可以照校對清單第 0-1 節逐頁看：")
    print("  手牌明細  %shanddetail.html?handid=%s"%(BASERUL,handid))
    print("  場次      %ssession.html?sessionid=%s"%(BASERUL,target["sessionid"]))
    print("  牌桌      %stable.html?id=%s"%(BASERUL,target["tableid"]))
    print()
    print("看完請還原：python tool\\makedemohand.py --undo")
    return 0


if __name__=="__main__":
    sys.exit(main())
