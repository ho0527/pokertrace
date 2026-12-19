# -*- coding: utf-8 -*-
"""
勝率解算器 hi-lo（O8 / BO）驗證與耗時量測。唯讀，不碰資料庫。

直接呼叫 hand.py 的 equity 內部函式，不走 HTTP —— 要驗的是牌型判斷本身，
不是 Django 的路由與限流。

驗的四件事：
1. 底牌張數與旗標：O8=4 張、BO=5 張，兩者都是奧馬哈選牌 + 高低分池
2. 低牌計分 equitylowscore 的規則（8 或更小、A 算 1、不可重複、2+3 選牌）
3. 已知答案的分池結果（河牌已發完，結果是確定的，不受蒙地卡羅影響）
4. 蒙地卡羅路徑的耗時 —— BO 每個玩家每副牌要算 C(5,2)*C(5,3)=100 組高牌
   加 100 組低牌，是 O8 的 1.67 倍，要確認沒有慢到讓工具頁逾時
"""
import os
import sys
import time
import random
import itertools

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

# hand.py 匯入 rest_framework，而 rest_framework 在 import 時就會讀 Django settings，
# 所以這裡必須先 django.setup() 才能 import hand。
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
import django
django.setup()

import eval7
from api.hand import equityomahaed,equityhiloed,equityholecount,equityhighbestdata,equitylowscore,HANDGAMECODELIST

failcount=0


def check(label,conded,extra=""):
    global failcount
    if conded==False:
        failcount=failcount+1
    mark="OK "
    if conded==False:
        mark="NG "
    line="  "+mark+label
    if extra:
        line=line+"  → "+str(extra)
    print(line)


def cardlist(text):
    out=[]
    for item in text.split():
        out.append(eval7.Card(item))
    return out


print("=== 1. 代碼與旗標 ===")
check("BO 在 HANDGAMECODELIST","BO" in HANDGAMECODELIST)
check("O8 底牌 4 張",equityholecount("O8")==4,equityholecount("O8"))
check("BO 底牌 5 張",equityholecount("BO")==5,equityholecount("BO"))
check("O5 底牌仍是 5 張（沒被改壞）",equityholecount("O5")==5)
check("OM 底牌仍是 4 張",equityholecount("OM")==4)
check("HE 底牌仍是 2 張",equityholecount("HE")==2)
check("BO 是奧馬哈選牌",equityomahaed("BO")==True)
check("BO 是高低分池",equityhiloed("BO")==True)
check("O8 是高低分池",equityhiloed("O8")==True)
check("O5 不是高低分池（純高牌）",equityhiloed("O5")==False)
check("OM 不是高低分池",equityhiloed("OM")==False)
check("HE 不是奧馬哈也不是高低",equityomahaed("HE")==False and equityhiloed("HE")==False)

print("")
print("=== 2. 低牌計分規則 ===")
# 公共牌 2 3 4 有三張 8 以下，底牌 A 5 湊出 A-2-3-4-5 輪子（最好的低牌）
board=cardlist("2c 3d 4h Ks Qs")
hand=cardlist("Ah 5c Kh Qh")
low=equitylowscore(hand,board,"O8")
check("A5234 輪子的低牌分數是 (5,4,3,2,1)",low==(5,4,3,2,1),low)

# 同一副牌用 BO（5 張底牌）也要算得出來
hand5=cardlist("Ah 5c Kh Qh Jd")
low5=equitylowscore(hand5,board,"BO")
check("BO 5 張底牌一樣算得出輪子",low5==(5,4,3,2,1),low5)

# 公共牌只有兩張 8 以下 → 湊不到 3 張公共牌，無合格低牌
board2=cardlist("2c 3d 9h Ks Qs")
check("公共牌不足三張低牌 → 無合格低牌",equitylowscore(cardlist("Ah 5c 4d 7s"),board2,"O8") is None)

# 點數重複不合格：底牌 A2、公共牌 2 3 4 → A-2-3-4 只有四個相異值加上重複的 2
board3=cardlist("2c 3d 4h Ks Qs")
check("重複點數不合格（A2 配 234 只能取 A2·34x）",equitylowscore(cardlist("Ah 2d Kh Qh"),board3,"O8")==(4,3,2,1) or equitylowscore(cardlist("Ah 2d Kh Qh"),board3,"O8") is None,equitylowscore(cardlist("Ah 2d Kh Qh"),board3,"O8"))

# 9 以上不能用
check("全部底牌都 9 以上 → 無合格低牌",equitylowscore(cardlist("Kh Qd Jh Ts"),board3,"O8") is None)

# 非 hi-lo 牌型一律回 None
check("OM 不算低牌",equitylowscore(hand,board,"OM") is None)
check("O5 不算低牌",equitylowscore(hand5,board,"O5") is None)

print("")
print("=== 3. 奧馬哈 2+3 限制對 5 張底牌仍成立 ===")
# 底牌四張同花 + 公共牌一張同花 → 德州會是同花，奧馬哈不行（只能用 2 張底牌）
board4=cardlist("As 7s 2d 3c 9h")
hand4=cardlist("Ks Qs Js Ts")
best=equityhighbestdata(hand4,board4,"OM")
suitcount=0
for item in best["bestcardlist"]:
    if item[-1]=="s":
        suitcount=suitcount+1
check("OM 不會用 3 張以上底牌湊同花",suitcount<5,best["bestcardlist"])
hand4b=cardlist("Ks Qs Js Ts 9s")
best=equityhighbestdata(hand4b,board4,"BO")
suitcount=0
for item in best["bestcardlist"]:
    if item[-1]=="s":
        suitcount=suitcount+1
check("BO 也不會用 3 張以上底牌湊同花",suitcount<5,best["bestcardlist"])

print("")
print("=== 4. 已知分池結果（河牌發完，答案是確定的）===")


def settleonce(handlist,board5,gametype):
    """重跑 equity 端點的 settle 邏輯，取得每家的分池份額。"""
    n=len(handlist)
    highscorelist=[]
    for i in range(n):
        highscorelist.append(equityhighbestdata(handlist[i],board5,gametype)["score"])
    besthigh=max(highscorelist)
    highwinnerlist=[]
    for i in range(n):
        if highscorelist[i]==besthigh:
            highwinnerlist.append(i)
    lowwinnerlist=[]
    bestlow=None
    for i in range(n):
        lowscore=equitylowscore(handlist[i],board5,gametype)
        if lowscore is None:
            continue
        if bestlow is None or lowscore<bestlow:
            bestlow=lowscore
            lowwinnerlist=[i]
        elif lowscore==bestlow:
            lowwinnerlist.append(i)
    sharelist=[0]*n
    highshare=1
    if len(lowwinnerlist)>0:
        highshare=0.5
    for i in range(len(highwinnerlist)):
        sharelist[highwinnerlist[i]]=sharelist[highwinnerlist[i]]+(highshare/len(highwinnerlist))
    if len(lowwinnerlist)>0:
        for i in range(len(lowwinnerlist)):
            sharelist[lowwinnerlist[i]]=sharelist[lowwinnerlist[i]]+(0.5/len(lowwinnerlist))
    return sharelist


# 公共牌 2c 3d 8h 9s Kd：2/3/8 是三張 8 以下，低牌成立。
# 刻意讓公共牌**湊不出順子**——一開始寫成 2-3-4 時，低牌那家的 A5 同時湊成
# A2345 輪子順子把高牌也贏走，測到的是通吃而不是「高低分家」。
board5=cardlist("2c 3d 8h 9s Kd")
# 玩家一：KK 配公共牌的 K 拿三條 K，底牌全是 K/Q 湊不出低牌
# 玩家二：A4 拿 A-2-3-4-8 低牌，高牌只有 A 高
p1=cardlist("Kh Ks Qh Qs")
p2=cardlist("Ah 4c Jh Td")
share=settleonce([p1,p2],board5,"O8")
check("高牌一家、低牌另一家 → 各拿一半",share==[0.5,0.5],share)
check("高牌那家湊不出低牌",equitylowscore(p1,board5,"O8") is None)
check("低牌那家的低牌是 8-4-3-2-A",equitylowscore(p2,board5,"O8")==(8,4,3,2,1),equitylowscore(p2,board5,"O8"))

# 高低通吃（scoop）：A5 同時是輪子低牌與 A2345 順子高牌
board6=cardlist("2c 3d 4h 9s Kd")
p1=cardlist("Ah 5c Jh Td")
p2=cardlist("Kh Ks Qh Qs")
share=settleonce([p1,p2],board6,"O8")
check("A5 配 234 高低通吃 → 一家拿滿 1.0",share==[1.0,0],share)

# BO 的 5 張底牌走同一條分池路徑
share=settleonce([cardlist("Kh Ks Qh Qs Jc"),cardlist("Ah 4c Jh Td 9c")],board5,"BO")
check("BO 也會高低各半",share==[0.5,0.5],share)

# 沒有合格低牌時整池歸高牌
board7=cardlist("Kc Qd Jh 9s Td")
p1=cardlist("Ah 2c 3d 4h")
p2=cardlist("As Ks Qs Js")
share=settleonce([p1,p2],board7,"O8")
check("公共牌湊不出低牌 → 全池歸高牌一家",share[0]+share[1]==1 and (share[0]==0 or share[1]==0),share)

print("")
print("=== 5. 蒙地卡羅耗時（工具頁實際會走的路徑）===")
random.seed(20260729)


def measure(gametype,holecountvalue,playercount,iters):
    deck=eval7.Deck().cards[:]
    random.shuffle(deck)
    handlist=[]
    pos=0
    for i in range(playercount):
        handlist.append(deck[pos:pos+holecountvalue])
        pos=pos+holecountvalue
    remaining=deck[pos:]
    start=time.time()
    for i in range(iters):
        random.shuffle(remaining)
        settleonce(handlist,remaining[:5],gametype)
    return time.time()-start


for gametype,holecountvalue in [("O8",4),("BO",5)]:
    for playercount in [2,4,6]:
        spent=measure(gametype,holecountvalue,playercount,300)
        full=spent/300*3000
        print("  %s  %d 人  300 次 %.2f 秒  →  端點的 3000 次推估 %.1f 秒"%(gametype,playercount,spent,full))

print("")
if failcount:
    print("不通過 %d 項"%failcount)
    sys.exit(1)
print("全部通過")
