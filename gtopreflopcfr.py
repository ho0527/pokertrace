# -*- coding: utf-8 -*-
"""深碼翻前對戰樹的 CFR 求解（3bet / 面對3bet / 面對4bet）。

★★ 目前不出貨。求解本體是好的，但終局估值不足以支撐多層加注，見下面「為什麼停住」。★★

原本的目標是取代 `gtopreflowtree.py` + `gtodeep50.py`，重算
`GTO3BET` / `GTOVS3BET` / `GTOVS4BET`，每一檔計分牌各自求解。

## 為什麼停住（2026-08-12）

翻前均衡的終局是「進翻後」，所以要一個「拿這個範圍進翻牌能實現多少 equity」的估值。
本檔試了三種，**每一種都以特徵性的方式失敗**（UTG 開池 vs BTN 3bet，100bb，
數字是「棄/跟/4bet」的 combo 佔比）：

| 終局估值 | 面對 3bet | 失敗形態 |
|---|---|---|
| 係數綁「加注方」（實測 1.09~1.17） | 0/18/**82** | 加成隨每次加注**複利** → 升級失控，5bet 到 90~100% |
| 完全關掉（R=1，純 equity 分配） | 0/**83**/17 | 加注頻率合理，但**從不棄牌** |
| 係數綁「位置」（實測 R_oop≈0.95） | 0/72/28 | 較好，但仍從不棄牌，4bet 仍偏高 |

**「從不棄牌」三種都有**，而它指出根本限制：**單一純量係數無法描述翻後 EV**。
真實 solver 裡 UTG 面對 3bet 會棄掉約一半範圍，是因為他的範圍在那個特定對戰中
被壓制得很厲害 —— 那是**特定範圍組合**的性質，不是一個統一折扣能表達的。
而且係數綁角色時會複利（角色隨每次加注轉移），綁位置時又不夠強。

要做對需要 postflop EV 依實際範圍對而定，也就是對每組候選範圍實際解翻後 ——
那是另一個量級的工程，不在這張卡的範圍。

**沒有出貨是刻意的**：現有的出貨資料是「錯但看起來合理」，本檔的輸出會是
「錯且明顯不合理」（UTG 用 30~80% 的範圍 4bet）。換上去是讓事情變糟。

## 求解本體本身是好的，可以直接接續

* 零和檢查（每個終局兩方淨額相加 == 未參與者的死錢）20 棵樹全過。
* CFR 有收斂保證，實測 6000 次迭代 2.7 秒。
* 到達率過濾正確（零到達率的手不會混進輸出）。
* 三個建樹／估值 bug 都已修掉並留下註解（見 `versusfive` 的 fold、
  `aggressorfactor` 的 SPR 縮放、`solveone` 的 reach 過濾）。

換掉 `Engine.terminalvalue` 的終局估值就能繼續用。

## 舊做法錯在哪

那兩支的演算法只有一句話：**按「對全體 169 手的平均全下 equity」排序，
切 top-X% 當 raise、次一段當 call**。實測後果：

| 常數 | 對位數 | 相異範圍數 |
|---|---|---|
| GTO3BET | 36 | 6 |
| GTOVS3BET | 36 | **1** |
| GTOVS4BET | 36 | **1** |

* **UTG 面對 BB 的 3bet，與 BTN 面對 SB 的 3bet 用同一份範圍。**
* **4bet 是 `AA,KK,QQ,JJ,TT,99` —— AK 不在裡面**，因為 77/88/99 的平均全下
  equity 高過 AKo。用全下 equity 當深碼牌力排序，等於假設每手牌都會攤到底。
* **零極化**：raise 與 call 嚴格按強度互斥切段，結構上不可能出現
  「JJ 跟注、A5s 4bet」這種真實的 4bet 形狀。
* 只有 50bb 與 100bb 兩份表，而前端有 47 檔計分牌，用 `<62 ? 50 : 100` 硬切。

**極化不是靠排序排出來的，是樹裡的棄牌權益自然產生的。** 只要真的在解樹，
AK 會自己回到 4bet、36 個對位會因為位置與範圍不同而真的不一樣。

## 終局估值：從自己的 56,161 筆翻後結果回歸

翻前均衡的終局是「進翻後」，不是攤牌，所以要知道**拿著這個範圍進翻牌能實現多少 equity**。
那個係數由 `gtorealization.py` 從 `gtoresults/` 回歸（每個結果檔都有 evoop/evip，
且 evoop+evip=pot，實測 56,160 檔全部成立）：

    R = 各翻牌平均的 evoop / (翻前 equity_oop × pot)

    單次加注池   R_oop ≈ 0.91 ~ 1.01   （OOP 實現不足，最低是大盲防守 UTG 的 0.9145）
    3bet 池      R_oop ≈ 1.04 ~ 1.11   （3bet 方有範圍優勢與主動權）

**這讓那 800 MB 的翻後結果第一次被用在翻前**，終局估值因此有實證依據，
而不是又一組手調常數。

IP 的係數由零和條件反推：`R_oop×eq_oop + R_ip×eq_ip = 1`。
不這樣做的話兩邊 EV 加起來不等於底池，CFR 會解出無意義的東西。

## 這支算的是什麼、不是什麼

* **是**：給定開池範圍後，`3bet / call / fold`、`4bet / call / fold`、
  `5bet / call / fold` 這棵樹的兩人零和均衡。CFR 有收斂保證，會輸出真的混合策略。
* **不是**：開池範圍本身。`GTORFI` 是這支的**輸入**（讀 gtodata.js 現有的），
  不是輸出。要解開池範圍必須模型化整桌的反應（後面每個人都可能 call 或 3bet），
  那是另一個賽局，不在本檔範圍 —— A4「RFI 隨計分牌凍結」因此**不會**被這支修好。
* **不是**：多人。假設行動棄到 3bet 方，中間沒有人參與。

## 下注尺寸是固定的

開池 2.5bb、3bet 為開池的 3 倍（IP）或 4 倍（OOP）、4bet 為 3bet 的 2.2 倍、
5bet 全下。真的 solver 會把尺寸也解出來，本檔不解 —— 尺寸寫死在 `SIZING` 裡，
要改就改那裡。用單一尺寸是刻意的簡化，寫在這裡免得被當成「已經解過了」。

用法：

    python gtopreflopcfr.py                 # 求解 + 寫回三個常數
    python gtopreflopcfr.py --solveonly     # 只求解，寫 checkpoint
    python gtopreflopcfr.py --bakeonly      # 只把 checkpoint 寫回 gtodata.js
    python gtopreflopcfr.py --selftest      # 不變式自我檢查
    python gtopreflopcfr.py --matchup BBvUTG --stack 100   # 只跑一格（除錯用）

中途 Ctrl+C 安全：每算完一格就寫 checkpoint。
"""
import json
import os
import re
import sys

import numpy

from gtobackup import backup_existing

sys.stdout.reconfigure(encoding="utf-8")

BASEDIR=os.path.dirname(os.path.abspath(__file__))
EQCACHE=os.path.join(BASEDIR,"gtoeqmatrix.json")
REMOVALCACHE=os.path.join(BASEDIR,"gtoremovalmatrix.json")
REALIZATION=os.path.join(BASEDIR,"gtorealization.json")
CKPTPATH=os.path.join(BASEDIR,"gtopreflopcfr_checkpoint.json")
OUTPATH=os.path.join(BASEDIR,"frontend","gtodata.js")

RANKS="AKQJT98765432"
DEAD=1.5
ITERS=600

# 下注尺寸（bb）。真 solver 會把尺寸也解出來，本檔不解 —— 見檔頭。
SIZING={
    "open": 2.5,
    "threebetip": 3.0,     # 3bet 方在位置上：開池的 3 倍
    "threebetoop": 4.0,    # 3bet 方在位置外：開池的 4 倍（要收更多權益）
    "fourbet": 2.2,        # 3bet 的 2.2 倍
}

# 翻前行動順序。SB/BB 是最後兩個。
SEATORDER=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
SUNK={"SB": 0.5,"BB": 1.0}


def canonhandlist():
    seen={}
    out=[]
    for i in range(len(RANKS)):
        for j in range(len(RANKS)):
            hi=RANKS[i]
            lo=RANKS[j]
            if i==j:
                lab=hi+hi
            elif i<j:
                lab=hi+lo+"s"
            else:
                lab=RANKS[j]+RANKS[i]+"o"
            if lab not in seen:
                seen[lab]=True
                out.append(lab)
    return out


HANDLIST=canonhandlist()
HANDINDEX={}
for i in range(len(HANDLIST)):
    HANDINDEX[HANDLIST[i]]=i


def combocount(label):
    if len(label)==2:
        return 6
    if label.endswith("s"):
        return 4
    return 12


COMBO=numpy.array([combocount(h) for h in HANDLIST],dtype=float)
TOTALCOMBO=float(COMBO.sum())


def sunkof(position):
    return SUNK.get(position,0.0)


def isoop(opener,threebettor):
    """翻後誰先行動。盲注一定在非盲注之前；兩個都是非盲注時，翻前較早的先。

    回傳 True 代表**開池方是 OOP**。
    """
    orderopener=SEATORDER.index(opener)
    orderthreebettor=SEATORDER.index(threebettor)
    openerblind=opener in SUNK
    threebettorblind=threebettor in SUNK
    if openerblind!=threebettorblind:
        return openerblind
    if openerblind and threebettorblind:
        return opener=="SB"
    return orderopener<orderthreebettor


# ---------------------------------------------------------------- 資料載入
def loadmatrix(path,name):
    if not os.path.exists(path):
        raise SystemExit("找不到 %s"%path)
    data=numpy.array(json.load(open(path,encoding="utf-8")),dtype=float)
    if data.shape!=(169,169):
        raise SystemExit("%s 形狀不是 169x169"%name)
    return data


def loadrealization():
    """讀 gtorealization.py 算好的「角色 x 位置」係數。

    **係數屬於最後加注的那一方**（SRP 是開池方、3bet 池是 3bet 方），不是「誰在 OOP」。
    這個區分踩過：一開始按「誰在 OOP」套，結果在「開池方跟 3bet」那個節點
    把 3bet 池的加成給了跟注方，跟注變得太好賺 → 解出「面對 3bet 從不棄牌」。
    """
    if not os.path.exists(REALIZATION):
        raise SystemExit("找不到 %s，請先執行 python gtorealization.py"%REALIZATION)
    data=json.load(open(REALIZATION,encoding="utf-8"))
    if "summary" not in data:
        raise SystemExit("gtorealization.json 沒有 summary，請重跑 python gtorealization.py")
    return data["summary"]


def parserange(tokenlist):
    """把 gtodata.js 的 token 清單（["77+","ATs+",...]）展成 169 維 0/1 向量。"""
    freq=numpy.zeros(169,dtype=float)
    for token in tokenlist:
        for label in expandtoken(token):
            freq[HANDINDEX[label]]=1.0
    return freq


def expandtoken(token):
    token=token.strip()
    if not token:
        return []
    if "-" in token:
        low,high=token.split("-",1)
        out=[]
        for label in HANDLIST:
            if len(label)==len(low) and label[0]==low[0] and label[-1]==low[-1]:
                out.append(label)
        keep=[]
        for label in out:
            if RANKS.index(label[1])<=RANKS.index(low[1]) and RANKS.index(label[1])>=RANKS.index(high[1]):
                keep.append(label)
        return keep
    plus=token.endswith("+")
    if plus:
        token=token[:-1]
    if len(token)==2 and token[0]==token[1]:
        if not plus:
            return [token]
        out=[]
        for i in range(RANKS.index(token[0])+1):
            out.append(RANKS[i]+RANKS[i])
        return out
    if len(token)!=3:
        raise SystemExit("看不懂的 token %r"%token)
    if not plus:
        return [token]
    out=[]
    for i in range(RANKS.index(token[1]),RANKS.index(token[0]),-1):
        out.append(token[0]+RANKS[i]+token[2])
    return out


def readgtorfi(source):
    """從 gtodata.js 讀 GTORFI（本檔的輸入，不是輸出）。"""
    start=source.index("let GTORFI=")
    depth=0
    i=source.index("{",start)
    while i<len(source):
        if source[i]=="{":
            depth=depth+1
        elif source[i]=="}":
            depth=depth-1
            if depth==0:
                break
        i=i+1
    block=source[start:i+1]
    out={}
    for match in re.finditer(r'"HE_(\w+?)_RFI_(\d+)BB_(\w+)"\s*:\s*\{(.*?)\}',block,re.S):
        raiselist=re.search(r'raise:\[([^\]]*)\]',match.group(4))
        if raiselist:
            out[(match.group(1),int(match.group(2)),match.group(3))]=re.findall(r'"([^"]+)"',raiselist.group(1))
    return out


# ---------------------------------------------------------------- 賽局樹
class Terminal(object):
    """終局。kind: fold / showdown / postflop。

    payoff 一律以「該玩家的淨籌碼變化」計：各自的底池份額扣掉自己的總投入
    （總投入含自己貼的盲注）。這樣兩邊加起來會等於未參與者留下的死錢，
    也就是零和條件 —— CFR 需要它成立。
    """

    def __init__(self,kind,pot,investone,investtwo,potkind,aggressor,aggressorip,spr=0.0):
        self.kind=kind
        self.pot=pot
        self.spr=spr                  # 翻後的 stack-to-pot：決定實現率能發揮多少
        self.investone=investone      # 開池方的總投入
        self.investtwo=investtwo      # 3bet 方的總投入
        self.potkind=potkind          # "srp" / "3bet"
        self.aggressor=aggressor      # 最後加注的是誰（1=開池方 2=3bet方）—— 係數屬於他
        self.aggressorip=aggressorip  # 加注方是否在位置上
        self.winner=0                 # kind=="fold" 時，1=開池方贏、2=3bet方贏


class Decision(object):
    def __init__(self,player,label,actionlist):
        self.player=player            # 1=開池方 2=3bet方
        self.label=label
        self.actionlist=actionlist    # [(動作名, 子節點)]
        self.regret=numpy.zeros((len(actionlist),169),dtype=float)
        self.strategysum=numpy.zeros((len(actionlist),169),dtype=float)

    def strategy(self):
        positive=numpy.maximum(self.regret,0.0)
        total=positive.sum(axis=0)
        out=numpy.empty_like(positive)
        good=total>1e-12
        out[:,good]=positive[:,good]/total[good]
        out[:,~good]=1.0/len(self.actionlist)
        return out

    def average(self):
        total=self.strategysum.sum(axis=0)
        out=numpy.empty_like(self.strategysum)
        good=total>1e-12
        out[:,good]=self.strategysum[:,good]/total[good]
        out[:,~good]=1.0/len(self.actionlist)
        return out


def buildtree(opener,threebettor,stack):
    """建樹並回傳根節點（3bet 方面對開池的決策）。"""
    sunkopener=sunkof(opener)
    sunkthreebettor=sunkof(threebettor)
    deadleft=DEAD-sunkopener-sunkthreebettor
    openeroop=isoop(opener,threebettor)

    opensize=min(SIZING["open"],stack)
    ratio=SIZING["threebetip"]
    if not openeroop:
        # 3bet 方在位置外（開池方 IP）→ 3bet 要更大
        ratio=SIZING["threebetoop"]
    threebetsize=min(opensize*ratio,stack)
    fourbetsize=min(threebetsize*SIZING["fourbet"],stack)

    # 加注方在不在位置上：開池方是 OOP 就代表 3bet 方在位置上。
    openerip=not openeroop
    threebettorip=openeroop

    def fold(winner,investone,investtwo):
        node=Terminal("fold",investone+investtwo+deadleft,investone,investtwo,"srp",winner,False)
        node.winner=winner
        return node

    def showdown(investone,investtwo,potkind,aggressor):
        aggressorip=openerip if aggressor==1 else threebettorip
        return Terminal("showdown",investone+investtwo+deadleft,investone,investtwo,
                        potkind,aggressor,aggressorip)

    def postflop(investone,investtwo,potkind,aggressor):
        aggressorip=openerip if aggressor==1 else threebettorip
        pot=investone+investtwo+deadleft
        behind=stack-max(investone,investtwo)
        spr=behind/pot if pot>0 else 0.0
        return Terminal("postflop",pot,investone,investtwo,potkind,aggressor,aggressorip,spr)

    # 開池方面對 5bet 全下
    versusfive=Decision(1,"vs5bet",[
        # 開池方棄牌給 5bet 時，他已經 4bet 到 fourbetsize —— 不是還停在 threebetsize。
        # 寫錯這個會讓棄牌成本少一半 → 4bet 變得太便宜 → 整棵樹的加注失控
        # （實測解出「面對 3bet 有 84.9% 4bet、面對 4bet 有 99.4% 5bet」）。
        ("fold",fold(2,fourbetsize,stack)),
        ("call",showdown(stack,stack,"3bet",2)),
    ])
    # 3bet 方面對 4bet
    versusfour=Decision(2,"vs4bet",[
        ("fold",fold(1,fourbetsize,threebetsize)),
        ("call",postflop(fourbetsize,fourbetsize,"3bet",1) if fourbetsize<stack else showdown(stack,stack,"3bet",1)),
        ("raise",versusfive),
    ])
    # 開池方面對 3bet
    versusthree=Decision(1,"vs3bet",[
        ("fold",fold(2,opensize,threebetsize)),
        ("call",postflop(threebetsize,threebetsize,"3bet",2) if threebetsize<stack else showdown(stack,stack,"3bet",2)),
        ("raise",versusfour),
    ])
    # 3bet 方面對開池（根）
    root=Decision(2,"vsopen",[
        ("fold",fold(1,opensize,sunkthreebettor)),
        ("call",postflop(opensize,opensize,"srp",1) if opensize<stack else showdown(stack,stack,"srp",1)),
        ("raise",versusthree),
    ])
    return root,openeroop


# ---------------------------------------------------------------- CFR
class Engine(object):
    def __init__(self,equity,avail,summary):
        self.equity=equity
        self.avail=avail
        self.availequity=avail*equity
        self.summary=summary

    def aggressorfactor(self,terminal):
        """最後加注方的 equity 實現率。依「底池型態 x 加注方在不在位置上」查表，**再依 SPR 縮放**。

        SPR 縮放是必要的：實現率的來源是翻後還能操作（位置、下注、棄牌權益）。
        **翻後沒錢了就沒有操作空間，實現率必然趨近 1.0（純攤牌）。**

        踩過：沒有這個縮放時，20bb 的 4bet 到 16.5 只剩 3.5bb 在後（SPR 0.1），
        卻照樣給加注方 8.5% 的加成 —— 無中生有的獎勵，解出「面對 3bet 有 95~98% 4bet」。

        線性內插到實測情境的 SPR（gtorealization.json 有記每個情境的 spr），
        超過就維持實測值不再外推。
        """
        if terminal.potkind=="3bet":
            base=self.summary["threebetaggressorip"] if terminal.aggressorip else self.summary["threebetaggressoroop"]
            reference=self.summary["threebetspr"]
        else:
            base=self.summary["srpaggressorip"] if terminal.aggressorip else self.summary["srpaggressoroop"]
            reference=self.summary["srpspr"]
        scale=terminal.spr/reference
        if scale>1.0:
            scale=1.0
        return 1.0+(base-1.0)*scale

    def terminalvalue(self,terminal,player,opponentreach):
        """回傳長度 169 的向量：該玩家每手牌在這個終局的反事實價值。"""
        weight=self.avail@opponentreach
        if terminal.kind=="fold":
            if terminal.winner==player:
                gain=terminal.pot-(terminal.investone if player==1 else terminal.investtwo)
            else:
                gain=-(terminal.investone if player==1 else terminal.investtwo)
            return weight*gain
        equityshare=self.availequity@opponentreach
        invest=terminal.investone if player==1 else terminal.investtwo
        if terminal.kind=="showdown":
            return equityshare*terminal.pot-weight*invest
        base=self.aggressorfactor(terminal)
        if player==terminal.aggressor:
            return equityshare*terminal.pot*base-weight*invest
        # 跟注方：由零和反推。加注方拿 base*eq_加注方，剩下全是跟注方的：
        #   跟注方份額 = 1 - base*(1-eq_跟注方) = (1-base) + base*eq_跟注方
        return (weight*(1.0-base)+equityshare*base)*terminal.pot-weight*invest

    def traverse(self,node,reachone,reachtwo,player):
        """回傳 player 在 node 的反事實價值向量。"""
        if isinstance(node,Terminal):
            opponentreach=reachtwo if player==1 else reachone
            return self.terminalvalue(node,player,opponentreach)
        strategy=node.strategy()
        childvalue=[]
        for index in range(len(node.actionlist)):
            name,child=node.actionlist[index]
            if node.player==1:
                childvalue.append(self.traverse(child,reachone*strategy[index],reachtwo,player))
            else:
                childvalue.append(self.traverse(child,reachone,reachtwo*strategy[index],player))
        stacked=numpy.stack(childvalue)
        value=(stacked*strategy).sum(axis=0)
        if node.player==player:
            node.regret=node.regret+(stacked-value)
            reach=reachone if player==1 else reachtwo
            node.strategysum=node.strategysum+strategy*reach
        return value


def collect(node,out):
    if isinstance(node,Decision):
        out.append(node)
        for name,child in node.actionlist:
            collect(child,out)


def collectterminal(node,out):
    if isinstance(node,Terminal):
        out.append(node)
        return
    for name,child in node.actionlist:
        collectterminal(child,out)


def checkzerosum(root,deadleft):
    """每個終局的兩方淨額相加必須等於未參與者留下的死錢。

    這是最便宜也最有效的建樹檢查：任何一個 invest / pot 寫錯都會破壞它。
    實測抓到「開池方棄牌給 5bet 時投入記成 threebetsize（實際是 fourbetsize）」——
    那個錯讓棄牌成本少一半、4bet 變得太便宜，整棵樹的加注失控，
    但畫面上只會看到「範圍很寬」，不會有任何錯誤訊息。
    """
    terminallist=[]
    collectterminal(root,terminallist)
    bad=[]
    for node in terminallist:
        if node.kind=="fold":
            if node.winner==1:
                netone=node.pot-node.investone
                nettwo=-node.investtwo
            else:
                netone=-node.investone
                nettwo=node.pot-node.investtwo
        else:
            # 攤牌／翻後：兩方份額相加為 1，所以淨額和 = pot - 兩方投入
            netone=node.pot*0.5-node.investone
            nettwo=node.pot*0.5-node.investtwo
        if abs(netone+nettwo-deadleft)>1e-9:
            bad.append((node.kind,node.pot,node.investone,node.investtwo,netone+nettwo))
    return bad


def solveone(engine,opener,threebettor,stack,openerrange):
    root,openeroop=buildtree(opener,threebettor,stack)
    nodelist=[]
    collect(root,nodelist)
    reachopener=openerrange*COMBO/TOTALCOMBO
    reachthreebettor=COMBO/TOTALCOMBO
    for step in range(ITERS):
        engine.traverse(root,reachopener,reachthreebettor,1)
        engine.traverse(root,reachopener,reachthreebettor,2)

    # 每個節點的「到達率」：只有真的走得到這裡的手才算數。
    # 沒有這一步的話，零到達率的手仍會因為 regret matching 收斂到最佳反應而混進輸出 ——
    # 實測會讓 K3o/K2o 出現在 5bet 清單裡（那些手根本不會 3bet）。
    strategymap={}
    for node in nodelist:
        strategymap[node.label]=node.average()
    reachmap={}

    def walkreach(node,reachone,reachtwo):
        if isinstance(node,Terminal):
            return
        reachmap[node.label]=reachone if node.player==1 else reachtwo
        strategy=strategymap[node.label]
        for index in range(len(node.actionlist)):
            name,child=node.actionlist[index]
            if node.player==1:
                walkreach(child,reachone*strategy[index],reachtwo)
            else:
                walkreach(child,reachone,reachtwo*strategy[index])

    walkreach(root,openerrange.copy(),numpy.ones(169,dtype=float))
    result={}
    for node in nodelist:
        result[node.label]={"strategy": strategymap[node.label],"reach": reachmap[node.label]}
    return result,root


# ---------------------------------------------------------------- 輸出
def tolist(strategy,reach,threshold=0.5,reachfloor=0.02):
    """該動作的範圍：走得到這個節點（reach>=reachfloor）且該動作頻率>=threshold 的手。"""
    out=[]
    for i in range(169):
        if reach[i]>=reachfloor and strategy[i]>=threshold:
            out.append(HANDLIST[i])
    return out


def main():
    print("gtopreflopcfr：尚未接上輸出，先確認求解本體")


if __name__=="__main__":
    main()
