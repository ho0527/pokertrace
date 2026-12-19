# -*- coding: utf-8 -*-
"""翻前建議範圍求解器共用的牌局規則與結算核心。

本模組只處理可獨立驗證的規則層：9 人計分牌向量、行動尺寸、發牌與邊池結算。
策略更新及收斂判斷由求解器負責；本模組不產生或宣稱任何 GTO 範圍。
"""
import hashlib
import json
import math
import random

import eval7
from gtopreflopconfig import MAXACTIONFREQDIFF,MAXEV95HALFWIDTHBB,MAXTREEEVDIFFBB,MAXUNILATERALDEVIATIONBB,MODELNAME,MODELVERSION,PILOTSEEDS


SEATLIST=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
MATCHUPLIST=[]
for openerindex in range(len(SEATLIST)-1):
    for threebettorindex in range(openerindex+1,len(SEATLIST)):
        MATCHUPLIST.append(SEATLIST[threebettorindex]+"v"+SEATLIST[openerindex])
CARDLIST=[rank+suit for rank in "23456789TJQKA" for suit in "cdhs"]
CARDOBJECT={card:eval7.Card(card) for card in CARDLIST}
POSTFLOPBETFRACS=[0.33,0.75,1.25]
EXPANDEDPOSTFLOPBETFRACS=[0.25,0.33,0.5,0.67,0.75,1.0,1.25,1.5,2.0]
PILOTLIST=[
    {
        "id":"hu-btn-bb-100",
        "tabletype":"2MAX",
        "seatstacklist":[100.0,100.0],
        "seatlist":["BTN","BB"],
    },
    {
        "id":"9max-equal-30",
        "tabletype":"9MAX",
        "seatstacklist":[30.0]*9,
        "seatlist":SEATLIST.copy(),
    },
    {
        "id":"9max-mixed",
        "tabletype":"9MAX",
        "seatstacklist":[30.0,25.0,35.0,20.0,40.0,22.0,32.0,19.0,28.0],
        "seatlist":SEATLIST.copy(),
    },
]
def normalize_stacks(stacklist,playercount=9):
    """驗證每位選手的計分牌，不替呼叫端取整或貼齊既有檔位。"""
    if isinstance(playercount,bool) or not isinstance(playercount,int) or playercount<2 or playercount>9:
        raise ValueError("playercount must be an integer from 2 to 9")
    if not isinstance(stacklist,list) or len(stacklist)!=playercount:
        raise ValueError("stacklist length must match the player count")
    normalized=[]
    for value in stacklist:
        if isinstance(value,bool) or not isinstance(value,(int,float)):
            raise ValueError("stack values must be numbers")
        stack=float(value)
        if stack<1.0 or stack>300.0:
            raise ValueError("stack values must be between 1 and 300 bb")
        halfunits=round(stack*2.0)
        if abs(stack*2.0-halfunits)>1e-9:
            raise ValueError("stack values must use 0.5 bb increments")
        normalized.append(halfunits/2.0)
    return normalized


def matchup_details(matchup):
    if not isinstance(matchup,str) or matchup not in MATCHUPLIST:
        raise ValueError("matchup must be a later-position 3-bettor versus earlier-position opener")
    threebettor,opener=matchup.split("v")
    playerpositionlist=[opener,threebettor]
    postflopseatorder=[]
    buttonseatindex=SEATLIST.index("BTN")
    for offset in range(1,len(SEATLIST)+1):
        seatindex=(buttonseatindex+offset)%len(SEATLIST)
        seat=SEATLIST[seatindex]
        if seat in playerpositionlist:
            postflopseatorder.append(playerpositionlist.index(seat))
    return {
        "matchup":matchup,
        "opener":opener,
        "threebettor":threebettor,
        "playerpositionlist":playerpositionlist,
        "postfloporderlist":postflopseatorder,
    }


def postflop_bet_fractions(actiontree="initial"):
    if actiontree=="initial":
        return POSTFLOPBETFRACS
    if actiontree=="expanded":
        return EXPANDEDPOSTFLOPBETFRACS
    raise ValueError("actiontree must be initial or expanded")


def postflop_aggression_limit(actiontree="initial"):
    if actiontree=="initial":
        return 3
    if actiontree=="expanded":
        return 4
    raise ValueError("actiontree must be initial or expanded")


def action_sizes(pot,stackbehind,facingbet,minraise,actiontree="initial"):
    """回傳抽象街道的可行動作；stackbehind 是此節點尚可投入的總額。"""
    pot=float(pot)
    stackbehind=float(stackbehind)
    facingbet=float(facingbet)
    minraise=float(minraise)
    if pot<0.0 or stackbehind<0.0 or facingbet<0.0 or minraise<0.0:
        raise ValueError("pot, stack and bet amounts cannot be negative")
    actions=[]
    if facingbet>0.0:
        actions.append(("fold",0.0))
        actions.append(("call",min(stackbehind,facingbet)))
        if stackbehind>facingbet+1e-9 and stackbehind>=facingbet+minraise-1e-9:
            for fraction in postflop_bet_fractions(actiontree):
                raiseamount=facingbet+fraction*(pot+2.0*facingbet)
                raiseamount=max(facingbet+minraise,raiseamount)
                raiseamount=min(stackbehind,raiseamount)
                if raiseamount>facingbet+1e-9:
                    actions.append(("raise%.0f"%(fraction*100.0),raiseamount))
        if stackbehind>facingbet+1e-9:
            actions.append(("allin",stackbehind))
    elif stackbehind>1e-9:
        actions.append(("check",0.0))
        for fraction in postflop_bet_fractions(actiontree):
            betamount=min(stackbehind,fraction*pot)
            if betamount>1e-9:
                actions.append(("bet%.0f"%(fraction*100.0),betamount))
        actions.append(("allin",stackbehind))
    unique=[]
    for name,amount in actions:
        foundindex=-1
        for index in range(len(unique)):
            if abs(unique[index][1]-amount)<=1e-9:
                foundindex=index
                break
        if foundindex<0:
            unique.append((name,amount))
        elif name=="allin" and unique[foundindex][0]!="call":
            unique[foundindex]=(name,amount)
    return unique


def sample_deal(playercount,seed):
    """以固定種子發出無重複的私牌與五張公共牌。"""
    if isinstance(playercount,bool) or not isinstance(playercount,int) or playercount<2 or playercount>9:
        raise ValueError("playercount must be an integer from 2 to 9")
    deck=CARDLIST.copy()
    random.Random(seed).shuffle(deck)
    handlist=[]
    for seatindex in range(playercount):
        first=deck[seatindex*2]
        second=deck[seatindex*2+1]
        handlist.append((first,second))
    boardstart=playercount*2
    boardlist=deck[boardstart:boardstart+5]
    return handlist,boardlist


def hand_scores(handlist,boardlist):
    """回傳每位選手在攤牌時的 eval7 分數。"""
    if len(boardlist)!=5:
        raise ValueError("showdown requires five board cards")
    boardset=set(boardlist)
    if len(boardset)!=5:
        raise ValueError("board cards must be unique")
    used=set(boardset)
    scorelist=[]
    for hand in handlist:
        if not isinstance(hand,(tuple,list)) or len(hand)!=2:
            raise ValueError("each hand must contain two cards")
        if hand[0]==hand[1] or hand[0] in used or hand[1] in used:
            raise ValueError("all private and board cards must be unique")
        if hand[0] not in CARDOBJECT or hand[1] not in CARDOBJECT:
            raise ValueError("unknown card")
        used.add(hand[0])
        used.add(hand[1])
        scorelist.append(eval7.evaluate([CARDOBJECT[hand[0]],CARDOBJECT[hand[1]]]+[CARDOBJECT[card] for card in boardlist]))
    return scorelist


def settle_pots(contributionlist,foldedlist,scorelist,deadpot=0.0):
    """精確分層結算主池與邊池，回傳每位選手的淨籌碼收益。

    contributionlist 以盲注為單位，包含已棄牌選手投入的籌碼。
    foldedlist 為布林值；只有未棄牌且已投入該層的選手能贏該層。
    scorelist 可在僅剩一人時傳空值；攤牌時每位選手都要有分數。
    """
    if not isinstance(contributionlist,list) or not contributionlist:
        raise ValueError("contributionlist must be a non-empty list")
    if isinstance(deadpot,bool) or not isinstance(deadpot,(int,float)) or deadpot<0.0:
        raise ValueError("deadpot must be a non-negative number")
    if not isinstance(foldedlist,list) or len(foldedlist)!=len(contributionlist):
        raise ValueError("foldedlist length must match contributionlist")
    if len(scorelist)!=len(contributionlist) and sum(1 for folded in foldedlist if not folded)>1:
        raise ValueError("showdown scorelist length must match contributionlist")
    contributions=[]
    for amount in contributionlist:
        if isinstance(amount,bool) or not isinstance(amount,(int,float)) or amount<0:
            raise ValueError("contributions must be non-negative numbers")
        contributions.append(float(amount))
    active=[index for index in range(len(foldedlist)) if not foldedlist[index]]
    if not active:
        raise ValueError("at least one player must remain active")
    winnings=[0.0]*len(contributions)
    if len(active)==1:
        winnings[active[0]]=sum(contributions)+deadpot
        return [winnings[index]-contributions[index]-deadpot/len(contributions) for index in range(len(contributions))]

    levels=sorted(set(amount for amount in contributions if amount>0.0))
    previous=0.0
    for level in levels:
        contributors=[index for index in range(len(contributions)) if contributions[index]>=level-1e-9]
        layer=(level-previous)*len(contributors)
        if previous==0.0:
            layer=layer+deadpot
        eligible=[index for index in contributors if not foldedlist[index]]
        if not eligible:
            raise ValueError("a side pot has no eligible player")
        best=max(scorelist[index] for index in eligible)
        winners=[index for index in eligible if scorelist[index]==best]
        share=layer/len(winners)
        for index in winners:
            winnings[index]=winnings[index]+share
        previous=level
    if not levels and deadpot>0.0:
        best=max(scorelist[index] for index in active)
        winners=[index for index in active if scorelist[index]==best]
        share=deadpot/len(winners)
        for index in winners:
            winnings[index]=winnings[index]+share
    return [winnings[index]-contributions[index]-deadpot/len(contributions) for index in range(len(contributions))]


def validate_game_vector(stacklist,buttonindex=6):
    """建立可供求解器使用的初始全桌向量，含每位選手的起始有效計分牌。"""
    normalized=normalize_stacks(stacklist,9)
    if isinstance(buttonindex,bool) or not isinstance(buttonindex,int) or buttonindex<0 or buttonindex>=len(SEATLIST):
        raise ValueError("buttonindex must identify one of the nine seats")
    return {
        "seatlist":SEATLIST.copy(),
        "stacklist":normalized,
        "buttonindex":buttonindex,
        "smallblindindex":(buttonindex+1)%len(SEATLIST),
        "bigblindindex":(buttonindex+2)%len(SEATLIST),
    }


def solver_cache_key(stacklist,tabletype,buttonindex,actiontree,matchup=None):
    """同模型、牌桌參數、計分牌向量與下注樹使用相同快取鍵。"""
    playercount=len(stacklist) if isinstance(stacklist,list) else 0
    if tabletype=="2MAX" and playercount!=2:
        raise ValueError("2MAX cache keys require two stack values")
    if tabletype=="9MAX" and playercount!=9:
        raise ValueError("9MAX cache keys require nine stack values")
    if tabletype=="9MAX" and matchup is not None:
        raise ValueError("9MAX cache keys do not use a two-player matchup")
    if tabletype=="2MAX" and matchup is not None:
        matchup_details(matchup)
    if tabletype not in ["2MAX","9MAX"]:
        raise ValueError("unsupported tabletype")
    if isinstance(buttonindex,bool) or not isinstance(buttonindex,int) or buttonindex<0 or buttonindex>=playercount:
        raise ValueError("buttonindex must identify a seat in the stack vector")
    payload={
        "model":MODELNAME,
        "version":MODELVERSION,
        "tabletype":tabletype,
        "buttonindex":buttonindex,
        "matchup":matchup,
        "stacklist":normalize_stacks(stacklist,len(stacklist)),
        "actiontree":actiontree,
    }
    encoded=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def evaluate_quality(seedresultlist):
    """檢查三個獨立種子的策略穩定性、單方偏離收益與 EV 信賴區間。"""
    report={
        "seedcount":len(seedresultlist),
        "actionfrequencydiff":None,
        "maxunilateraldeviationbb":None,
        "ev95halfwidthbb":None,
        "passed":False,
        "checks":{
            "seedcount":False,
            "actionfrequency":False,
            "unilateraldeviation":False,
            "evconfidence":False,
        },
    }
    if len(seedresultlist)!=len(PILOTSEEDS):
        return report
    frequencydiff=0.0
    unilateralmax=0.0
    evhalfwidthmax=0.0
    seedlist=[]
    normalizedfrequencylist=[]
    for result in seedresultlist:
        if not isinstance(result,dict):
            return report
        seed=result.get("seed")
        if isinstance(seed,bool) or not isinstance(seed,int):
            return report
        seedlist.append(seed)
        frequency=result.get("mainactionfreq")
        deviation=result.get("maxunilateraldeviationbb")
        halfwidth=result.get("ev95halfwidthbb")
        if not isinstance(frequency,dict) or not frequency:
            return report
        if not isinstance(deviation,(int,float)) or not isinstance(halfwidth,(int,float)):
            return report
        if not math.isfinite(deviation) or not math.isfinite(halfwidth) or deviation<0.0 or halfwidth<0.0:
            return report
        normalizedfrequency={}
        for key,value in frequency.items():
            weight=1.0
            if isinstance(value,dict):
                weight=value.get("weight")
                value=value.get("frequency")
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0.0 or value>1.0:
                return report
            if isinstance(weight,bool) or not isinstance(weight,(int,float)) or not math.isfinite(weight) or weight<0.0:
                return report
            normalizedfrequency[key]={"frequency":float(value),"weight":float(weight)}
        normalizedfrequencylist.append(normalizedfrequency)
        unilateralmax=max(unilateralmax,float(deviation))
        evhalfwidthmax=max(evhalfwidthmax,float(halfwidth))
    if seedlist!=PILOTSEEDS:
        return report
    baselist=normalizedfrequencylist[0]
    for leftindex in range(len(seedresultlist)):
        leftlist=normalizedfrequencylist[leftindex]
        for rightindex in range(leftindex+1,len(seedresultlist)):
            rightlist=normalizedfrequencylist[rightindex]
            if set(rightlist)!=set(leftlist) or set(leftlist)!=set(baselist):
                return report
            pairdiff=0.0
            hasreach=False
            for key in baselist:
                weight=(leftlist[key]["weight"]+rightlist[key]["weight"])/2.0
                if weight>0.0:
                    hasreach=True
                    pairdiff=max(pairdiff,abs(leftlist[key]["frequency"]-rightlist[key]["frequency"]))
            if not hasreach:
                return report
            frequencydiff=max(frequencydiff,pairdiff)
    report["actionfrequencydiff"]=frequencydiff
    report["maxunilateraldeviationbb"]=unilateralmax
    report["ev95halfwidthbb"]=evhalfwidthmax
    report["checks"]["seedcount"]=True
    report["checks"]["actionfrequency"]=frequencydiff<=MAXACTIONFREQDIFF
    report["checks"]["unilateraldeviation"]=unilateralmax<=MAXUNILATERALDEVIATIONBB
    report["checks"]["evconfidence"]=evhalfwidthmax<=MAXEV95HALFWIDTHBB
    report["passed"]=all(report["checks"].values())
    return report


def selftest():
    """規則層負向與正向檢查。"""
    failures=[]
    mixed=[30.0,25.0,35.0,20.0,40.0,22.0,32.0,19.0,28.0]
    expected=[30.0,25.0,35.0,20.0,40.0,22.0,32.0,19.0,28.0]
    if normalize_stacks(mixed)!=expected:
        failures.append("mixed stack vector was changed")
    if len(PILOTLIST)!=3 or PILOTLIST[0]["seatstacklist"]!=[100.0,100.0] or PILOTLIST[1]["seatstacklist"]!=[30.0]*9 or PILOTLIST[2]["seatstacklist"]!=expected:
        failures.append("pilot scenarios do not match the agreed control cases")
    if postflop_aggression_limit("initial")!=3 or postflop_aggression_limit("expanded")!=4:
        failures.append("postflop action tree aggression limits are incorrect")
    if len(MATCHUPLIST)!=36 or MATCHUPLIST[0]!="UTG1vUTG" or MATCHUPLIST[-1]!="BBvSB":
        failures.append("position matchup list does not cover the 36 ordered pairs")
    if matchup_details("BBvBTN")["playerpositionlist"]!=["BTN","BB"]:
        failures.append("position matchup player order is incorrect")
    try:
        normalize_stacks([1.25,2,3,4,5,6,7,8,9])
        failures.append("quarter blind stack was accepted")
    except ValueError:
        pass
    try:
        normalize_stacks([1,2,3,4,5,6,7,8])
        failures.append("incomplete table vector was accepted")
    except ValueError:
        pass
    try:
        normalize_stacks([0.5,2,3,4,5,6,7,8,9])
        failures.append("stack below one bb was accepted")
    except ValueError:
        pass
    mixedgame=validate_game_vector(mixed,6)
    if mixedgame["smallblindindex"]!=7 or mixedgame["bigblindindex"]!=8:
        failures.append("button-relative blinds are incorrect")
    sidepot=settle_pots([100,50,20],[False,False,False],[30,20,10])
    if sidepot!=[70.0,-50.0,-20.0]:
        failures.append("three-layer side pot payout is incorrect: %r"%sidepot)
    tied=settle_pots([10,10,10],[False,False,False],[20,20,10])
    if tied!=[5.0,5.0,-10.0]:
        failures.append("tied main pot payout is incorrect: %r"%tied)
    folded=settle_pots([10,10,10],[True,False,False],[0,20,10])
    if folded!=[-10.0,20.0,-10.0]:
        failures.append("folded player was eligible to win a pot")
    deadmainpot=settle_pots([0,0],[False,False],[20,10],1.5)
    deadfoldpot=settle_pots([1,0],[False,True],[],0.5)
    if deadmainpot!=[0.75,-0.75] or deadfoldpot!=[0.25,-0.25]:
        failures.append("dead blind money was not awarded as a centered heads-up pot")
    if abs(sum(sidepot))>1e-9 or abs(sum(tied))>1e-9 or abs(sum(folded))>1e-9 or abs(sum(deadmainpot))>1e-9 or abs(sum(deadfoldpot))>1e-9:
        failures.append("side pot settlement is not zero sum")
    handlist,boardlist=sample_deal(9,20261010)
    allcards=[]
    for hand in handlist:
        allcards.extend(hand)
    allcards.extend(boardlist)
    if len(allcards)!=23 or len(set(allcards))!=23:
        failures.append("nine-player deal contains duplicate cards")
    if len(hand_scores(handlist,boardlist))!=9:
        failures.append("nine-player showdown did not score all seats")
    cacheone=solver_cache_key(mixed,"9MAX",6,{"flop":[0.33,0.75,1.25]})
    cachetwo=solver_cache_key(expected,"9MAX",6,{"flop":[0.33,0.75,1.25]})
    cachethree=solver_cache_key([30.5,25,35,20,40,22,32,19,28],"9MAX",6,{"flop":[0.33,0.75,1.25]})
    if cacheone!=cachetwo or cacheone==cachethree:
        failures.append("solver cache key does not preserve the exact stack vector")
    matchupcacheone=solver_cache_key([100.0,100.0],"2MAX",0,{"flop":[0.33,0.75,1.25]},"BBvBTN")
    matchupcachetwo=solver_cache_key([100.0,100.0],"2MAX",0,{"flop":[0.33,0.75,1.25]},"BBvCO")
    if matchupcacheone==matchupcachetwo:
        failures.append("two-player position matchups share a cache key")
    if solver_cache_key([100.0,100.0],"2MAX",1,{"flop":[0.33,0.75,1.25]})==cacheone:
        failures.append("heads-up and nine-player cache keys collided")
    seedresultlist=[]
    seedindex=0
    for frequency in (0.400,0.410,0.399):
        seedresultlist.append({
            "seed":PILOTSEEDS[seedindex],
            "mainactionfreq":{"UTG:raise":{"frequency":frequency,"weight":1.0}},
            "maxunilateraldeviationbb":0.04,
            "ev95halfwidthbb":0.019,
        })
        seedindex=seedindex+1
    if not evaluate_quality(seedresultlist)["passed"]:
        failures.append("quality gate rejected a result inside every threshold")
    seedresultlist[2]["mainactionfreq"]["UTG:raise"]["frequency"]=0.423
    if evaluate_quality(seedresultlist)["passed"]:
        failures.append("quality gate accepted seed frequency drift above two points")
    seedresultlist[2]["mainactionfreq"]["UTG:raise"]["frequency"]=0.401
    seedresultlist[0]["ev95halfwidthbb"]=0.021
    if evaluate_quality(seedresultlist)["passed"]:
        failures.append("quality gate accepted an EV interval wider than two hundredths")
    seedresultlist[0]["ev95halfwidthbb"]=0.019
    seedresultlist[1]["seed"]=PILOTSEEDS[0]
    if evaluate_quality(seedresultlist)["passed"]:
        failures.append("quality gate accepted duplicated seed identifiers")
    weightedseedlist=[]
    for seed in PILOTSEEDS:
        weightedseedlist.append({
            "seed":seed,
            "mainactionfreq":{
                "UTG:raise":{"frequency":0.400,"weight":0.99},
                "BB:call":{"frequency":0.200,"weight":0.01},
            },
            "maxunilateraldeviationbb":0.04,
            "ev95halfwidthbb":0.019,
        })
    weightedseedlist[2]["mainactionfreq"]["BB:call"]["frequency"]=0.207
    if not evaluate_quality(weightedseedlist)["passed"]:
        failures.append("quality gate rejected a sub-threshold low-reach action drift")
    weightedseedlist[2]["mainactionfreq"]["BB:call"]["frequency"]=0.223
    if evaluate_quality(weightedseedlist)["passed"]:
        failures.append("quality gate hid a single action drift above two points due to low reach")
    weightedseedlist[2]["mainactionfreq"]["UTG:raise"]["frequency"]=0.423
    if evaluate_quality(weightedseedlist)["passed"]:
        failures.append("quality gate accepted a weighted frequency difference above two points")
    actions=action_sizes(10.0,30.0,0.0,2.0)
    if [name for name,amount in actions]!=["check","bet33","bet75","bet125","allin"]:
        failures.append("postflop opening action sizes differ from specification")
    facing=action_sizes(10.0,50.0,5.0,5.0)
    if not all(name in [item[0] for item in facing] for name in ["fold","call","raise33","raise75","raise125","allin"]):
        failures.append("facing-bet action sizes are incomplete")
    if any(amount>50.0 for name,amount in facing):
        failures.append("facing-bet action exceeded the remaining stack")
    shortcall=action_sizes(10.0,5.0,5.0,5.0)
    if [name for name,amount in shortcall]!=["fold","call"]:
        failures.append("exact all-in call exposed an illegal raise action")
    underraise=action_sizes(10.0,8.0,5.0,5.0)
    if [name for name,amount in underraise]!=["fold","call","allin"] or underraise[-1][1]!=8.0:
        failures.append("short-stack all-in underraise was not represented correctly")
    return failures


if __name__=="__main__":
    failures=selftest()
    for failure in failures:
        print("NG: "+failure)
    if failures:
        raise SystemExit(1)
    print("preflop game rules selftest passed")
