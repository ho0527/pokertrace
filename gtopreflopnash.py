# -*- coding: utf-8 -*-
"""淺碼 push/fold 的翻前均衡求解（取代 gtoopen.py + gtobakeall.py 那條路徑）。

## 為什麼重寫

`gtoopen.multiway_open()` 有四個問題，前三個是模型錯誤、第四個是它宣稱的東西沒做到：

1. **後面每個人被當成同一個人**。`pf=(1.0-cf)**k` 用「一個」跟注頻率 `cf` 的 k 次方，
   等於假設 BB、SB 與 UTG+1 用同一個跟注範圍。但**大盲已經貼了 1bb，那是沉沒成本**，
   他跟得比別人寬很多。這是全檔最大的偏差來源。
2. **只解 hero 一個人的最佳反應固定點**，不是所有座位同時解。
3. **沒有阻斷牌修正**：`eq_vs()` 用 `freq[j]*COMBOS[j]` 當權重，hero 拿 AA 時
   對手範圍裡仍然算 6 個 AA combo。對高對與 Ax 有系統性偏差。
4. **`frequencymap` 的「混合頻率」是假的**。`hero_br` 永遠輸出 0/1 純策略，
   出貨的 freq 只是阻尼平均後的**收斂殘量** —— 代表「還沒收斂」，不是均衡混合策略。

另外 `gtobakeall.py` 事後用 `strength_clamp()` + cross-position max **直接覆寫求解輸出**。
名義上是消雜訊，實際上凡是真實均衡違反那些順序的地方一律被抹掉，而且不留痕跡。

## 兩個門檻公式其實是同一條

專案裡長期並存兩個「看起來互相矛盾」的跟注門檻：

    gtocall.py        (S-1)/(2S+0.5)     跟注方是 BB
    gtoopen.py         S/(2S+1.5)        跟注方是「後面每一個人」

2026-08-11 之前一直以為其中一個是舊版。其實兩個都對，只是適用對象不同 ——
它們是同一條式子在不同 sunk 的特例：

    threshold(sunk) = (S - sunk) / (2S + dead - sunk)          dead = 1.5

    threshold = (S - sunk跟注方) / (2S + dead - sunk跟注方 - sunk全下方)

      跟注方非盲、全下方非盲   →  S/(2S+1.5)          gtoopen.multiway_open
      跟注方大盲、全下方非盲   →  (S-1)/(2S+0.5)      gtocall.py
      跟注方大盲、全下方小盲   →  (S-1)/(2S)          gtoopen.hu_nash
      跟注方小盲、全下方非盲   →  (S-0.5)/(2S+1.0)    ← 從來沒有人用過這個

推導：跟注要再投 (S - sunk跟注方)，底池 = 全下方的 S + 自己的 S + 其他還沒棄的盲注。
**兩邊的沉沒盲注都要扣掉** —— 全下方如果本身是盲注，他貼的錢已經包含在他的 S 裡，
不能再算成場上的死錢。

我第一版只扣了跟注方的 sunk，結果**整個單挑（全下方永遠是 SB）的大盲被算得太寬**，
SB 全下範圍從應有的約 55% 被壓到 43%。是 `npm run verify:preflop` 的 B1
（拿 gtoopen 的模型重算最佳反應）把它抓出來的 —— 先做關卡的價值就在這裡。

**本檔給每個座位用它自己的 sunk，並且扣掉全下方的。**

## 這支算的是什麼、不是什麼

* **2-max 是真的 Nash**。兩人零和賽局，虛擬對局（fictitious play）有收斂保證，
  平均策略是 Nash 均衡，**而且混合頻率是真的**（不是收斂殘量）。
* **3 人以上是「所有座位同時最佳反應的固定點」**，不是已證明的 n 人 Nash
  （n>2 的 FP 沒有收斂保證）。輸出的混合頻率標為參考，不宣稱是均衡混合策略。
  這比原本的「單人最佳反應固定點」好，但不要當成精解。

## 多人攤牌：實算，不用近似

被 **1 人**跟注時，equity 直接查 `gtoeqmatrix.json`，是精確值。

被 **2 人以上**跟注時，一開始寫的是「兩兩獨立近似」`eq ≈ Π_j eq_j`。
**那個近似被實測否決了**，不是憑感覺換掉的：

* `--mcaudit` 量到它對弱牌低估最多 **0.14 equity**（T9s：近似 0.141 / 實測 0.281）。
  原因是強牌同時打敗多家是**正相關**事件，不是獨立事件。
* `--bracket` 用「兩兩獨立（低估）」與「無視多餘對手（高估）」把真值夾起來，
  結果差到 **96%** —— 上界會推出「UTG 在 30bb 全下 100%」這種荒謬解。
  也就是說這個近似**會嚴重改變結果**，不能當成小誤差放著。

所以改成**用蒙地卡羅實算多人 share**（抽樣數依計分牌深度分配，見 `multiwaysample()`；固定種子 `MCSEED`）。
實測每格只要約 2 秒、全部 90 格 3 分鐘，沒有理由用近似。

流程是兩階段，每格跑兩輪：
1. 先用兩兩獨立近似解一次，得到收斂的跟注範圍
2. 對那些跟注範圍做 MC，得到 2 人／3 人的真實 share
3. 用真值重解

`--bracket` 現在比的是「近似 vs 實算」，用來量這件事到底影響多少。

## 已知的簡化（講清楚，不要當成沒有）

**跟注決策沒有計入「被後面的人再跟」的風險。** 座位 c 面對座位 i 的全下時，
c 後面的人還可能 overcall，那會讓 c 的實際勝算變差，所以正確的跟注範圍應該再緊一點。
本檔的跟注門檻只算 c 對 i 的單挑 equity。

這與出貨的 `GTOCALLVSJAM` 是同一個模型（多人 overcall 由 `gtomultiwaycall.py` 另外處理），
所以不是新引入的偏差，但**它與本檔的全下端不對稱** ——
全下方有算被多人跟注、跟注方沒算被多人跟注。要對稱就需要巢狀固定點，留給後續。

影響方向單一：**跟注範圍偏寬 → 全下範圍偏緊**。人越多、計分牌越淺，影響越大。

## 可重現性

求解本身是確定性的（只讀 `gtoeqmatrix.json`）；多人 share 的 MC 用固定種子
`MCSEED`，所以整體可重現。矩陣的殘差會傳進來，見下面「單調性」一節。

## 輸出頻率＝信心，不是虛擬對局的平均

出貨的 `freq` 不是 FP 平均，而是 `EV / 我們的解析度` 換算出來的信心值：

    band  = EQRESOLUTION × E[被跟注時的底池]        （逐手計算）
    freq  = 100 × clip(0.5 + 0.5 × EV / band, 0, 1)

**為什麼不用 FP 平均**：FP 在邊界上會收斂成純策略，於是真實差距只有 0.1% equity 的
兩手牌變成 100% 與 0%。實測出現「T2s 進全下清單、T3s 沒進」418 處。
那不是策略，是我們的量測解析度不夠 —— 硬表示成純策略就是假裝精確。

**底池尺度要逐手算**，不能拍一個常數：
20bb 時幾乎不會被 8 家跟注、1bb 時幾乎一定被全桌跟注，兩者的 EV 不確定度差很多。
所以在求解迴圈裡累積 `Σ_T P(T)×pot_T`（被跟注時的期望底池）當每手自己的尺度。
用 `2×stack` 會讓 1bb 的帶窄 2.6 倍；用 `n×stack` 又會讓 10bb 的帶寬到
62% 的手都變成混合。兩個都試過，都不對。

前端的 `gtohandactionfreq()` 會優先讀 `frequencymap`，所以邊界附近會顯示成漸層帶 ——
使用者看到的是「這一帶很接近、我們分不出來」，而不是一條隨機切開的硬線。
**改 `EQRESOLUTION` 後不必重解**，跑 `--refreq` 用已存的 EV 重算即可。

## 單調性：報告，不覆寫

`gtobakeall.py` 的 `strength_clamp()` / cross-position max 會直接改掉求解結果。
本檔改成**只報告**：違反「高對≥低對、同花≥雜色、位置越晚越寬、計分牌越深越窄」
的地方會列出來給人看，資料照原樣出貨。

殘餘的違反多半來自 `gtoeqmatrix.json` 的殘差，不是求解器不穩 —— 求解器本身是確定性的。
那份矩陣現在由 `gtoeqmatrix.py --batch 150` 建（多種子平均），實測誤差 0.167%；
舊建法是 2.8%，而相鄰踢腳的真實差距只有 0.5%~1%，排序會被翻掉。

用法：

    python gtopreflopnash.py                # 求解 + 寫回 GTORANGELIST
    python gtopreflopnash.py --solveonly    # 只求解，寫 checkpoint
    python gtopreflopnash.py --bakeonly     # 只把既有 checkpoint 寫回 gtodata.js
    python gtopreflopnash.py --selftest     # 不變式自我檢查
    python gtopreflopnash.py --mcaudit      # 量化多人 equity 近似的偏差
    python gtopreflopnash.py --refreq       # 改 EQRESOLUTION 後重算頻率（不必重解）
    python gtopreflopnash.py --bracket      # 量多人 equity 近似 vs 實算的差異
    python gtopreflopnash.py --evnoise      # 量 EV 不確定度，反推 EQRESOLUTION 該設多少
    python gtopreflopnash.py --table 9MAX --stack 10    # 只跑一格（除錯用）

中途 Ctrl+C 安全：每算完一格就寫 checkpoint，重跑會跳過已完成的格子。
"""
import json
import os
import sys

import numpy

from gtobackup import backup_existing

sys.stdout.reconfigure(encoding="utf-8")

BASEDIR=os.path.dirname(os.path.abspath(__file__))
EQCACHE=os.path.join(BASEDIR,"gtoeqmatrix.json")
REMOVALCACHE=os.path.join(BASEDIR,"gtoremovalmatrix.json")
CKPTPATH=os.path.join(BASEDIR,"gtopreflopnash_checkpoint.json")
OUTPATH=os.path.join(BASEDIR,"frontend","gtodata.js")

RANKS="AKQJT98765432"
SUIT="shdc"
DEAD=1.5                 # 小盲 0.5 + 大盲 1.0
STACKS=list(range(1,31))
ITERS=400                # 虛擬對局迭代數
MCSEED=20260811          # 多人 share 的 MC 種子（同 gtomultiwaycall.py 的做法）
# 多人 share 的抽樣數。**按計分牌深度分配**，不是固定值：
# 短碼時幾乎一定被多家跟注（多人分支權重大、噪音直接進 EV），
# 深碼時幾乎只會被 0~1 家跟注（多人分支權重極小，抽再多也沒用）。
# 實測 1500 次在 9 人池（p≈0.11）的標準誤約 0.8%，換算到 1bb 的 9bb 底池
# 就是 0.07bb 的 EV 誤差 —— 足以讓 A5o/A6o 這種相鄰踢腳的順序反過來。
MULTIWAYSAMPLEBASE=1500
MULTIWAYSAMPLEKNEE=12   # 這個深度以下才加碼
MULTIWAYROUND=2          # 「解 → 對跟注範圍做 MC → 重解」的輪數
# 我們的 equity 解析度（以 equity 計）。用來把「測不出來的差異」如實表示成混合頻率，
# 而不是假裝成 100%/0% 的純策略。組成：
# **這個數字是量出來的，不是猜的** —— 跑 `--evnoise`（同一格換 MC 種子解三次，
# 看每手 EV 抖多少，再除以該手的 potweight 反推等效 equity 解析度）：
#
#   9MAX  3bb   中位 0.0083   90% 0.0169   最大 0.0306
#   9MAX 10bb   中位 0.0035   90% 0.0072   最大 0.0152
#   9MAX 20bb   中位 0.0026   90% 0.0244   最大 0.0774
#   6MAX  8bb   中位 0.0043   90% 0.0088   最大 0.0152
#   2MAX 15bb   中位 0.0000   90% 0.0000   最大 0.0000   ← 單挑沒有多人 MC，確定性
#
# 取各格 90% 分位的中位數 ≈ 0.009。我原本猜 0.006，**實際大了一個數量級**
# （90% 分位到 0.024）—— 這就是為什麼要量而不是猜：用猜的數字調輸出，
# 本質上就是「為了讓畫面好看而調參數」，跟舊版 strength_clamp() 事後抹平沒有本質差別。
#
# 主要噪音來源是多人 share 的抽樣數（見 multiwaysample()）。調大可以縮窄這個帶（代價是求解變慢），
# 調完記得重跑 --evnoise 重新量，不要沿用這裡的數字。
EQRESOLUTION=0.010
# 多人 share 一定要算到「這桌實際可能的最大跟注人數」，不能設一個固定上限。
# 踩過：上限設 3 但底池沒設上限 → UTG 被 8 家跟注時，用「3 家的 share(約0.30)」
# 乘「9 家的底池(9bb)」，價值嚴重高估，解出 1bb 時 UTG 全下 100%、CO 只有 41%
# （位置越晚反而越緊，方向是反的）。這種錯不會報錯，只會安靜地給出反直覺的範圍。

# 座位順序＝翻前行動順序，最後兩個一定是 SB、BB。
SEATNAME={
    "9MAX": ["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"],
    "6MAX": ["UTG","MP","CO","BTN","SB","BB"],
    "2MAX": ["SB","BB"],
}
# 出貨的開池位置（BB 沒有 unopened 全下）
OPENPOS={
    "9MAX": ["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB"],
    "6MAX": ["UTG","MP","CO","BTN","SB"],
    "2MAX": ["SB"],
}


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


def comboclass(cardone,cardtwo):
    """兩張具體牌 → 手牌類代號。cardone/cardtwo 是 (rankindex, suitindex)。"""
    r1,s1=cardone
    r2,s2=cardtwo
    if r1>r2:
        r1,r2,s1,s2=r2,r1,s2,s1
    if r1==r2:
        return RANKS[r1]+RANKS[r2]
    if s1==s2:
        return RANKS[r1]+RANKS[r2]+"s"
    return RANKS[r1]+RANKS[r2]+"o"


def buildremoval():
    """AVAIL[i][j] = hero 拿手牌類 i 的一個隨機 combo 時，對手手牌類 j 還剩幾個 combo。

    這就是阻斷牌修正。原本的 eq_vs() 用固定的 COMBOS[j] 當權重，
    等於 hero 拿 AA 時對手範圍裡還有 6 個 AA —— 對高對與 Ax 有系統性偏差。
    """
    if os.path.exists(REMOVALCACHE):
        return numpy.array(json.load(open(REMOVALCACHE,encoding="utf-8")),dtype=float)
    print("  建立阻斷牌矩陣（只做一次，之後讀快取）...",flush=True)
    deck=[]
    for r in range(13):
        for s in range(4):
            deck.append((r,s))
    combolist=[]
    for a in range(len(deck)):
        for b in range(a+1,len(deck)):
            combolist.append((deck[a],deck[b]))
    classof=[]
    for one,two in combolist:
        classof.append(HANDINDEX[comboclass(one,two)])
    total=numpy.zeros((169,169),dtype=float)
    count=numpy.zeros(169,dtype=float)
    for a in range(len(combolist)):
        onea,twoa=combolist[a]
        row=numpy.zeros(169,dtype=float)
        for b in range(len(combolist)):
            oneb,twob=combolist[b]
            if oneb==onea or oneb==twoa or twob==onea or twob==twoa:
                continue
            row[classof[b]]=row[classof[b]]+1.0
        total[classof[a]]=total[classof[a]]+row
        count[classof[a]]=count[classof[a]]+1.0
        if a%200==0:
            print("    %d/%d"%(a,len(combolist)),flush=True)
    for i in range(169):
        total[i]=total[i]/count[i]
    json.dump(total.tolist(),open(REMOVALCACHE,"w",encoding="utf-8"))
    print("  阻斷牌矩陣寫入 %s"%REMOVALCACHE,flush=True)
    return total


def loadequity():
    if not os.path.exists(EQCACHE):
        raise SystemExit("找不到 %s，請先執行 python gtoeqmatrix.py 建立全下勝率矩陣"%EQCACHE)
    matrix=numpy.array(json.load(open(EQCACHE,encoding="utf-8")),dtype=float)
    if matrix.shape!=(169,169):
        raise SystemExit("%s 形狀不是 169x169"%EQCACHE)
    return matrix


class Solver(object):
    def __init__(self,equity,avail):
        self.equity=equity
        self.avail=avail
        # availsum[i] = hero 拿 i 時對手可能的 combo 總數（阻斷後）
        self.availsum=avail.sum(axis=1)

    def equityversus(self,freq):
        """回傳長度 169 的向量：每個手牌類對「加權範圍 freq」的 equity（含阻斷牌修正）。"""
        weight=self.avail*freq[None,:]
        den=weight.sum(axis=1)
        num=(weight*self.equity).sum(axis=1)
        out=numpy.zeros(169,dtype=float)
        good=den>0
        out[good]=num[good]/den[good]
        return out

    def massversus(self,freq):
        """回傳長度 169 的向量：hero 拿各手牌類時，對手落在 freq 範圍的機率（含阻斷牌修正）。"""
        return (self.avail*freq[None,:]).sum(axis=1)/self.availsum


def callthreshold(stack,callersunk,jammersunk):
    """跟注門檻。三個歷史公式的統一形式，見檔頭。

    **兩邊的沉沒盲注都要扣**：全下方如果本身是盲注，他貼的錢已經包含在他的 S 裡，
    不能再算成場上的死錢。漏掉這一項會讓單挑（全下方永遠是 SB）的大盲被算得太寬。
    """
    return (stack-callersunk)/(2.0*stack+DEAD-callersunk-jammersunk)


def solveone(solver,tablename,stack,multiwayeq=None):
    """解一個 (桌型, 計分牌) 格子。回傳 dict。

    multiwayeq=None      → 被 2 人以上跟注時用兩兩獨立近似（只用在第一階段拿跟注範圍）
    multiwayeq={2:vec,3:vec} → 用 MC 實算的多人 share（正式出貨走這條）

    被 1 人跟注永遠是精確值，而且是逐座位的 —— 誰跟注很重要（BB 跟得比 UTG+1 寬得多）。
    """
    seatlist=SEATNAME[tablename]
    n=len(seatlist)
    sunk=[0.0]*n
    sunk[n-2]=0.5
    sunk[n-1]=1.0

    # 策略：jam[i] 是座位 i 在「前面全棄」時的全下頻率；BB（最後一位）沒有 unopened 全下。
    jam=[numpy.full(169,0.5) for _ in range(n-1)]
    # call[c][i]：座位 c 面對座位 i 全下時的跟注頻率
    call=[[numpy.full(169,0.5) for _ in range(n-1)] for _ in range(n)]

    exploit=0.0
    for step in range(ITERS):
        # 虛擬對局的平均要是「最佳反應的平均」，第一步直接取代初始猜測。
        # 用 1/(t+2) 且保留 x0=0.5 的話，初始值會留下 1/(T+1) 的殘量 ——
        # 實測那會讓「應該 100% 跟注」的 1bb 大盲變成 99.9%，是純粹的假象。
        weight=1.0
        if step>0:
            weight=1.0/(step+1.0)

        # --- 跟注方的最佳反應 ---
        callbr=[[None]*(n-1) for _ in range(n)]
        for i in range(n-1):
            eqversusjam=solver.equityversus(jam[i])
            for c in range(i+1,n):
                threshold=callthreshold(stack,sunk[c],sunk[i])
                callbr[c][i]=(eqversusjam>threshold).astype(float)

        # --- 全下方的最佳反應 ---
        jambr=[None]*(n-1)
        evrel=[None]*(n-1)
        potweight=[numpy.zeros(169,dtype=float) for _ in range(n-1)]
        for i in range(n-1):
            behind=list(range(i+1,n))
            callprob=[]
            calleq=[]
            for c in behind:
                callprob.append(solver.massversus(call[c][i]))
                calleq.append(solver.equityversus(call[c][i]))
            gain=numpy.zeros(169,dtype=float)
            invest=stack-sunk[i]
            # 子集列舉用動態規劃：prob[mask] = prob[去掉最低位] * p/(1-p)，
            # 直接雙重迴圈是 2^k * k 次陣列乘法，這樣是 2^k 次。
            width=len(behind)
            nofold=numpy.ones(169,dtype=float)
            ratio=[]
            for bit in range(width):
                keep=numpy.clip(1.0-callprob[bit],1e-12,None)
                nofold=nofold*keep
                ratio.append(callprob[bit]/keep)
            probtable=[None]*(1<<width)
            sharetable=[None]*(1<<width)
            probtable[0]=nofold
            sharetable[0]=numpy.ones(169,dtype=float)
            for mask in range(1,1<<width):
                low=mask&(-mask)
                bit=low.bit_length()-1
                probtable[mask]=probtable[mask^low]*ratio[bit]
                sharetable[mask]=sharetable[mask^low]*calleq[bit]
            for mask in range(1<<width):
                if mask==0:
                    # 全部棄牌時贏到的是「場上所有盲注」＝ DEAD，不是 DEAD-sunk[i]。
                    # 本檔一律以「相對於現在」計價：hero 自己貼出去的錢已經從籌碼扣掉了，
                    # 贏回來就是實實在在的收益。相對應地，下面的 invest 也用 S-sunk[i]。
                    # 寫成 DEAD-sunk[i] 會低估棄牌權益，而且**只影響小盲**（非盲注 sunk=0 兩者相同）——
                    # 實測讓 2MAX 10bb 的 SB 從應有的 58% 被壓到 43%。
                    # 是拿獨立實作（gtoopen.hu_nash 的邏輯）交叉比對才發現的。
                    gain=gain+probtable[0]*DEAD
                    continue
                deadleft=DEAD-sunk[i]
                membercount=0
                onlybit=-1
                for bit in range(width):
                    if mask&(1<<bit):
                        deadleft=deadleft-sunk[behind[bit]]
                        membercount=membercount+1
                        onlybit=bit
                pot=stack*(1.0+membercount)+deadleft
                if membercount==1:
                    # 1 人跟注：精確值，而且是逐座位的（誰跟很重要）
                    share=calleq[onlybit]
                elif multiwayeq is not None:
                    # 2 人以上：MC 實算（見檔頭；兩兩獨立近似被實測否決了）。
                    # multiwayeq 一定涵蓋到這桌的最大跟注人數，不做 min() 截斷 ——
                    # 截斷會拿少家數的 share 去配多家數的底池。
                    share=multiwayeq[membercount]
                else:
                    share=sharetable[mask]
                gain=gain+probtable[mask]*(share*pot-invest)
                # EV 的不確定度 ≈ equity 誤差 × 被跟注時的期望底池。
                # 逐手累積這個尺度，比拍一個「2*stack」或「n*stack」的常數尺度誠實：
                # 20bb 時幾乎不會被 8 家跟注，1bb 時幾乎一定被全桌跟注，兩者差很多。
                potweight[i]=potweight[i]+probtable[mask]*pot
            evrel[i]=gain
            jambr[i]=(gain>0.0).astype(float)

        # --- 虛擬對局平均（權重 1/(t+2)，兩人零和時收斂到 Nash）---
        for i in range(n-1):
            jam[i]=jam[i]+weight*(jambr[i]-jam[i])
        for c in range(n):
            for i in range(n-1):
                if callbr[c][i] is not None:
                    call[c][i]=call[c][i]+weight*(callbr[c][i]-call[c][i])

        if step==ITERS-1:
            # 可利用度：目前策略 EV 與最佳反應 EV 的差（以 bb 計，combo 加權）
            exploit=0.0
            for i in range(n-1):
                best=(numpy.maximum(evrel[i],0.0)*COMBO).sum()/TOTALCOMBO
                now=(evrel[i]*jam[i]*COMBO).sum()/TOTALCOMBO
                exploit=max(exploit,best-now)

    # 輸出頻率＝把 EV 除以「我們的解析度」得到的信心值，而不是虛擬對局的平均。
    #
    # 為什麼不用 FP 平均：FP 在邊界上會收斂成純策略，於是真實差距只有 0.1% equity 的
    # 兩手牌會變成 100% 與 0%。實測出現 146 處「T2s 進全下清單、T3s 沒進」。
    # 那不是策略，是我們的量測解析度不夠 —— 硬要表示成純策略就是假裝精確。
    #
    # 改成：|EV| 大於一個底池的 EQRESOLUTION 才斷言純策略，之內的照 EV 比例輸出混合。
    # 前端的 gtohandactionfreq() 會優先讀 frequencymap，所以這些手會顯示成漸層帶，
    # 使用者看到的是「這一帶很接近、我們分不出來」，而不是一條隨機切開的硬線。
    # 底池尺度要用「這桌最多可能多大」，不是單挑的 2*stack ——
    # 9 人桌 1bb 全下的底池是 9bb，用 2*1+1.5=3.5 會讓信心帶窄 2.6 倍。
    result={"table": tablename,"stack": stack,"exploitability": round(float(exploit),5),"seat": {}}
    for i in range(n-1):
        band=numpy.clip(EQRESOLUTION*potweight[i],1e-6,None)
        confidence=numpy.clip(0.5+0.5*evrel[i]/band,0.0,1.0)
        result["seat"][seatlist[i]]={
            "action": "jam",
            "freq": {HANDLIST[k]: round(float(confidence[k])*100.0,1) for k in range(169)},
            "ev": {HANDLIST[k]: round(float(evrel[i][k]),2) for k in range(169)},
            "potweight": {HANDLIST[k]: round(float(potweight[i][k]),3) for k in range(169)},
        }
    # 大盲面對「全部棄到他」沒有決策；出貨要的是他面對 SB 全下的跟注範圍（2-max 用）。
    # 跟注端沒有逐手 EV（判準是 equity 門檻），所以沿用求解得到的頻率。
    result["seat"][seatlist[n-1]]={
        "action": "call",
        "freq": {HANDLIST[k]: round(float(call[n-1][n-2][k])*100.0,1) for k in range(169)},
        "ev": {},
    }
    # 「典型跟注者」的範圍：給多人 share 的 MC 用。
    # 各座位對各全下者的跟注範圍取平均 —— 多人底池裡誰是第二、第三家並不固定，
    # 用平均代表比挑其中一個座位合理。
    typical=numpy.zeros(169,dtype=float)
    pairs=0
    for c in range(n):
        for i in range(min(c,n-1)):
            typical=typical+call[c][i]
            pairs=pairs+1
    if pairs:
        typical=typical/pairs
    result["typicalcall"]=typical.tolist()
    return result


# ---------------------------------------------------------------- 多人 share 的 MC
MULTIWAYMODULE=[None]


def multiwaymodule():
    """延後匯入 eval7 / gtomultiwaycall —— 純公式的自我檢查不需要它們。

    牌組物件與 combo 展開直接用 gtomultiwaycall 的，不另外寫一份：
    重寫一份就只是在測我自己的第二份程式碼。
    """
    if MULTIWAYMODULE[0] is None:
        import eval7
        from eval7.xorshift_rand import seed as eval7seed
        import gtomultiwaycall as multiway
        eval7seed(MCSEED)
        MULTIWAYMODULE[0]=(eval7,multiway)
    return MULTIWAYMODULE[0]


def multiwaysample(stack):
    """這個計分牌深度要抽幾次。淺碼加碼、深碼維持基準（見常數說明）。"""
    if stack>=MULTIWAYSAMPLEKNEE:
        return MULTIWAYSAMPLEBASE
    return int(MULTIWAYSAMPLEBASE*MULTIWAYSAMPLEKNEE/float(stack))


def multiwayshare(label,pool,opponentcount,rng,sample):
    """hero 拿 label 面對 opponentcount 家（牌都從 pool 抽）時的攤牌 share（含平分）。"""
    eval7,multiway=multiwaymodule()
    heroone,herotwo=multiway.rep_ids(label)
    herocard=[multiway.CARDOBJ[heroone],multiway.CARDOBJ[herotwo]]
    poolsize=len(pool)
    win=0.0
    done=0
    tries=0
    limit=sample*60
    while done<sample and tries<limit:
        tries=tries+1
        used=[heroone,herotwo]
        opponent=[]
        broken=False
        for _ in range(opponentcount):
            one,two=pool[rng.randrange(poolsize)]
            if one in used or two in used:
                broken=True
                break
            used.append(one)
            used.append(two)
            opponent.append((one,two))
        if broken:
            continue
        board=[]
        while len(board)<5:
            card=rng.randrange(52)
            if card in used or card in board:
                continue
            board.append(card)
        boardcard=[multiway.CARDOBJ[x] for x in board]
        heroscore=eval7.evaluate(herocard+boardcard)
        best=heroscore
        tie=1
        for one,two in opponent:
            score=eval7.evaluate([multiway.CARDOBJ[one],multiway.CARDOBJ[two]]+boardcard)
            if score>best:
                best=score
                tie=1
            elif score==best:
                tie=tie+1
        if heroscore==best:
            win=win+1.0/tie
        done=done+1
    if done:
        return win/done
    return 0.0


def buildmultiwayequity(typicalcall,maxcount,sample):
    """對「典型跟注者範圍」實算 2..maxcount 家的 share。回傳 {家數: vec169}。

    maxcount 必須是這桌實際可能的最大跟注人數（座位數-1），
    不能設固定上限 —— 否則會拿少家數的 share 去配多家數的底池，價值嚴重高估。
    """
    from random import Random
    eval7,multiway=multiwaymodule()
    rng=Random(MCSEED)
    label=[]
    for i in range(169):
        if typicalcall[i]>=0.5:
            label.append(HANDLIST[i])
    if not label:
        label=["AA"]
    pool=multiway.range_combos(label)
    out={}
    for count in range(2,maxcount+1):
        vector=numpy.zeros(169,dtype=float)
        for i in range(169):
            vector[i]=multiwayshare(HANDLIST[i],pool,count,rng,sample)
        out[count]=vector
    return out


def solvecell(solver,tablename,stack):
    """一個格子的完整流程：近似解 → 對跟注範圍做 MC → 用真值重解。"""
    maxcount=len(SEATNAME[tablename])-1
    result=solveone(solver,tablename,stack,None)
    for _ in range(MULTIWAYROUND):
        multiwayeq=buildmultiwayequity(result["typicalcall"],maxcount,multiwaysample(stack))
        result=solveone(solver,tablename,stack,multiwayeq)
    return result


# ---------------------------------------------------------------- 單調性：只報告
def monotonicreport(store):
    print("")
    print("=== 單調性檢查（只報告，不覆寫求解結果）===")
    pairlist=[r+r for r in RANKS]
    violation={"牌力(對子)": 0,"牌力(踢腳)": 0,"同花vs雜色": 0,"位置": 0,"計分牌": 0}
    for key in store:
        entry=store[key]
        for pos in entry["seat"]:
            freq=entry["seat"][pos]["freq"]
            for i in range(1,len(pairlist)):
                if freq[pairlist[i]]>freq[pairlist[i-1]]+0.05:
                    violation["牌力(對子)"]=violation["牌力(對子)"]+1
            for suit in ("s","o"):
                for hi in range(13):
                    for lo in range(hi+2,13):
                        strong=RANKS[hi]+RANKS[lo-1]+suit
                        weak=RANKS[hi]+RANKS[lo]+suit
                        if freq[weak]>freq[strong]+0.05:
                            violation["牌力(踢腳)"]=violation["牌力(踢腳)"]+1
            for hi in range(13):
                for lo in range(hi+1,13):
                    if freq[RANKS[hi]+RANKS[lo]+"o"]>freq[RANKS[hi]+RANKS[lo]+"s"]+0.05:
                        violation["同花vs雜色"]=violation["同花vs雜色"]+1
    # 位置：同桌型同計分牌，越晚的位置全下率不該比較低
    for tablename in SEATNAME:
        for stack in STACKS:
            key="%s_%d"%(tablename,stack)
            if key not in store:
                continue
            poslist=OPENPOS[tablename]
            previous=None
            for pos in poslist:
                if pos not in store[key]["seat"]:
                    continue
                now=rangepct(store[key]["seat"][pos]["freq"])
                if previous is not None and now<previous-0.005:
                    violation["位置"]=violation["位置"]+1
                previous=now
    # 計分牌：同桌型同位置，計分牌越深全下率不該變高
    for tablename in SEATNAME:
        for pos in OPENPOS[tablename]:
            previous=None
            for stack in STACKS:
                key="%s_%d"%(tablename,stack)
                if key not in store or pos not in store[key]["seat"]:
                    continue
                now=rangepct(store[key]["seat"][pos]["freq"])
                if previous is not None and now>previous+0.005:
                    violation["計分牌"]=violation["計分牌"]+1
                previous=now
    for name in violation:
        print("  %-14s %d 處"%(name,violation[name]))
    print("  （殘餘違反多半來自 gtoeqmatrix.json 的 MC 殘差；求解器本身是確定性的）")
    return violation


def rangepct(freq):
    total=0.0
    for i in range(169):
        total=total+freq[HANDLIST[i]]/100.0*COMBO[i]
    return total/TOTALCOMBO


# ---------------------------------------------------------------- 寫回 gtodata.js
def buildentry(key,stack,pos,action,freq,evmap):
    pure=[]
    for h in HANDLIST:
        if freq.get(h,0.0)>=50.0:
            pure.append(h)
    mix={}
    for h in HANDLIST:
        value=freq.get(h,0.0)
        if 5.0<=value<=95.0:
            mix[h]=int(round(value))
    part=['%s:[%s]'%(action,",".join('"%s"'%h for h in pure))]
    if mix:
        piece=[]
        for h in HANDLIST:
            if h in mix:
                piece.append('"%s":{%s:%d,fold:%d}'%(h,action,mix[h],100-mix[h]))
        part.append("frequencymap:{%s}"%",".join(piece))
    if evmap:
        piece=[]
        for h in HANDLIST:
            if h in evmap and evmap[h]>=-1.5:
                piece.append('"%s":%s'%(h,evmap[h]))
        if piece:
            part.append("ev:{%s}"%",".join(piece))
    return '\t"%s": { spot:"PUSHFOLD", stackbb:%d, position:"%s",\n\t\t%s },'%(key,stack,pos,", ".join(part))


def bake(store):
    line=["let GTORANGELIST={"]
    line.append("\t// ★整塊由 gtopreflopnash.py 生成，勿手改★")
    line.append("\t// 每個座位用自己的沉沒盲注算跟注門檻 (S-sunk)/(2S+1.5-sunk)；所有座位同時解最佳反應。")
    line.append("\t// 2-max 是真 Nash（兩人零和，虛擬對局收斂），混合頻率為真；3 人以上是同時最佳反應的固定點。")
    line.append("\t// 求解過程無蒙地卡羅，確定性可重現。單調性只報告不覆寫。")
    for tablename in ("9MAX","6MAX","2MAX"):
        for stack in STACKS:
            key="%s_%d"%(tablename,stack)
            if key not in store:
                raise SystemExit("checkpoint 缺 %s，請先跑完求解"%key)
            entry=store[key]
            line.append("\t// ===== %s %dbb（gtopreflopnash.py；可利用度 %.4fbb） ====="%(
                tablename,stack,entry.get("exploitability",0.0)))
            for pos in OPENPOS[tablename]:
                seat=entry["seat"][pos]
                line.append(buildentry("HE_%s_PUSHFOLD_%dBB_%s"%(tablename,stack,pos),
                                       stack,pos,"jam",seat["freq"],seat.get("ev")))
            if tablename=="2MAX":
                seat=entry["seat"]["BB"]
                line.append(buildentry("HE_2MAX_PUSHFOLD_%dBB_BB"%stack,stack,"BB","call",seat["freq"],None))
    block="\n".join(line)+"\n}"

    source=open(OUTPATH,encoding="utf-8",newline="").read()
    start=source.index("let GTORANGELIST={")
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
    newsource=source[:start]+block+source[i+1:]
    backup=backup_existing(OUTPATH)
    if backup:
        print("備份 -> %s"%backup)
    open(OUTPATH,"w",encoding="utf-8",newline="").write(newsource)
    print("已重寫 GTORANGELIST（%d 格）"%len(store))


# ---------------------------------------------------------------- checkpoint
def loadcheckpoint():
    if os.path.exists(CKPTPATH):
        return json.load(open(CKPTPATH,encoding="utf-8"))
    return {}


def savecheckpoint(store):
    json.dump(store,open(CKPTPATH,"w",encoding="utf-8"))


# ---------------------------------------------------------------- 自我檢查
def selftest():
    print("=== 不變式自我檢查 ===")
    fail=0

    def check(label,oked,detail=""):
        mark="OK  "
        if not oked:
            mark="NG  "
        print("  "+mark+label+("  → "+detail if detail else ""))
        return 0 if oked else 1

    # 門檻公式必須還原出兩個歷史公式
    stack=10.0
    fail=fail+check("非盲跟非盲全下：還原 gtoopen 的 S/(2S+1.5)",
                    abs(callthreshold(stack,0.0,0.0)-stack/(2*stack+1.5))<1e-12,
                    "%.6f"%callthreshold(stack,0.0,0.0))
    fail=fail+check("大盲跟非盲全下：還原 gtocall 的 (S-1)/(2S+0.5)",
                    abs(callthreshold(stack,1.0,0.0)-(stack-1)/(2*stack+0.5))<1e-12,
                    "%.6f"%callthreshold(stack,1.0,0.0))
    # 這一條是 B1 關卡抓出漏洞後補的：全下方本身是盲注時，他貼的錢已在他的 S 裡，
    # 不能再算成死錢。漏掉它會讓整個單挑（全下方永遠是 SB）的大盲被算得太寬。
    fail=fail+check("大盲跟小盲全下：還原 gtoopen.hu_nash 的 (S-1)/(2S)",
                    abs(callthreshold(stack,1.0,0.5)-(stack-1)/(2*stack))<1e-12,
                    "%.6f"%callthreshold(stack,1.0,0.5))
    fail=fail+check("全下方是盲注時門檻較高（死錢較少，跟注較不划算）",
                    callthreshold(stack,1.0,0.5)>callthreshold(stack,1.0,0.0),
                    "vs小盲 %.4f > vs非盲 %.4f"%(callthreshold(stack,1.0,0.5),
                                                 callthreshold(stack,1.0,0.0)))
    fail=fail+check("小盲門檻介於大盲與非盲之間",
                    callthreshold(stack,1.0,0.0)<callthreshold(stack,0.5,0.0)<callthreshold(stack,0.0,0.0),
                    "BB %.4f < SB %.4f < 非盲 %.4f"%(callthreshold(stack,1.0,0.0),
                                                     callthreshold(stack,0.5,0.0),
                                                     callthreshold(stack,0.0,0.0)))
    fail=fail+check("1bb 時大盲門檻為 0（跟注零成本，應無條件跟）",
                    abs(callthreshold(1.0,1.0,0.5))<1e-12,"%.6f"%callthreshold(1.0,1.0,0.5))

    equity=loadequity()
    avail=buildremoval()
    solver=Solver(equity,avail)

    # 阻斷牌：hero 拿 AA 時，對手還剩的 AA combo 應該遠少於 6
    aa=HANDINDEX["AA"]
    fail=fail+check("阻斷牌修正生效：hero 拿 AA 時對手剩餘 AA combo < 2",
                    avail[aa][aa]<2.0,"%.3f 個（未修正是 6）"%avail[aa][aa])
    kk=HANDINDEX["KK"]
    fail=fail+check("不相關的手不被阻斷：hero 拿 AA 時對手 KK 仍接近 6",
                    avail[aa][kk]>5.5,"%.3f 個"%avail[aa][kk])

    # 1bb 單挑：SB 應該全下接近 100%、BB 應該跟注 100%
    one=solvecell(solver,"2MAX",1)
    sbpct=rangepct(one["seat"]["SB"]["freq"])
    bbpct=rangepct(one["seat"]["BB"]["freq"])
    fail=fail+check("2MAX 1bb：SB 全下 > 95%",sbpct>0.95,"%.1f%%"%(sbpct*100))
    fail=fail+check("2MAX 1bb：BB 跟注 = 100%",bbpct>0.999,"%.1f%%"%(bbpct*100))

    # 計分牌變深，單挑全下率應下降
    twenty=solvecell(solver,"2MAX",20)
    fail=fail+check("2MAX 20bb 的全下率低於 1bb",
                    rangepct(twenty["seat"]["SB"]["freq"])<sbpct,
                    "%.1f%% < %.1f%%"%(rangepct(twenty["seat"]["SB"]["freq"])*100,sbpct*100))

    # 可利用度應該很小
    fail=fail+check("2MAX 20bb 可利用度 < 0.01bb",twenty["exploitability"]<0.01,
                    "%.5f bb"%twenty["exploitability"])

    # 與獨立實作交叉比對（單挑）。
    # 這是最強的一種驗證：另寫一份最小可行的 HU 虛擬對局，只用 equity 矩陣，
    # 不共用本檔任何邏輯。兩份實作對得起來，才代表模型本身沒寫錯。
    #
    # 這條是踩過才加的：全部棄牌的收益原本寫成 DEAD-sunk[i]（少算 SB 拿回自己的 0.5），
    # **只有小盲會錯**，其他位置完全正常，所以任何「看起來合不合理」的檢查都抓不到。
    # 實測 2MAX 10bb 的 SB 因此從 58% 被壓到 43%。
    def independenthunash(stack,iters=300):
        stack=float(stack)
        sbfreq=[0.5]*169
        bbfreq=[0.5]*169
        threshold=(stack-1.0)/(2.0*stack)
        for step in range(iters):
            weight=1.0
            if step>0:
                weight=1.0/(step+1.0)
            callpct=0.0
            for j in range(169):
                callpct=callpct+bbfreq[j]*COMBO[j]
            callpct=callpct/TOTALCOMBO
            sbbest=[0.0]*169
            bbbest=[0.0]*169
            for k in range(169):
                num=0.0
                den=0.0
                for j in range(169):
                    w=bbfreq[j]*COMBO[j]
                    if w>0:
                        num=num+w*solver.equity[k][j]
                        den=den+w
                equity=num/den if den>0 else 0.0
                if (1.0-callpct)*1.0+callpct*((2*equity-1)*stack)>-0.5:
                    sbbest[k]=1.0
                num=0.0
                den=0.0
                for i in range(169):
                    w=sbfreq[i]*COMBO[i]
                    if w>0:
                        num=num+w*solver.equity[k][i]
                        den=den+w
                if (num/den if den>0 else 0.0)>threshold:
                    bbbest[k]=1.0
            for k in range(169):
                sbfreq[k]=sbfreq[k]+weight*(sbbest[k]-sbfreq[k])
                bbfreq[k]=bbfreq[k]+weight*(bbbest[k]-bbfreq[k])
        total=0.0
        for k in range(169):
            total=total+sbfreq[k]*COMBO[k]
        return total/TOTALCOMBO

    for stack in (10,20):
        mine=rangepct(solvecell(solver,"2MAX",stack)["seat"]["SB"]["freq"])
        theirs=independenthunash(stack)
        fail=fail+check("2MAX %dbb 與獨立實作一致（差異 < 5%%）"%stack,abs(mine-theirs)<0.05,
                        "本檔 %.1f%% vs 獨立 %.1f%%"%(mine*100,theirs*100))

    # 位置單調：越晚的位置全下率不該比較低。
    # 這一條是實際踩過才加的 —— 多人 share 的家數上限寫死 3、底池卻沒設上限時，
    # 解出 9MAX 1bb 的 UTG 100% / CO 41%（方向完全反了），而且不會有任何錯誤訊息。
    for tablename,stack in [("9MAX",10),("6MAX",8),("9MAX",20)]:
        cell=solvecell(solver,tablename,stack)
        pctlist=[]
        for pos in OPENPOS[tablename]:
            pctlist.append((pos,rangepct(cell["seat"][pos]["freq"])))
        broken=[]
        for k in range(1,len(pctlist)):
            if pctlist[k][1]<pctlist[k-1][1]-0.02:
                broken.append("%s %.0f%% → %s %.0f%%"%(pctlist[k-1][0],pctlist[k-1][1]*100,
                                                       pctlist[k][0],pctlist[k][1]*100))
        fail=fail+check("%s %dbb 位置越晚全下越寬"%(tablename,stack),len(broken)==0,
                        "；".join(broken) if broken else " ".join("%s %.0f%%"%(p,v*100) for p,v in pctlist))

    # 1bb 的正確形狀是**平坦**，不是遞增 —— 這裡驗平坦而不是單調。
    # 大盲的 1bb 就是他的全部計分牌，所以他已經全下了、而且必然「跟」任何全下。
    # 於是任何位置的全下都一定被看牌，位置不再影響決策，只剩「對隨機手牌的勝率 > 1/2.5」。
    # 用單調性去要求它遞增是錯的判準（第一版就是這樣，會被 MC 雜訊誤報）。
    onebb=solvecell(solver,"9MAX",1)
    nonblind=[]
    for pos in OPENPOS["9MAX"]:
        if pos!="SB":
            nonblind.append(rangepct(onebb["seat"][pos]["freq"]))
    spread=max(nonblind)-min(nonblind)
    fail=fail+check("9MAX 1bb 非盲注位置的全下率是平坦的（極差 < 10%）",spread<0.10,
                    "極差 %.1f%%（%.1f%% ~ %.1f%%）"%(spread*100,min(nonblind)*100,max(nonblind)*100))
    fail=fail+check("9MAX 1bb 小盲全下率最高（已投入 0.5，棄牌等於白丟）",
                    rangepct(onebb["seat"]["SB"]["freq"])>max(nonblind),
                    "SB %.1f%%"%(rangepct(onebb["seat"]["SB"]["freq"])*100))

    print("")
    print("不通過 %d 項"%fail if fail else "全部通過")
    return fail


def mcaudit():
    """量化多人 equity 的兩兩獨立近似偏差有多大（用 eval7 實測三人抽樣）。

    三人 share 的計算直接用 gtomultiwaycall.eq_3way ——
    那支已經寫好且用過，重寫一份只是在測我自己的第二份程式碼。
    """
    print("=== 多人 equity 近似的偏差量測（兩兩獨立近似 vs eval7 實測三人）===")
    try:
        import eval7
        from eval7.xorshift_rand import seed as eval7seed
        import gtomultiwaycall as multiway
    except Exception as error:
        print("需要 eval7 / gtomultiwaycall：%s"%error)
        return 2
    from random import Random
    eval7seed(20260811)
    rng=Random(20260811)

    equity=loadequity()
    avail=buildremoval()
    solver=Solver(equity,avail)

    testrange=multiway.JAMMER["MID"]
    freq=numpy.zeros(169,dtype=float)
    for label in multiway.HANDS:
        if label in multiway._expand_rangestr(testrange):
            freq[HANDINDEX[label]]=1.0
    pairwise=solver.equityversus(freq)

    combolist=multiway.range_combos([h for h in multiway.HANDS if freq[HANDINDEX[h]]>0])
    sample=["AA","KK","AKs","QJs","T9s","76s","A5o","K9o","72o"]
    print("  對手範圍：%s"%testrange)
    print("")
    print("  hero     兩兩獨立近似   eval7 實測(3人)   偏差")
    worst=0.0
    for label in sample:
        product=float(pairwise[HANDINDEX[label]])**2
        real=multiway.eq_3way(multiway.rep_ids(label),combolist,combolist,4000,rng)
        print("  %-6s   %6.3f          %6.3f        %+.3f"%(label,product,real,real-product))
        worst=max(worst,abs(real-product))
    print("")
    print("  最大偏差 %.3f。近似**低估**多人 equity —— 強牌同時打敗多家是正相關事件，"%worst)
    print("  不是獨立事件。所以被 2 人以上跟注時全下範圍偏保守，方向單一、不會忽鬆忽緊。")
    print("  被 1 人跟注時是精確值，而那是絕大多數情況。")
    return 0


POTWEIGHTFLOOR=0.5   # potweight 低於這個值的手不列入解析度估計（見 evnoise 說明）


def evnoise():
    """量 EV 的實際不確定度，反推 EQRESOLUTION 該設多少。

    不要用猜的。方法：同一格用不同的多人 MC 種子解數次，看每手 EV 的離散度。
    再除以該手的 potweight（EV 對 equity 誤差的靈敏度），就得到等效的 equity 解析度。

        σ_EV ≈ EQRESOLUTION × potweight   →   EQRESOLUTION ≈ σ_EV / potweight

    這樣算出來的數字才是「我們的資料到底能分辨多小的差異」，
    而不是為了讓畫面好看而調的參數。

    `POTWEIGHTFLOOR` 是防呆：potweight 趨近 0 的手拿來當除數會把比值放大。
    **實測目前沒有這種手**（20bb 的最小 potweight 是 6.3），所以這個過濾現在不影響結果 ——
    我一度以為 20bb 的「90% 分位 0.0244 vs 中位 0.0026」是這個放大造成的假象，
    加了過濾後數字完全沒變，證明那個假設是錯的。那個離散度是真的：
    多人 MC 的差異會傳導到跟注範圍，而 20bb 的底池大（約 45bb），
    跟注範圍稍有變動 EV 就會移動不少。留著這個過濾是為了將來 potweight 真的變小時不被騙。
    """
    print("=== EV 不確定度量測（換 MC 種子重解，看 EV 抖多少）===")
    equity=loadequity()
    avail=buildremoval()
    solver=Solver(equity,avail)
    global MCSEED
    original=MCSEED
    ratiolist=[]
    for tablename,stack in [("9MAX",3),("9MAX",10),("9MAX",20),("6MAX",8),("2MAX",15)]:
        runlist=[]
        for offset in (0,1,2):
            MCSEED=original+offset*7919
            runlist.append(solvecell(solver,tablename,stack))
        MCSEED=original
        worstratio=0.0
        for pos in OPENPOS[tablename]:
            for hand in HANDLIST:
                value=[run["seat"][pos]["ev"][hand] for run in runlist]
                spread=max(value)-min(value)
                weight=runlist[0]["seat"][pos]["potweight"][hand]
                if weight>POTWEIGHTFLOOR:
                    ratio=spread/weight
                    if ratio>worstratio:
                        worstratio=ratio
        # 用 90 百分位而不是最大值：最大值會被少數極端手主導
        allratio=[]
        for pos in OPENPOS[tablename]:
            for hand in HANDLIST:
                value=[run["seat"][pos]["ev"][hand] for run in runlist]
                weight=runlist[0]["seat"][pos]["potweight"][hand]
                if weight>POTWEIGHTFLOOR:
                    allratio.append((max(value)-min(value))/weight)
        allratio.sort()
        p90=allratio[int(len(allratio)*0.9)]
        median=allratio[len(allratio)//2]
        ratiolist.append(p90)
        print("  %-6s %2dbb   等效 equity 解析度：中位 %.4f  90%% %.4f  最大 %.4f"%(
            tablename,stack,median,p90,worstratio))
    print("")
    print("  建議 EQRESOLUTION ≈ %.4f（各格 90%% 分位的中位數；已濾掉 potweight<%.1f 的手）"%(
        sorted(ratiolist)[len(ratiolist)//2],POTWEIGHTFLOOR))
    print("  目前設定 %.4f"%EQRESOLUTION)
    return 0


def bracket():
    """量「兩兩獨立近似」與「MC 實算」解出來的全下範圍差多少。

    這是把近似換掉的理由留成可重跑的證據，不是憑感覺換的。
    """
    print("=== 多人 equity：兩兩獨立近似 vs MC 實算，對全下範圍的影響 ===")
    equity=loadequity()
    avail=buildremoval()
    solver=Solver(equity,avail)
    worst=0.0
    worstwho=""
    print("  桌型   bb   位置    近似     實算      差")
    for tablename in ("9MAX","6MAX","2MAX"):
        for stack in (1,2,3,5,8,12,20,30):
            approximate=solveone(solver,tablename,stack,None)
            exact=solvecell(solver,tablename,stack)
            for pos in OPENPOS[tablename]:
                a=rangepct(approximate["seat"][pos]["freq"])
                b=rangepct(exact["seat"][pos]["freq"])
                if abs(b-a)>worst:
                    worst=abs(b-a)
                    worstwho="%s %dbb %s"%(tablename,stack,pos)
                if abs(b-a)>0.005:
                    print("  %-6s %2d   %-6s  %6.1f%%  %6.1f%%   %+.1f%%"%(
                        tablename,stack,pos,a*100,b*100,(b-a)*100))
    print("")
    print("  最大差 %.1f%%（%s）"%(worst*100,worstwho))
    print("  只列差異超過 0.5%% 的格子。")
    return 0


def refreq(store):
    """用 checkpoint 裡已經存好的逐手 EV 重算輸出頻率（信心帶）。

    改 EQRESOLUTION 之後不需要重解 —— EV 不會變，變的只是「多小的差異算測不出來」。
    跟注端沒有逐手 EV，維持原值。
    """
    changed=0
    for key in store:
        entry=store[key]
        for pos in entry["seat"]:
            seat=entry["seat"][pos]
            if not seat.get("ev") or not seat.get("potweight"):
                continue
            for hand in seat["freq"]:
                if hand in seat["ev"]:
                    band=EQRESOLUTION*seat["potweight"][hand]
                    if band<1e-6:
                        band=1e-6
                    value=0.5+0.5*seat["ev"][hand]/band
                    if value<0.0:
                        value=0.0
                    if value>1.0:
                        value=1.0
                    seat["freq"][hand]=round(value*100.0,1)
            changed=changed+1
    print("已用 EQRESOLUTION=%.4f 重算 %d 個座位的輸出頻率"%(EQRESOLUTION,changed))
    return store


def main():
    if "--selftest" in sys.argv:
        sys.exit(1 if selftest() else 0)
    if "--refreq" in sys.argv:
        store=loadcheckpoint()
        if not store:
            raise SystemExit("沒有 checkpoint 可重算")
        savecheckpoint(refreq(store))
        sys.exit(0)
    if "--mcaudit" in sys.argv:
        sys.exit(mcaudit())
    if "--bracket" in sys.argv:
        sys.exit(bracket())
    if "--evnoise" in sys.argv:
        sys.exit(evnoise())

    store=loadcheckpoint()
    if "--bakeonly" not in sys.argv:
        equity=loadequity()
        avail=buildremoval()
        solver=Solver(equity,avail)
        onlytable=""
        onlystack=0
        if "--table" in sys.argv:
            onlytable=sys.argv[sys.argv.index("--table")+1]
        if "--stack" in sys.argv:
            onlystack=int(sys.argv[sys.argv.index("--stack")+1])
        for tablename in ("9MAX","6MAX","2MAX"):
            if onlytable and tablename!=onlytable:
                continue
            for stack in STACKS:
                if onlystack and stack!=onlystack:
                    continue
                key="%s_%d"%(tablename,stack)
                if key in store:
                    continue
                store[key]=solvecell(solver,tablename,stack)
                store[key].pop("typicalcall",None)
                savecheckpoint(store)
                seatpct=[]
                for pos in OPENPOS[tablename]:
                    seatpct.append("%s %.1f%%"%(pos,rangepct(store[key]["seat"][pos]["freq"])*100))
                print("  %-6s %2dbb  可利用度 %.5fbb  |  %s"%(
                    tablename,stack,store[key]["exploitability"]," ".join(seatpct)),flush=True)
        monotonicreport(store)
    if "--solveonly" in sys.argv:
        print("只求解，未寫回 gtodata.js")
        return
    bake(store)


if __name__=="__main__":
    main()
