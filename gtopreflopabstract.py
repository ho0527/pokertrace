# -*- coding: utf-8 -*-
"""粗略翻後資訊抽象，用於衡量完全公共牌資訊集的方差與記憶體成本。"""
import bisect
import itertools
import random
from functools import lru_cache

import eval7

import gtopreflopgame as game


BUCKETCOUNT=4
SAMPLECOUNT=4096
RANKVALUE={"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"T":10,"J":11,"Q":12,"K":13,"A":14}
RANKWINDOWLIST=[]
for lowrank in range(2,11):
    RANKWINDOWLIST.append(set(range(lowrank,lowrank+5)))
RANKWINDOWLIST.append(set([14,2,3,4,5]))


def board_key(boardlist,street):
    rankcount={}
    suitcount={}
    for card in boardlist:
        rankcount[card[0]]=rankcount.get(card[0],0)+1
        suitcount[card[1]]=suitcount.get(card[1],0)+1
    rankmultiplicity=tuple(sorted(rankcount.values(),reverse=True))
    suittexture=tuple(sorted(suitcount.values(),reverse=True))
    return (street,rankmultiplicity,suittexture)


def build_scorecuts():
    scoremap={}
    for cardcount in [5,6,7]:
        scoremap[cardcount]={}
        randomizer=random.Random(20261022+cardcount)
        for sampleindex in range(SAMPLECOUNT):
            cardlist=randomizer.sample(game.CARDLIST,cardcount)
            score=eval7.evaluate([game.CARDOBJECT[card] for card in cardlist])
            category=eval7.handtype(score)
            categorylist=scoremap[cardcount].get(category)
            if categorylist is None:
                categorylist=[]
                scoremap[cardcount][category]=categorylist
            categorylist.append(score)
    for categorymap in scoremap.values():
        for category,scorelist in categorymap.items():
            scorelist.sort()
            cutlist=[]
            for bucketindex in range(1,BUCKETCOUNT):
                sampleindex=int(len(scorelist)*bucketindex/BUCKETCOUNT)
                if sampleindex<len(scorelist):
                    cutlist.append(scorelist[sampleindex])
            categorymap[category]=tuple(cutlist)
    return scoremap


SCORECUTMAP=build_scorecuts()
CATEGORYORDER=["High Card","Pair","Two Pair","Trips","Straight","Flush","Full House","Quads","Straight Flush"]


def straight_draw_bucket(cardlist):
    rankset=set(RANKVALUE[card[0]] for card in cardlist)
    strongest=0
    for window in RANKWINDOWLIST:
        strongest=max(strongest,len(rankset.intersection(window)))
    return min(strongest,5)


@lru_cache(maxsize=500000)
def private_key(handtuple,boardtuple,street):
    handlist=list(handtuple)
    boardlist=list(boardtuple)
    cardlist=handlist+boardlist
    score=eval7.evaluate([game.CARDOBJECT[card] for card in cardlist])
    category=eval7.handtype(score)
    visiblecount=len(boardlist)
    scorecutlist=SCORECUTMAP[visiblecount+2].get(category,())
    strengthbucket=bisect.bisect_right(scorecutlist,score)
    suitcount={}
    for card in cardlist:
        suitcount[card[1]]=suitcount.get(card[1],0)+1
    flushdraw=1 if visiblecount<5 and max(suitcount.values())==4 else 0
    drawbucket=straight_draw_bucket(cardlist)
    boardmax=max(RANKVALUE[card[0]] for card in boardlist)
    overcardcount=min(2,sum(1 for card in handlist if RANKVALUE[card[0]]>boardmax))
    return (CATEGORYORDER.index(category),strengthbucket,flushdraw,drawbucket,overcardcount)


def abstract_cards(hand,board,street):
    if street not in ["flop","turn","river"] or len(board)!={"flop":3,"turn":4,"river":5}[street]:
        raise ValueError("abstract cards require a complete flop, turn or river board")
    if len(hand)!=2 or len(set(list(hand)+list(board)))!=len(hand)+len(board):
        raise ValueError("abstract cards require two unique private cards and a distinct board")
    handtuple=tuple(sorted(hand))
    boardtuple=tuple(sorted(board))
    return private_key(handtuple,boardtuple,street),board_key(board,street)


def selftest():
    firsthand,firstboard=abstract_cards(["As","Kh"],["2c","7d","Js"],"flop")
    secondhand,secondboard=abstract_cards(["Ac","Ks"],["2d","7h","Jc"],"flop")
    if firsthand!=secondhand or firstboard!=secondboard:
        raise AssertionError("postflop abstraction must be invariant to suit permutation")
    if len(SCORECUTMAP)!=3 or any(len(SCORECUTMAP[count])<1 for count in [5,6,7]):
        raise AssertionError("strength bucket calibration must cover flop, turn and river")
    print("gtopreflopabstract selftest passed")


if __name__=="__main__":
    selftest()
