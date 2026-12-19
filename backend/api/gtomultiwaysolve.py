"""
多人翻後求解（2～6 人，每個人都真的做決策，不再有「背景跟隨」）。

做法：
1. 每位玩家的 combo 依「這個牌面上對隨機手牌的勝率」分成 B 組（bucket），組數依人數縮小，
   讓聯合張量 B^N 維持在幾千～一萬多格。
2. 蒙地卡羅抽樣：依各家翻前帶來的權重抽 combo（不衝突）＋ 隨機發完剩下的公牌，
   累積「各組合出現機率 J」與「每一種攤牌人組合下每個人分到的底池比例」。
3. 單一條街的下注樹（過牌 / 下注各尺寸 / 跟注 / 蓋牌 / 一次加注），終局＝攤牌或只剩一人。
4. 以組為單位跑向量化 CFR+（線性平均）；每個 combo 的策略＝它所在那一組的策略。

這是近似解：同組的牌打法相同、三人以上沒有 Nash 收斂保證。下一條街由前端把各家沿路的頻率乘上去再送一次。
"""
import itertools
import random
import time
import eval7
import numpy as np

RANKS="23456789TJQKA"
SUITS="cdhs"
ALLCARDS=[r+s for r in RANKS for s in SUITS]
CARDOBJ={c: eval7.Card(c) for c in ALLCARDS}
RANKORDER="AKQJT98765432"
BUCKETBYPLAYER={2: 50, 3: 24, 4: 12, 5: 7, 6: 5}
SAMPLECOUNT=300000
PILOTCOUNT=150
TIMEBUDGET=45.0


def canonlabel(c1,c2):
	r1=c1[0]
	r2=c2[0]
	s1=c1[1]
	s2=c2[1]
	if RANKORDER.index(r1)>RANKORDER.index(r2):
		r1,r2,s1,s2=r2,r1,s2,s1
	if r1==r2:
		return r1+r2
	if s1==s2:
		return r1+r2+"s"
	return r1+r2+"o"


def expandrange(rangestr,boardset):
	out=[]
	for hand in eval7.HandRange(rangestr).hands:
		(a,b),weight=hand
		ca=str(a)
		cb=str(b)
		if ca not in boardset and cb not in boardset:
			out.append((ca,cb))
	return out


def combweight(raw,combolist):
	# 權重可以是 169 格（{"55": 0.4}）或 combo（{"5s5h": 0.4}）；沒給＝全部 1
	weight=np.ones(len(combolist))
	if isinstance(raw,dict) and raw:
		for index in range(len(combolist)):
			a,b=combolist[index]
			value=raw.get(a+b)
			if value is None:
				value=raw.get(b+a)
			if value is None:
				value=raw.get(canonlabel(a,b))
			if value is None:
				value=0
			weight[index]=min(max(float(value),0.0),1.0)
	return weight


def handstrength(combolist,board,rng):
	# 每個 combo 對隨機一手牌、隨機發完公牌的勝率（分組用）
	boardset=set(board)
	deck=[c for c in ALLCARDS if c not in boardset]
	boardobj=[CARDOBJ[c] for c in board]
	need=5-len(board)
	strength=np.zeros(len(combolist))
	for index in range(len(combolist)):
		a,b=combolist[index]
		rest=[c for c in deck if c!=a and c!=b]
		score=0.0
		for k in range(PILOTCOUNT):
			draw=rng.sample(rest,2+need)
			runout=[CARDOBJ[c] for c in draw[2:]]
			mine=eval7.evaluate([CARDOBJ[a],CARDOBJ[b]]+boardobj+runout)
			theirs=eval7.evaluate([CARDOBJ[draw[0]],CARDOBJ[draw[1]]]+boardobj+runout)
			if mine>theirs:
				score=score+1.0
			elif mine==theirs:
				score=score+0.5
		strength[index]=score/PILOTCOUNT
	return strength


def bucketof(strength,weight,bucketcount):
	# 依權重分位數切組：每組的權重總量大致相同
	order=np.argsort(strength)
	cumulative=np.cumsum(weight[order])
	total=cumulative[-1] if len(cumulative) else 0
	bucket=np.zeros(len(strength),dtype=int)
	if total>0:
		position=np.minimum((cumulative-weight[order]*0.5)/total*bucketcount,bucketcount-1)
		bucket[order]=position.astype(int)
	return bucket


def samplejoint(playerlist,board,bucketcount,rng):
	"""抽樣得到 J（各組合機率）與 share[mask][p]（攤牌人組合 mask 下，p 分到底池的比例）。"""
	count=len(playerlist)
	shape=tuple([bucketcount]*count)
	cells=bucketcount**count
	boardset=set(board)
	boardobj=[CARDOBJ[c] for c in board]
	need=5-len(board)
	deck=[c for c in ALLCARDS if c not in boardset]
	probability=[]
	for player in playerlist:
		w=player["weight"]
		probability.append(w/w.sum())
	npr=np.random.default_rng(rng.randint(0,10**9))
	picklist=[npr.choice(len(player["combo"]),size=SAMPLECOUNT,p=probability[i]) for i,player in enumerate(playerlist)]
	maskcount=1<<count
	joint=np.zeros(cells)
	sharesum=np.zeros((maskcount,count,cells))
	strides=[bucketcount**(count-1-i) for i in range(count)]
	start=time.time()
	used=0
	for s in range(SAMPLECOUNT):
		if s%2000==0 and time.time()-start>TIMEBUDGET*0.35:
			break
		cardset=set()
		holelist=[]
		conflicted=False
		flat=0
		for i in range(count):
			a,b=playerlist[i]["combo"][picklist[i][s]]
			if a in cardset or b in cardset:
				conflicted=True
			cardset.add(a)
			cardset.add(b)
			holelist.append((a,b))
			flat=flat+playerlist[i]["bucket"][picklist[i][s]]*strides[i]
		if not conflicted:
			runoutcard=[]
			while len(runoutcard)<need:
				card=deck[rng.randrange(len(deck))]
				if card not in cardset and card not in runoutcard:
					runoutcard.append(card)
			runout=[CARDOBJ[c] for c in runoutcard]
			score=[eval7.evaluate([CARDOBJ[a],CARDOBJ[b]]+boardobj+runout) for a,b in holelist]
			joint[flat]=joint[flat]+1
			for mask in range(3,maskcount):
				best=-1
				for i in range(count):
					if mask>>i&1 and score[i]>best:
						best=score[i]
				winnerlist=[i for i in range(count) if mask>>i&1 and score[i]==best]
				if len(winnerlist)>0:
					part=1.0/len(winnerlist)
					for i in winnerlist:
						sharesum[mask,i,flat]=sharesum[mask,i,flat]+part
			used=used+1
	share=np.zeros_like(sharesum)
	nonzero=joint>0
	for mask in range(3,maskcount):
		for i in range(count):
			share[mask,i,nonzero]=sharesum[mask,i,nonzero]/joint[nonzero]
	if joint.sum()>0:
		joint=joint/joint.sum()
	return joint.reshape(shape),share.reshape((maskcount,count)+shape),used


def buildtree(count,pot,stack,betfraclist,raisemult,seatlist):
	"""單一條街的 N 人下注樹。節點：{"type":"act"|"end", ...}；名稱依序 m0, m1…"""
	nodelist=[]

	def addnode(node):
		node["name"]="m"+str(len(nodelist))
		nodelist.append(node)
		return node

	def build(active,contribution,currentbet,raisecount,pending,lastlabel):
		activecount=sum(active)
		if activecount<=1:
			return addnode({"type": "end","active": list(active),"contribution": list(contribution),"pot": pot+sum(contribution)})
		actor=None
		while pending and actor is None:
			candidate=pending[0]
			if active[candidate] and contribution[candidate]<stack:
				actor=candidate
			else:
				pending=pending[1:]
		if actor is None:
			return addnode({"type": "end","active": list(active),"contribution": list(contribution),"pot": pot+sum(contribution)})
		node=addnode({"type": "act","player": actor,"seat": seatlist[actor],"actions": [],"children": [],"label": lastlabel})
		rest=pending[1:]
		tocall=currentbet-contribution[actor]
		optionlist=[]
		if tocall<=0:
			optionlist.append(("check",None))
			for fraction in betfraclist:
				amount=round(fraction*(pot+sum(contribution)),2)
				optionlist.append(("bet"+str(int(round(fraction*100))),min(amount,stack)))
		else:
			optionlist.append(("fold",None))
			optionlist.append(("call",None))
			if raisecount<1 and raisemult>1 and currentbet<stack:
				optionlist.append(("raise",min(round(currentbet*raisemult,2),stack)))
		seenamount={}
		for name,amount in optionlist:
			if amount is not None:
				key=round(amount,2)
				if key in seenamount:
					continue
				seenamount[key]=True
				if amount>=stack:
					name="allin"
			nextactive=list(active)
			nextcontribution=list(contribution)
			nextbet=currentbet
			nextraise=raisecount
			nextpending=list(rest)
			if name=="fold":
				nextactive[actor]=False
			elif name=="call":
				nextcontribution[actor]=min(currentbet,stack)
			elif name!="check":
				nextcontribution[actor]=amount
				nextbet=amount
				if currentbet>0:
					nextraise=raisecount+1
				nextpending=[]
				for step in range(1,count):
					other=(actor+step)%count
					if nextactive[other]:
						nextpending.append(other)
			child=build(nextactive,nextcontribution,nextbet,nextraise,nextpending,name)
			node["actions"].append(name)
			node["children"].append(child)
		return node

	root=build([True]*count,[0.0]*count,0.0,0,list(range(count)),"")
	return root,nodelist


def solve(playerlist,board,pot,stack,betfraclist,raisemult,iteration,seed=0):
	rng=random.Random(seed)
	count=len(playerlist)
	bucketcount=BUCKETBYPLAYER[count]
	for player in playerlist:
		strength=handstrength(player["combo"],board,rng)
		player["bucket"]=bucketof(strength,player["weight"],bucketcount)
	joint,share,used=samplejoint(playerlist,board,bucketcount,rng)
	seatlist=[player["seat"] for player in playerlist]
	root,nodelist=buildtree(count,pot,stack,betfraclist,raisemult,seatlist)
	shape=tuple([bucketcount]*count)
	# 終局報酬：每人 = 分到的底池 - 這條街自己投入（翻前已在底池裡的當沉沒）
	for node in nodelist:
		if node["type"]=="end":
			payoff=np.zeros((count,)+shape)
			activelist=[i for i in range(count) if node["active"][i]]
			if len(activelist)==1:
				payoff[activelist[0]]=node["pot"]
			else:
				mask=0
				for i in activelist:
					mask=mask|(1<<i)
				for i in activelist:
					payoff[i]=share[mask,i]*node["pot"]
			for i in range(count):
				payoff[i]=payoff[i]-node["contribution"][i]
			node["payoff"]=payoff
		else:
			node["regret"]=np.zeros((bucketcount,len(node["actions"])))
			node["strategysum"]=np.zeros((bucketcount,len(node["actions"])))
			node["cfv"]=np.zeros((bucketcount,len(node["actions"])))
			node["reachsum"]=np.zeros(bucketcount)

	def axisshape(player):
		value=[1]*count
		value[player]=bucketcount
		return tuple(value)

	def currentstrategy(node):
		positive=np.maximum(node["regret"],0.0)
		total=positive.sum(axis=1,keepdims=True)
		uniform=np.full_like(positive,1.0/positive.shape[1])
		return np.where(total>0,positive/np.where(total>0,total,1.0),uniform)

	def traverse(node,reachlist,weightiteration):
		if node["type"]=="end":
			return node["payoff"]
		player=node["player"]
		strategy=currentstrategy(node)
		other=joint.copy()
		for i in range(count):
			if i!=player:
				other=other*reachlist[i].reshape(axisshape(i))
		sumaxis=tuple([i for i in range(count) if i!=player])
		value=np.zeros((count,)+shape)
		cfvlist=[]
		for a in range(len(node["actions"])):
			childreach=list(reachlist)
			childreach[player]=reachlist[player]*strategy[:,a]
			childvalue=traverse(node["children"][a],childreach,weightiteration)
			value=value+childvalue*strategy[:,a].reshape(axisshape(player))
			cfvlist.append((other*childvalue[player]).sum(axis=sumaxis))
		cfv=np.stack(cfvlist,axis=1)
		nodevalue=(cfv*strategy).sum(axis=1,keepdims=True)
		node["regret"]=np.maximum(node["regret"]+cfv-nodevalue,0.0)
		node["strategysum"]=node["strategysum"]+weightiteration*reachlist[player][:,None]*strategy
		node["cfv"]=node["cfv"]+weightiteration*cfv
		node["reachsum"]=node["reachsum"]+weightiteration*(other.sum(axis=sumaxis))
		return value

	start=time.time()
	done=0
	for t in range(1,iteration+1):
		if time.time()-start<TIMEBUDGET:
			startreach=[np.ones(bucketcount) for i in range(count)]
			traverse(root,startreach,float(t))
			done=t
	return root,nodelist,bucketcount,used,done


def nodeoutput(node,player):
	total=node["strategysum"].sum(axis=1,keepdims=True)
	uniform=np.full_like(node["strategysum"],1.0/node["strategysum"].shape[1])
	average=np.where(total>0,node["strategysum"]/np.where(total>0,total,1.0),uniform)
	cells={}
	weightsum={}
	evsum={}
	combos={}
	reach=np.where(node["reachsum"]>0,node["reachsum"],1.0)
	evbucket=node["cfv"]/reach[:,None]
	for index in range(len(player["combo"])):
		if player["weight"][index]>0:
			a,b=player["combo"][index]
			bucket=player["bucket"][index]
			strategy=average[bucket]
			combos[a+b]=[int(round(float(value)*100)) for value in strategy]
			label=canonlabel(a,b)
			w=player["weight"][index]
			if label not in cells:
				cells[label]=np.zeros(len(strategy))
				evsum[label]=np.zeros(len(strategy))
				weightsum[label]=0.0
			cells[label]=cells[label]+w*strategy
			evsum[label]=evsum[label]+w*evbucket[bucket]
			weightsum[label]=weightsum[label]+w
	celloutput={}
	evoutput={}
	for label in cells:
		celloutput[label]=[int(round(float(value)*100/float(weightsum[label]))) for value in cells[label]]
		evoutput[label]=[round(float(value)/float(weightsum[label]),2) for value in evsum[label]]
	return average,{"cells": celloutput,"combos": combos,"ev": evoutput}


def solverequest(data):
	"""data：board、players=[{seat, range, weight}]（翻後行動順序）、pot、stack、betsizes、raise、iters。"""
	board=[str(c) for c in (data.get("board") or []) if c]
	boardset=set(board)
	if len(board)<3 or len(board)>5 or len(boardset)!=len(board):
		raise ValueError("board")
	for card in board:
		if card not in CARDOBJ:
			raise ValueError("board")
	playerlist=[]
	for item in (data.get("players") or []):
		combolist=expandrange(str(item.get("range") or ""),boardset)
		weight=combweight(item.get("weight"),combolist)
		keep=[i for i in range(len(combolist)) if weight[i]>0]
		combolist=[combolist[i] for i in keep]
		weight=weight[keep]
		if not combolist:
			raise ValueError("range")
		playerlist.append({"seat": str(item.get("seat") or ""),"combo": combolist,"weight": weight})
	if len(playerlist)<2 or len(playerlist)>6:
		raise ValueError("players")
	pot=float(data.get("pot") or 0)
	stack=float(data.get("stack") or 0)
	if pot<=0:
		raise ValueError("pot")
	if stack<=0:
		stack=pot*10
	betfraclist=data.get("betsizes") or [0.66]
	betfraclist=sorted(set(round(float(f),3) for f in betfraclist if 0<float(f)<=3))[:3]
	if not betfraclist:
		raise ValueError("betsizes")
	raisemult=3.0
	if data.get("raise") is False:
		raisemult=1.0
	iteration=max(50,min(int(data.get("iters") or 300),600))
	root,nodelist,bucketcount,used,done=solve(playerlist,board,pot,stack,betfraclist,raisemult,iteration)
	nodes={}
	for node in nodelist:
		if node["type"]=="act":
			player=playerlist[node["player"]]
			average,output=nodeoutput(node,player)
			children={}
			for a in range(len(node["actions"])):
				child=node["children"][a]
				edge={"to": None}
				if child["type"]=="act":
					edge["to"]=child["name"]
				else:
					activeseatlist=[playerlist[i]["seat"] for i in range(len(playerlist)) if child["active"][i]]
					edge["pot"]=round(float(child["pot"]),2)
					edge["stack"]=round(float(stack-max(child["contribution"])),2)
					edge["active"]=activeseatlist
				children[node["actions"][a]]=edge
			output["player"]=node["seat"]
			output["seat"]=node["seat"]
			output["actions"]=node["actions"]
			output["children"]=children
			nodes[node["name"]]=output
	startweight={}
	for player in playerlist:
		item={}
		for index in range(len(player["combo"])):
			a,b=player["combo"][index]
			item[a+b]=round(float(player["weight"][index]),4)
		startweight[player["seat"]]=item
	return {
		"multiway": True,
		"board": board,
		"pot": pot,
		"stack": stack,
		"betsizes": betfraclist,
		"raise": raisemult>1,
		"iters": done,
		"bucket": bucketcount,
		"sample": used,
		"root": nodelist[0]["name"],
		"seats": [player["seat"] for player in playerlist],
		"ranges": {player["seat"]: str(next((item.get("range") for item in data.get("players") if str(item.get("seat"))==player["seat"]),"")) for player in playerlist},
		"startweight": startweight,
		"nodes": nodes
	}
