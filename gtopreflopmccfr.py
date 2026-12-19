# -*- coding: utf-8 -*-
"""以外部抽樣 CFR+、重要性校正平均策略與條件 RFI traversal 求解翻前至河牌。"""
import json
import itertools
import gzip
import math
import os
import random
import shutil
import sqlite3
import tempfile
import time
from collections import OrderedDict
from array import array

import gtopreflopgame as game
import gtopreflopstate as statecore
import gtopreflopabstract as abstractcore
from gtopreflopconfig import MAXSOLVERCPUFRACTION,MAXSOLVERPRIVATEBYTES,MAXSOLVERRSSBYTES,MINAVAILABLECOMMITBYTES,MINAVAILABLEDISKBYTES,MINAVAILABLEMEMORYBYTES,SOLVERNAME,SOLVERVERSION,SolverResourceLimitError,available_commit_memory,process_private_memory,psutil


LEGACYSOLVERNAME="external-sampling-mccfr-plus-action-baseline-own-reach-uniform-time-average-cyclic-combo-stratified-perfect-recall"
LEGACYSIMPLEAVERAGESOLVERNAME="external-sampling-mccfr-plus-action-baseline-next-player-opponent-node-average-cyclic-combo-stratified-perfect-recall"
BASELINEDECAY=0.5
DEFAULTCHECKPOINT="gtopreflopmccfr_checkpoint.jsonl.gz"
CHECKPOINTFORMAT="PREFLOP-CHECKPOINT-JSONL-27"
CHECKPOINTCHUNK=100
MAXINFORMATIONSETCOUNT=300000
MAXDISKINFORMATIONSETCOUNT=10000000
MAXNODECACHECOUNT=50000
MAXSOLVERDATABASEBYTES=4*1024*1024*1024
RESOURCECHECKNODEINTERVAL=256
SUITLIST="cdhs"
SUITPERMUTATIONLIST=list(itertools.permutations(SUITLIST))


class SolverCancelledError(RuntimeError):
    pass


class SolverNode(object):
    __slots__=("actionindex","regretlist","strategysumlist","baselinevaluelist","laststrategyiteration","visitcount")

    def __init__(self,actionindex,regretlist,strategysumlist,baselinevaluelist,laststrategyiteration,visitcount):
        self.actionindex=actionindex
        self.regretlist=regretlist
        self.strategysumlist=strategysumlist
        self.baselinevaluelist=baselinevaluelist
        self.laststrategyiteration=laststrategyiteration
        self.visitcount=visitcount

    def __getitem__(self,key):
        return getattr(self,key)

    def __setitem__(self,key,value):
        setattr(self,key,value)


class SolverNodeStore(object):
    def __init__(self,path,maxcachecount=MAXNODECACHECOUNT,reseted=True):
        self.path=os.path.abspath(path)
        os.makedirs(os.path.dirname(self.path),exist_ok=True)
        self.connection=sqlite3.connect(self.path,timeout=30)
        self.connection.execute("PRAGMA journal_mode=DELETE")
        self.connection.execute("PRAGMA synchronous=NORMAL")
        self.connection.execute("PRAGMA temp_store=FILE")
        self.connection.execute("PRAGMA cache_size=-65536")
        self.connection.execute("CREATE TABLE IF NOT EXISTS solvernode (id INTEGER PRIMARY KEY,\"key\" TEXT NOT NULL UNIQUE,\"node\" TEXT NOT NULL)")
        self.connection.execute("CREATE TABLE IF NOT EXISTS solvermeta (\"key\" TEXT PRIMARY KEY,\"value\" TEXT NOT NULL) WITHOUT ROWID")
        if reseted:
            self.connection.execute("DELETE FROM solvernode")
            self.connection.execute("DELETE FROM solvermeta")
        self.connection.commit()
        self.cache=OrderedDict()
        self.dirtykeyset=set()
        self.nodecount=self.connection.execute("SELECT COUNT(*) FROM solvernode").fetchone()[0]
        self.maxcachecount=maxcachecount

    def __len__(self):
        return self.nodecount

    def _keytext(self,key):
        return json.dumps(key,ensure_ascii=False,separators=(",",":"))

    def _nodedata(self,node):
        return json.dumps({
            "actionindex":node["actionindex"],
            "regretlist":list(node["regretlist"]),
            "strategysumlist":list(node["strategysumlist"]),
            "baselinevaluelist":list(node["baselinevaluelist"]),
            "laststrategyiteration":node["laststrategyiteration"],
            "visitcount":node["visitcount"],
        },ensure_ascii=False,separators=(",",":"))

    def _nodedata_load(self,value):
        payload=json.loads(value)
        return SolverNode(
            payload["actionindex"],
            array("d",payload["regretlist"]),
            array("d",payload["strategysumlist"]),
            array("d",payload["baselinevaluelist"]),
            payload["laststrategyiteration"],
            payload["visitcount"],
        )

    def _write_node(self,key,node):
        keytext=self._keytext(key)
        nodedata=self._nodedata(node)
        updatecursor=self.connection.execute(
            "UPDATE solvernode SET \"node\"=? WHERE \"key\"=?",
            (nodedata,keytext),
        )
        if updatecursor.rowcount==0:
            self.connection.execute(
                "INSERT INTO solvernode (\"key\",\"node\") VALUES (?,?)",
                (keytext,nodedata),
            )

    def _trimcache(self):
        while len(self.cache)>self.maxcachecount:
            key,node=self.cache.popitem(last=False)
            if key in self.dirtykeyset:
                self._write_node(key,node)
                self.dirtykeyset.remove(key)

    def get(self,key,default=None):
        node=self.cache.get(key)
        if node is not None:
            self.cache.move_to_end(key)
            return node
        row=self.connection.execute(
            "SELECT \"node\" FROM solvernode WHERE \"key\"=?",
            (self._keytext(key),),
        ).fetchone()
        if row is None:
            return default
        node=self._nodedata_load(row[0])
        self.cache[key]=node
        self._trimcache()
        return node

    def __getitem__(self,key):
        node=self.get(key)
        if node is None:
            raise KeyError(key)
        return node

    def __setitem__(self,key,node):
        if key not in self.cache:
            row=self.connection.execute(
                "SELECT 1 FROM solvernode WHERE \"key\"=?",
                (self._keytext(key),),
            ).fetchone()
            if row is None:
                self.nodecount=self.nodecount+1
                self.connection.execute(
                    "INSERT INTO solvernode (\"key\",\"node\") VALUES (?,?)",
                    (self._keytext(key),self._nodedata(node)),
                )
            else:
                self.dirtykeyset.add(key)
            self.cache[key]=node
        else:
            self.cache[key]=node
            self.cache.move_to_end(key)
            self.dirtykeyset.add(key)
        self._trimcache()

    def load_metadata(self):
        row=self.connection.execute("SELECT \"value\" FROM solvermeta WHERE \"key\"='solver'").fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def flush(self,metadata=None):
        for key,node in self.cache.items():
            if key in self.dirtykeyset:
                self._write_node(key,node)
        self.dirtykeyset.clear()
        if metadata is not None:
            self.connection.execute(
                "INSERT OR REPLACE INTO solvermeta (\"key\",\"value\") VALUES ('solver',?)",
                (json.dumps(metadata,ensure_ascii=False,separators=(",",":")),),
            )
        self.connection.commit()

    def items(self):
        self.flush()
        for keytext,nodedata in self.connection.execute("SELECT \"key\",\"node\" FROM solvernode ORDER BY id"):
            yield freeze_key_value(json.loads(keytext)),self._nodedata_load(nodedata)

    def check_resources(self):
        databasebytes=0
        if os.path.isfile(self.path):
            databasebytes=os.path.getsize(self.path)
        availablediskbytes=shutil.disk_usage(os.path.dirname(self.path)).free
        if databasebytes>=MAXSOLVERDATABASEBYTES or availablediskbytes<=MINAVAILABLEDISKBYTES:
            raise SolverResourceLimitError("solver database %s bytes; available disk %s bytes"%(databasebytes,availablediskbytes))

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection=None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def action_signature(actionlist):
    return tuple((action["name"],action["kind"],round(action["amount"],8),action["allin"]) for action in actionlist)


def is_rfi_decision_context(state):
    rfi_contexted=False
    prefloporderlist=state.get("prefloporderlist")
    allinlist=state.get("allinlist")
    if state.get("street")=="preflop" and isinstance(prefloporderlist,list) and isinstance(allinlist,list) and state.get("currentplayer") in prefloporderlist:
        playerindex=state["currentplayer"]
        targetposition=prefloporderlist.index(playerindex)
        if targetposition<len(prefloporderlist)-1:
            foldedplayerlist=[]
            historyvalided=True
            for historyitem in state.get("history",[]):
                if historyitem.get("street")=="preflop":
                    if historyitem.get("kind")!="fold":
                        historyvalided=False
                    foldedplayerlist.append(historyitem.get("player"))
            if historyvalided:
                rfi_contexted=True
                for previousplayerindex in prefloporderlist[:targetposition]:
                    if not allinlist[previousplayerindex] and previousplayerindex not in foldedplayerlist:
                        rfi_contexted=False
    return rfi_contexted


def freeze_key_value(value):
    if isinstance(value,list):
        return tuple(freeze_key_value(item) for item in value)
    return value


def visible_board(boardlist,street):
    cardcount={"preflop":0,"flop":3,"turn":4,"river":5}[street]
    return tuple(boardlist[:cardcount])


def canonical_known_cards(handlist,boardlist):
    candidate=None
    for permutation in SUITPERMUTATIONLIST:
        suitmap={SUITLIST[index]:permutation[index] for index in range(len(SUITLIST))}
        hole=tuple(sorted(card[0]+suitmap[card[1]] for card in handlist))
        transformedboard=[card[0]+suitmap[card[1]] for card in boardlist]
        if len(transformedboard)>=3:
            publicboard=tuple(sorted(transformedboard[:3])+transformedboard[3:])
        else:
            publicboard=tuple(transformedboard)
        value=(hole,publicboard)
        if candidate is None or value<candidate:
            candidate=value
    return candidate


def intern_tuple(cache,value):
    stored=cache.get(value)
    if stored is None:
        cache[value]=value
        return value
    return stored


def information_key(playerindex,handlist,boardlist,state,abstraction="exact",interncache=None):
    visibleboard=visible_board(boardlist,state["street"])
    observationhistory=[]
    if abstraction=="coarse":
        if state["street"]=="preflop":
            privatehand,publicboard=canonical_known_cards(handlist[playerindex],visibleboard)
        else:
            privatehand,publicboard=abstractcore.abstract_cards(handlist[playerindex],visibleboard,state["street"])
            observationhistory.append(("preflop",canonical_known_cards(handlist[playerindex],[])[0],()))
            observationstreetlist=["flop"]
            if state["street"] in ["turn","river"]:
                observationstreetlist.append("turn")
            for observationstreet in observationstreetlist:
                observationcardcount=3
                if observationstreet=="turn":
                    observationcardcount=4
                observationprivate,observationboard=abstractcore.abstract_cards(handlist[playerindex],boardlist[:observationcardcount],observationstreet)
                observationhistory.append((observationstreet,observationprivate,observationboard))
    elif abstraction=="exact":
        privatehand,publicboard=canonical_known_cards(handlist[playerindex],visibleboard)
    else:
        raise ValueError("abstraction must be exact or coarse")
    history=tuple((item["street"],item["player"],item["kind"],item["name"],round(item["amount"],8)) for item in state["history"])
    if interncache is not None:
        privatehand=intern_tuple(interncache,privatehand)
        publicboard=intern_tuple(interncache,publicboard)
        history=intern_tuple(interncache,history)
        observationhistory=intern_tuple(interncache,tuple(observationhistory))
    return (playerindex,privatehand,publicboard,state["street"],history,tuple(observationhistory))


def current_strategy(regretlist):
    positives=[max(0.0,value) for value in regretlist]
    total=sum(positives)
    if total<=1e-15:
        return [1.0/len(regretlist)]*len(regretlist)
    return [value/total for value in positives]


def regret_plus(previousregret,regretincrement):
    return max(0.0,previousregret+regretincrement)


def sample_action(strategy,randomizer):
    sample=randomizer.random()
    cumulative=0.0
    lastpositiveindex=-1
    for index in range(len(strategy)):
        if strategy[index]>0.0:
            lastpositiveindex=index
        cumulative=cumulative+strategy[index]
        if sample<cumulative or index==len(strategy)-1:
            if strategy[index]>0.0:
                return index
    return lastpositiveindex


def average_strategy_importance_weight(chanceweight,samplingreachlog):
    if isinstance(chanceweight,bool) or not isinstance(chanceweight,(int,float)) or not math.isfinite(chanceweight) or chanceweight<=0.0:
        raise ValueError("chanceweight must be a positive number")
    if isinstance(samplingreachlog,bool) or not isinstance(samplingreachlog,(int,float)) or not math.isfinite(samplingreachlog) or samplingreachlog>1e-12:
        raise ValueError("samplingreachlog must be a non-positive number")
    logweight=math.log(chanceweight)-samplingreachlog
    if logweight>math.log(float.fromhex("0x1.fffffffffffffp+1023")):
        raise OverflowError("average-strategy importance weight exceeds the numeric range")
    averageweight=math.exp(logweight)
    if averageweight==0.0:
        raise OverflowError("average-strategy importance weight underflows the numeric range")
    return averageweight


def accumulate_weighted_average(strategy,strategysumlist,iterationcount,laststrategyiteration,averageweight):
    if isinstance(averageweight,bool) or not isinstance(averageweight,(int,float)) or not math.isfinite(averageweight) or averageweight<0.0:
        raise ValueError("averageweight must be a finite non-negative number")
    if laststrategyiteration!=iterationcount:
        for actionindex in range(len(strategy)):
            strategysumlist[actionindex]=strategysumlist[actionindex]+strategy[actionindex]*averageweight
            if not math.isfinite(strategysumlist[actionindex]):
                raise OverflowError("average-strategy cumulative weight exceeds the numeric range")
        return iterationcount
    return laststrategyiteration


def selftest_average_strategy_weight():
    global statecore
    historylist=[
        {"targetchance":0.25,"samplechance":0.5,"ownreach":0.3,"otherreach":0.2,"strategy":[0.8,0.2]},
        {"targetchance":0.75,"samplechance":0.5,"ownreach":0.6,"otherreach":0.5,"strategy":[0.1,0.9]},
    ]
    exactaveragesum=[0.0,0.0]
    sampledaveragesum=[0.0,0.0]
    for history in historylist:
        sampleprobability=history["samplechance"]*history["ownreach"]*history["otherreach"]
        averageweight=average_strategy_importance_weight(history["targetchance"]/history["samplechance"],math.log(history["otherreach"]))
        for actionindex in range(2):
            exactaveragesum[actionindex]=exactaveragesum[actionindex]+history["targetchance"]*history["ownreach"]*history["strategy"][actionindex]
            sampledaveragesum[actionindex]=sampledaveragesum[actionindex]+sampleprobability*averageweight*history["strategy"][actionindex]
    if abs(exactaveragesum[0]-sampledaveragesum[0])>1e-12 or abs(exactaveragesum[1]-sampledaveragesum[1])>1e-12:
        raise AssertionError("importance-corrected sample average must match exact own-reach averaging")
    chanceweightmean=0.0
    for handclassindex in range(HANDCLASSCOUNT):
        chanceweightmean=chanceweightmean+sample_stratified_deal(2,0,handclassindex,20261010)[2]/HANDCLASSCOUNT
    if abs(chanceweightmean-1.0)>1e-12:
        raise AssertionError("stratified hand-class chance weights must normalize to the exact deal distribution")
    originalstatecore=statecore
    class AveragetestStateCore(object):
        def new_state(self,stacklist,buttonindex,matchup):
            return {
                "node":"prefix",
                "currentplayer":0,
                "street":"preflop",
                "history":[],
                "prefloporderlist":[0,1,2],
                "allinlist":[False,False,False],
                "terminaled":False,
                "actionlist":[{"name":"fold","kind":"fold","amount":0.0,"allin":False},{"name":"continue","kind":"call","amount":0.0,"allin":False}],
            }

        def terminal(self,state):
            return state["terminaled"]

        def round_complete(self,state):
            return False

        def legal_actions(self,state,actiontree):
            return state["actionlist"]

        def apply_action(self,state,action,actiontree):
            if state["node"]=="prefix" and action["name"]=="fold":
                return {
                    "node":"traverser",
                    "currentplayer":1,
                    "street":"preflop",
                    "history":state["history"]+[{"street":"preflop","player":0,"kind":"fold","name":"fold","amount":0.0}],
                    "prefloporderlist":[0,1,2],
                    "allinlist":[False,False,False],
                    "terminaled":False,
                    "actionlist":[{"name":"stay","kind":"call","amount":0.0,"allin":False},{"name":"exit","kind":"fold","amount":0.0,"allin":False}],
                }
            if state["node"]=="traverser":
                if action["name"]=="exit":
                    return {"node":"terminal","terminaled":True,"utilitylist":[0.0,-1.0,0.0]}
                return {
                    "node":"downstream",
                    "currentplayer":1,
                    "street":"flop",
                    "history":state["history"]+[{"street":"flop","player":1,"kind":"bet","name":"stay","amount":1.0}],
                    "prefloporderlist":[0,1,2],
                    "allinlist":[False,False,False],
                    "terminaled":False,
                    "actionlist":[{"name":"continue","kind":"call","amount":0.0,"allin":False},{"name":"exit","kind":"fold","amount":0.0,"allin":False}],
                }
            if state["node"]=="downstream":
                playerutility=1.0
                if action["name"]=="exit":
                    playerutility=-1.0
                return {"node":"terminal","terminaled":True,"utilitylist":[0.0,playerutility,0.0]}
            if state["node"]=="root" and action["name"] in ["reachA","reachB"]:
                return {
                    "node":"target"+action["name"][-1],
                    "currentplayer":1,
                    "street":"preflop",
                    "history":state["history"]+[{"street":"preflop","player":2,"kind":"call","name":action["name"],"amount":0.0}],
                    "prefloporderlist":[0,1,2],
                    "allinlist":[False,False,False],
                    "terminaled":False,
                    "actionlist":[{"name":"stay","kind":"call","amount":0.0,"allin":False},{"name":"exit","kind":"fold","amount":0.0,"allin":False}],
                }
            if state["node"] in ["targetA","targetB"]:
                playerutility=1.0
                if action["name"]=="exit":
                    playerutility=-1.0
                return {"node":"terminal","terminaled":True,"utilitylist":[0.0,playerutility,0.0]}
            return {"node":"terminal","terminaled":True,"utilitylist":[0.0,0.0,0.0]}

    class Fixedrandom(object):
        def __init__(self):
            self.sample=0.0

        def random(self):
            return self.sample

    class AveragetestSolver(Solver):
        def terminal_utility(self,state,handlist,boardlist):
            return state["utilitylist"]

        def check_process_resources(self):
            return None

    def build_average_sample(iterationindex,samplevalue,policelist,chanceweight):
        averagesample=object.__new__(AveragetestSolver)
        averagesample.playercount=3
        averagesample.actiontree="initial"
        averagesample.abstraction="exact"
        averagesample.keytuplecache={}
        averagesample.actionsignaturecache={}
        averagesample.actionsignaturelist=[]
        averagesample.nodelist={}
        averagesample.stacklist=[1.0,1.0,1.0]
        averagesample.buttonindex=0
        averagesample.matchup=None
        averagesample.currentrandom=Fixedrandom()
        averagesample.currentrandom.sample=samplevalue
        averagesample.traversalnodecount=0
        averagesample.terminalnodecount=0
        averagesample.iterationcount=iterationindex
        sample_rootkey=information_key(2,handlist,[],rootstate,"exact",averagesample.keytuplecache)
        rootnode=averagesample.node_for(sample_rootkey,rootstate["actionlist"],2,rootstate)
        rootnode["regretlist"]=array("d",[0.2,0.3,0.5])
        targetstate=statecore.apply_action(rootstate,rootstate["actionlist"][0],"initial")
        targetkey=information_key(1,handlist,[],targetstate,"exact",averagesample.keytuplecache)
        targetnode=averagesample.node_for(targetkey,targetstate["actionlist"],1,targetstate)
        targetnode["regretlist"]=array("d",policelist)
        averagesample.walk(rootstate,handlist,[],0,chanceweight)
        return averagesample.nodelist.get(targetkey)

    try:
        statecore=AveragetestStateCore()
        solvertest=object.__new__(AveragetestSolver)
        solvertest.playercount=3
        solvertest.actiontree="initial"
        solvertest.abstraction="exact"
        solvertest.keytuplecache={}
        solvertest.actionsignaturecache={}
        solvertest.actionsignaturelist=[]
        solvertest.nodelist={("sentinel",):None}
        solvertest.stacklist=[1.0,1.0,1.0]
        solvertest.buttonindex=0
        solvertest.matchup=None
        solvertest.currentrandom=Fixedrandom()
        solvertest.traversalnodecount=0
        solvertest.terminalnodecount=0
        handlist=[("As","Ks"),("Qc","Qd"),("Jh","Jd")]
        rootstate={
            "node":"root",
            "currentplayer":2,
            "street":"preflop",
            "history":[],
            "terminaled":False,
            "actionlist":[{"name":"reachA","kind":"call","amount":0.0,"allin":False},{"name":"reachB","kind":"call","amount":0.0,"allin":False},{"name":"skip","kind":"fold","amount":0.0,"allin":False}],
        }
        rootkey=information_key(2,handlist,[],rootstate,"exact",solvertest.keytuplecache)
        solvertest.node_for(rootkey,rootstate["actionlist"],2,rootstate)
        probabilitylist=[0.2,0.3]
        samplelist=[0.1,0.25]
        strategysamplelist=[[0.8,0.2],[0.1,0.9]]
        targetnodelist=[]
        for branchindex in range(2):
            targetstate=statecore.apply_action(rootstate,rootstate["actionlist"][branchindex],"initial")
            targetkey=information_key(1,handlist,[],targetstate,"exact",solvertest.keytuplecache)
            solvertest.node_for(targetkey,targetstate["actionlist"],1,targetstate)
            targetnodelist.append(solvertest.nodelist[targetkey])
        for branchindex in range(2):
            probability=probabilitylist[branchindex]
            solvertest.iterationcount=0
            solvertest.currentrandom.sample=samplelist[branchindex]
            solvertest.nodelist[rootkey]["regretlist"]=array("d",[0.2,0.3,0.5])
            targetnode=targetnodelist[branchindex]
            targetnode["regretlist"]=array("d",strategysamplelist[branchindex])
            previousweightlist=list(targetnode["strategysumlist"])
            solvertest.walk(rootstate,handlist,[],0,1.4)
            for actionindex in range(2):
                observedincrement=targetnode["strategysumlist"][actionindex]-previousweightlist[actionindex]
                if abs(probability*observedincrement-1.4*strategysamplelist[branchindex][actionindex])>1e-12:
                    raise AssertionError("solver traversal average weight did not correct the sampled opponent reach")
        fullaveragesum=[0.0,0.0]
        sampleexpectedsum=[0.0,0.0]
        policyiterationlist=[[0.8,0.2],[0.1,0.9],[0.55,0.45]]
        chanceweightiterationlist=[0.5,1.4,2.0]
        sampleoutcomelist=[(0.1,0.2),(0.35,0.3),(0.75,0.5)]
        for iterationindex in range(len(policyiterationlist)):
            policy=policyiterationlist[iterationindex]
            chanceweight=chanceweightiterationlist[iterationindex]
            for actionindex in range(len(policy)):
                fullaveragesum[actionindex]=fullaveragesum[actionindex]+chanceweight*policy[actionindex]
            for outcome in sampleoutcomelist:
                sampletargetnode=build_average_sample(iterationindex,outcome[0],policy,chanceweight)
                if sampletargetnode is not None:
                    for actionindex in range(len(policy)):
                        sampleexpectedsum[actionindex]=sampleexpectedsum[actionindex]+outcome[1]*sampletargetnode["strategysumlist"][actionindex]
        if any(abs(fullaveragesum[actionindex]-sampleexpectedsum[actionindex])>1e-12 for actionindex in range(2)):
            raise AssertionError("exhaustively enumerated sampled traversal must match the exact full-average reference across policy changes and missed visits")
        targetnode=targetnodelist[0]
        targetnode["strategysumlist"]=array("d",[0.0,0.0])
        targetnode["laststrategyiteration"]=-1
        targetnode["regretlist"]=array("d",[0.8,0.2])
        solvertest.nodelist[rootkey]["regretlist"]=array("d",[0.2,0.3,0.5])
        solvertest.iterationcount=0
        solvertest.currentrandom.sample=0.1
        solvertest.walk(rootstate,handlist,[],0,1.4)
        firstiterationsum=list(targetnode["strategysumlist"])
        solvertest.iterationcount=1
        solvertest.currentrandom.sample=0.25
        solvertest.walk(rootstate,handlist,[],0,1.4)
        if list(targetnode["strategysumlist"])!=firstiterationsum:
            raise AssertionError("an information-set miss must not backfill an average-policy contribution")
        solvertest.currentrandom.sample=0.1
        solvertest.walk(rootstate,handlist,[],1,1.4)
        updatedstrategy=current_strategy(targetnode["regretlist"])
        if updatedstrategy!=[1.0,0.0]:
            raise AssertionError("the synthetic traverser did not change the missed information-set policy")
        solvertest.iterationcount=2
        solvertest.currentrandom.sample=0.1
        previousiterationsum=list(targetnode["strategysumlist"])
        solvertest.walk(rootstate,handlist,[],0,1.4)
        if abs(targetnode["strategysumlist"][0]-previousiterationsum[0]-7.0)>1e-12 or abs(targetnode["strategysumlist"][1]-previousiterationsum[1])>1e-12 or targetnode["laststrategyiteration"]!=2:
            raise AssertionError("a later visit must add one importance-weighted sample of the current policy only")
        solvertest.iterationcount=1
        prefixstate=statecore.new_state(solvertest.stacklist,solvertest.buttonindex,solvertest.matchup)
        prefixkey=information_key(0,handlist,[],prefixstate,"exact",solvertest.keytuplecache)
        prefixnode=solvertest.node_for(prefixkey,prefixstate["actionlist"],0,prefixstate)
        prefixnode["regretlist"]=array("d",[0.2,0.8])
        rfistate=statecore.apply_action(prefixstate,prefixstate["actionlist"][0],"initial")
        rfikey=information_key(1,handlist,[],rfistate,"exact",solvertest.keytuplecache)
        if abs(current_strategy(prefixnode["regretlist"])[0]-0.2)>1e-12 or not is_rfi_decision_context(rfistate):
            raise AssertionError("synthetic RFI prefix must have a 20 percent fold probability and an RFI decision context")
        solvertest.currentrandom.sample=0.1
        solvertest.walk(rfistate,handlist,[],0,1.4)
        rfinode=solvertest.nodelist.get(rfikey)
        if rfinode is None or sum(rfinode["strategysumlist"])!=0.0:
            raise AssertionError("ordinary traversal must leave RFI averaging to its conditioned sample")
        rfinode["regretlist"]=array("d",[0.0,0.0])
        solvertest.walk(rfistate,handlist,[],1,1.4)
        if list(rfinode["regretlist"])!=[0.0,0.0]:
            raise AssertionError("ordinary traversal must leave RFI regret updates to its conditioned sample")
        downstreamstate=statecore.apply_action(rfistate,rfistate["actionlist"][0],"initial")
        downstreamkey=information_key(1,handlist,[],downstreamstate,"exact",solvertest.keytuplecache)
        downstreamnode=solvertest.nodelist.get(downstreamkey)
        if downstreamnode is None or downstreamnode["regretlist"][0]<=0.0:
            raise AssertionError("ordinary traversal must update the traverser's downstream regret")
        downstreamregretlist=list(downstreamnode["regretlist"])
        solvertest.walk_rfi_conditioned(1,handlist,[],1.4,20261031)
        rfinode=solvertest.nodelist.get(rfikey)
        downstreamnode=solvertest.nodelist.get(downstreamkey)
        if rfinode is None or abs(sum(rfinode["strategysumlist"])-1.4)>1e-12 or rfinode["laststrategyiteration"]!=1 or abs(rfinode["regretlist"][0]-0.28)>1e-12 or rfinode["regretlist"][1]!=0.0 or list(downstreamnode["regretlist"])!=downstreamregretlist:
            raise AssertionError("conditioned RFI average must use full chance weight and target regret must apply prefix fold probability exactly once")
    finally:
        statecore=originalstatecore
    averageupdatesumlist=[0.0,0.0]
    averageupdateiteration=accumulate_weighted_average([0.25,0.75],averageupdatesumlist,10,-1,2.0)
    averageupdateiteration=accumulate_weighted_average([0.9,0.1],averageupdatesumlist,10,averageupdateiteration,90.0)
    averageupdateiteration=accumulate_weighted_average([0.5,0.5],averageupdatesumlist,12,averageupdateiteration,0.5)
    if averageupdatesumlist!=[0.75,1.75] or averageupdateiteration!=12:
        raise AssertionError("importance-weighted average must add one weighted policy per iteration")
    return True


def baseline_corrected_node_value(strategy,baselinevaluelist,sampledactionindex,observedvalue):
    baselineexpectation=0.0
    for actionindex in range(len(strategy)):
        baselineexpectation=baselineexpectation+strategy[actionindex]*baselinevaluelist[actionindex]
    return baselineexpectation+observedvalue-baselinevaluelist[sampledactionindex]


def hand_class(cardlist):
    ranklist="23456789TJQKA"
    first=cardlist[0][0]
    second=cardlist[1][0]
    if first==second:
        return first+second
    if ranklist.index(first)>ranklist.index(second):
        high=first
        low=second
    else:
        high=second
        low=first
    suited=cardlist[0][1]==cardlist[1][1]
    return high+low+("s" if suited else "o")


def build_hand_class_index():
    handclasslist=[]
    ranklist="AKQJT98765432"
    for firstindex in range(len(ranklist)):
        high=ranklist[firstindex]
        for secondindex in range(firstindex,len(ranklist)):
            low=ranklist[secondindex]
            if high==low:
                handclasslist.append(high+low)
            else:
                handclasslist.append(high+low+"s")
                handclasslist.append(high+low+"o")
    handcombobyclass={}
    for handlabel in handclasslist:
        handcombobyclass[handlabel]=[]
    for cardlist in itertools.combinations(game.CARDLIST,2):
        handcombobyclass[hand_class(cardlist)].append(cardlist)
    return handclasslist,handcombobyclass


HANDCLASSLIST,HANDCOMBOBYCLASS=build_hand_class_index()
HANDCLASSCOUNT=len(HANDCLASSLIST)
HANDCOMBOCOUNT=sum(len(combolist) for combolist in HANDCOMBOBYCLASS.values())
HANDCLASSPROBABILITYLIST=[len(HANDCOMBOBYCLASS[handlabel])/HANDCOMBOCOUNT for handlabel in HANDCLASSLIST]
MINSTRATUMSAMPLECOUNT=30


def stratified_ev_summary(utilitysumbyclass,utilitysquaresumbyclass,samplecountbyclass,playercount):
    coveredhandclasscount=0
    minimumstratumsamplecount=None
    fullycovered=True
    for samplecount in samplecountbyclass:
        if samplecount>0:
            coveredhandclasscount=coveredhandclasscount+1
        else:
            fullycovered=False
        if minimumstratumsamplecount is None or samplecount<minimumstratumsamplecount:
            minimumstratumsamplecount=samplecount
    evmeanlist=[]
    evhalfwidthlist=[]
    precisioncomplete=fullycovered and minimumstratumsamplecount>=MINSTRATUMSAMPLECOUNT
    for playerindex in range(playercount):
        evmean=None
        evhalfwidth=None
        if fullycovered:
            evmean=0.0
            variance=0.0
            for handclassindex in range(HANDCLASSCOUNT):
                samplecount=samplecountbyclass[handclassindex]
                classmean=utilitysumbyclass[handclassindex][playerindex]/samplecount
                evmean=evmean+HANDCLASSPROBABILITYLIST[handclassindex]*classmean
                if precisioncomplete:
                    centeredss=utilitysquaresumbyclass[handclassindex][playerindex]-(utilitysumbyclass[handclassindex][playerindex]*utilitysumbyclass[handclassindex][playerindex]/samplecount)
                    samplevariance=max(0.0,centeredss/(samplecount-1))
                    variance=variance+HANDCLASSPROBABILITYLIST[handclassindex]*HANDCLASSPROBABILITYLIST[handclassindex]*samplevariance/samplecount
            if precisioncomplete:
                evhalfwidth=1.96*math.sqrt(variance)
        evmeanlist.append(evmean)
        evhalfwidthlist.append(evhalfwidth)
    return {
        "evmeanbbperhand":evmeanlist,
        "ev95halfwidthbb":evhalfwidthlist,
        "coveredhandclasscount":coveredhandclasscount,
        "minimumstratumsamplecount":minimumstratumsamplecount,
        "precisioncomplete":precisioncomplete,
        "fullycovered":fullycovered,
    }


def sample_stratified_deal(playercount,traverser,handclassindex,seed,comboindex=None):
    if playercount<2 or playercount>9 or traverser<0 or traverser>=playercount:
        raise ValueError("stratified deal requires 2 to 9 players and a valid traverser")
    if handclassindex<0 or handclassindex>=HANDCLASSCOUNT:
        raise ValueError("handclassindex is outside the 169 Hold’em classes")
    randomizer=random.Random(seed)
    handlabel=HANDCLASSLIST[handclassindex]
    combolist=HANDCOMBOBYCLASS[handlabel]
    if comboindex is None:
        traverserhand=randomizer.choice(combolist)
    else:
        if isinstance(comboindex,bool) or not isinstance(comboindex,int) or comboindex<0 or comboindex>=len(combolist):
            raise ValueError("comboindex is outside the selected hand class")
        traverserhand=combolist[comboindex]
    remaininglist=[card for card in game.CARDLIST if card not in traverserhand]
    randomizer.shuffle(remaininglist)
    handlist=[]
    nextcardindex=0
    for playerindex in range(playercount):
        if playerindex==traverser:
            handlist.append(traverserhand)
        else:
            handlist.append((remaininglist[nextcardindex],remaininglist[nextcardindex+1]))
            nextcardindex=nextcardindex+2
    boardlist=remaininglist[nextcardindex:nextcardindex+5]
    chanceweight=HANDCLASSCOUNT*len(combolist)/HANDCOMBOCOUNT
    return handlist,boardlist,chanceweight


class Solver(object):
    """外部抽樣 MCCFR；使用完整可見公共牌、精確私人牌及混合動作策略。"""
    def __init__(self,stacklist,buttonindex=0,seed=20261010,abstraction="exact",actiontree="initial",nodecachepath=None,resetnodecache=True,matchup=None):
        if psutil is None:
            raise SolverResourceLimitError("psutil is required for solver resource protection")
        self.stacklist=game.normalize_stacks(stacklist,len(stacklist))
        self.buttonindex=buttonindex
        if matchup is not None:
            if len(self.stacklist)!=2 or buttonindex!=0:
                raise ValueError("a position matchup requires a two-player vector and buttonindex zero")
            game.matchup_details(matchup)
        self.matchup=matchup
        self.seed=seed
        if abstraction not in ["exact","coarse"]:
            raise ValueError("abstraction must be exact or coarse")
        self.abstraction=abstraction
        game.postflop_bet_fractions(actiontree)
        self.actiontree=actiontree
        self.playercount=len(stacklist)
        self.iterationcount=0
        if nodecachepath:
            self.nodelist=SolverNodeStore(nodecachepath,reseted=resetnodecache)
            self.keytuplecache=None
        else:
            self.nodelist={}
            self.keytuplecache={}
        self.actionsignaturecache={}
        self.actionsignaturelist=[]
        self.processmonitor=psutil.Process(os.getpid()) if psutil is not None else None
        self.currentrandom=random.Random(seed)
        self.traversalnodecount=0
        self.terminalnodecount=0
        self.showdowncache={}
        self.handclasscycleindex=-1
        self.handclassorderlist=[]
        self.handcombooffsetmap={}
        self.solverstartwalltime=time.perf_counter()
        self.solverstartcputime=time.thread_time()
        for traverser in range(self.playercount):
            for handclassindex in range(HANDCLASSCOUNT):
                handlabel=HANDCLASSLIST[handclassindex]
                combolist=HANDCOMBOBYCLASS[handlabel]
                randomizer=random.Random(self.seed+traverser*HANDCLASSCOUNT+handclassindex)
                self.handcombooffsetmap[(traverser,handclassindex)]=randomizer.randrange(len(combolist))

    def action_signature_index(self,signature):
        actionindex=self.actionsignaturecache.get(signature)
        if actionindex is None:
            actionindex=len(self.actionsignaturelist)
            self.actionsignaturecache[signature]=actionindex
            self.actionsignaturelist.append(signature)
        return actionindex

    def node_for(self,key,actionlist,playerindex,state):
        signature=action_signature(actionlist)
        node=self.nodelist.get(key)
        if node is None:
            informationcount=len(self.nodelist)
            if informationcount%RESOURCECHECKNODEINTERVAL==0:
                self.check_process_resources()
                if isinstance(self.nodelist,SolverNodeStore):
                    self.nodelist.check_resources()
            if isinstance(self.nodelist,SolverNodeStore):
                if informationcount>=MAXDISKINFORMATIONSETCOUNT:
                    raise SolverResourceLimitError("solver stopped at %s disk-backed information sets"%MAXDISKINFORMATIONSETCOUNT)
            elif informationcount>=MAXINFORMATIONSETCOUNT:
                raise SolverResourceLimitError("solver stopped at %s information sets"%MAXINFORMATIONSETCOUNT)
            actionindex=self.action_signature_index(signature)
            node=SolverNode(
                actionindex,
                array("d",[0.0])*len(signature),
                array("d",[0.0])*len(signature),
                array("d",[0.0])*len(signature),
                -1,
                0,
            )
            self.nodelist[key]=node
        elif node["actionindex"]!=self.actionsignaturecache.get(signature):
            raise ValueError("one information set produced incompatible legal actions")
        return node

    def check_process_resources(self):
        residentbytes=self.processmonitor.memory_info().rss
        privatebytes=process_private_memory(self.processmonitor)
        availablebytes=psutil.virtual_memory().available
        availablecommitbytes,totalcommitbytes=available_commit_memory()
        if residentbytes>=MAXSOLVERRSSBYTES or privatebytes is None or privatebytes>=MAXSOLVERPRIVATEBYTES or availablebytes<=MINAVAILABLEMEMORYBYTES or availablecommitbytes<=MINAVAILABLECOMMITBYTES:
            raise SolverResourceLimitError("solver RSS %s bytes; private memory %s bytes; available memory %s bytes; available commit %s of %s bytes"%(residentbytes,privatebytes,availablebytes,availablecommitbytes,totalcommitbytes))
        elapsedcputime=time.thread_time()-self.solverstartcputime
        targetwalltime=elapsedcputime/MAXSOLVERCPUFRACTION
        waittime=targetwalltime-(time.perf_counter()-self.solverstartwalltime)
        if waittime>0:
            time.sleep(waittime)

    def terminal_utility(self,state,handlist,boardlist):
        scorelist=None
        if len(statecore.active_playerlist(state))>1:
            cachekey=(tuple(boardlist),tuple(tuple(hand) for hand in handlist))
            scorelist=self.showdowncache.get(cachekey)
            if scorelist is None:
                scorelist=game.hand_scores(handlist,boardlist)
                self.showdowncache[cachekey]=scorelist
        return statecore.utilitylist(state,scorelist)

    def walk(self,state,handlist,boardlist,traverser,chanceweight,samplingreachlog=0.0,averageenabled=True,regretupdatesenabled=True):
        self.traversalnodecount=self.traversalnodecount+1
        if self.traversalnodecount%RESOURCECHECKNODEINTERVAL==0:
            self.check_process_resources()
        if statecore.terminal(state):
            self.terminalnodecount=self.terminalnodecount+1
            return self.terminal_utility(state,handlist,boardlist)[traverser]
        if statecore.round_complete(state):
            nextstate=statecore.advance_street(state)
            return self.walk(nextstate,handlist,boardlist,traverser,chanceweight,samplingreachlog,averageenabled,regretupdatesenabled)
        playerindex=state["currentplayer"]
        averageplayer=(traverser+1)%self.playercount
        actionlist=statecore.legal_actions(state,self.actiontree)
        if not actionlist:
            raise ValueError("nonterminal betting state has no legal action")
        key=information_key(playerindex,handlist,boardlist,state,self.abstraction,self.keytuplecache)
        node=self.node_for(key,actionlist,playerindex,state)
        strategy=current_strategy(node["regretlist"])
        node["visitcount"]=node["visitcount"]+1
        if playerindex==traverser:
            valuelist=[]
            for index in range(len(actionlist)):
                child=statecore.apply_action(state,actionlist[index],self.actiontree)
                valuelist.append(self.walk(child,handlist,boardlist,traverser,chanceweight,samplingreachlog,averageenabled,regretupdatesenabled))
            nodevalue=0.0
            for index in range(len(actionlist)):
                nodevalue=nodevalue+strategy[index]*valuelist[index]
            if regretupdatesenabled and not is_rfi_decision_context(state):
                for index in range(len(actionlist)):
                    node["regretlist"][index]=regret_plus(node["regretlist"][index],chanceweight*(valuelist[index]-nodevalue))
            self.nodelist[key]=node
            return nodevalue
        actionindex=sample_action(strategy,self.currentrandom)
        child=statecore.apply_action(state,actionlist[actionindex],self.actiontree)
        nextsamplingreachlog=samplingreachlog
        if playerindex!=averageplayer:
            nextsamplingreachlog=nextsamplingreachlog+math.log(strategy[actionindex])
        childvalue=self.walk(child,handlist,boardlist,traverser,chanceweight,nextsamplingreachlog,averageenabled,regretupdatesenabled)
        baselinevaluelist=node["baselinevaluelist"]
        correctedvalue=baseline_corrected_node_value(strategy,baselinevaluelist,actionindex,childvalue)
        baselinevaluelist[actionindex]=(1.0-BASELINEDECAY)*baselinevaluelist[actionindex]+BASELINEDECAY*childvalue
        if averageenabled and playerindex==averageplayer and not is_rfi_decision_context(state):
            # Correct for the deal and other sampled opponents; the averaged player's own reach cancels.
            averageweight=average_strategy_importance_weight(chanceweight,samplingreachlog)
            node["laststrategyiteration"]=accumulate_weighted_average(strategy,node["strategysumlist"],self.iterationcount,node["laststrategyiteration"],averageweight)
        self.nodelist[key]=node
        return correctedvalue

    def walk_rfi_conditioned(self,traverser,handlist,boardlist,chanceweight,iterationseed):
        """條件抽樣 RFI 決策；平均策略用自身 reach，反事實 regret 才乘前位棄牌機率。"""
        state=statecore.new_state(self.stacklist,self.buttonindex,self.matchup)
        prefloporderlist=state["prefloporderlist"]
        targetposition=prefloporderlist.index(traverser)
        if targetposition>=len(prefloporderlist)-1 or state["allinlist"][traverser]:
            return
        prefixprobability=1.0
        for expectedplayerindex in prefloporderlist[:targetposition]:
            if state["allinlist"][expectedplayerindex]:
                continue
            if state["currentplayer"]!=expectedplayerindex or state["street"]!="preflop":
                raise ValueError("RFI prefix does not follow the expected preflop seat order")
            actionlist=statecore.legal_actions(state,self.actiontree)
            key=information_key(expectedplayerindex,handlist,boardlist,state,self.abstraction,self.keytuplecache)
            node=self.node_for(key,actionlist,expectedplayerindex,state)
            strategy=current_strategy(node["regretlist"])
            foldindex=-1
            for actionindex in range(len(actionlist)):
                if actionlist[actionindex]["name"]=="fold":
                    foldindex=actionindex
            if foldindex<0:
                raise ValueError("an earlier seat cannot fold in the requested RFI prefix")
            prefixprobability=prefixprobability*strategy[foldindex]
            state=statecore.apply_action(state,actionlist[foldindex],self.actiontree)
        if state["currentplayer"]!=traverser or state["street"]!="preflop" or not is_rfi_decision_context(state):
            raise ValueError("requested RFI seat is not next to act after the fold prefix")
        actionlist=statecore.legal_actions(state,self.actiontree)
        key=information_key(traverser,handlist,boardlist,state,self.abstraction,self.keytuplecache)
        node=self.node_for(key,actionlist,traverser,state)
        strategy=current_strategy(node["regretlist"])
        averageweight=average_strategy_importance_weight(chanceweight,0.0)
        node["laststrategyiteration"]=accumulate_weighted_average(strategy,node["strategysumlist"],self.iterationcount,node["laststrategyiteration"],averageweight)
        node["visitcount"]=node["visitcount"]+1
        self.nodelist[key]=node
        self.currentrandom=random.Random(iterationseed*31+traverser+1)
        self.traversalnodecount=0
        self.terminalnodecount=0
        self.showdowncache={}
        if prefixprobability>0.0:
            valuelist=[]
            for action in actionlist:
                childstate=statecore.apply_action(state,action,self.actiontree)
                valuelist.append(self.walk(childstate,handlist,boardlist,traverser,chanceweight*prefixprobability,0.0,False,False))
            nodevalue=0.0
            for actionindex in range(len(actionlist)):
                nodevalue=nodevalue+strategy[actionindex]*valuelist[actionindex]
            for actionindex in range(len(actionlist)):
                node["regretlist"][actionindex]=regret_plus(node["regretlist"][actionindex],chanceweight*prefixprobability*(valuelist[actionindex]-nodevalue))
            self.nodelist[key]=node

    def run_iteration(self):
        iterationseed=self.seed+self.iterationcount*max(1,self.playercount)
        cycleindex=self.iterationcount//HANDCLASSCOUNT
        if cycleindex!=self.handclasscycleindex:
            self.handclassorderlist=list(range(HANDCLASSCOUNT))
            random.Random(self.seed+cycleindex).shuffle(self.handclassorderlist)
            self.handclasscycleindex=cycleindex
        for traverser in range(self.playercount):
            cycleposition=self.iterationcount%HANDCLASSCOUNT
            handclassindex=self.handclassorderlist[(cycleposition+traverser*37)%HANDCLASSCOUNT]
            handlabel=HANDCLASSLIST[handclassindex]
            combolist=HANDCOMBOBYCLASS[handlabel]
            comboindex=(cycleindex+self.handcombooffsetmap[(traverser,handclassindex)])%len(combolist)
            handlist,boardlist,chanceweight=sample_stratified_deal(self.playercount,traverser,handclassindex,iterationseed+traverser,comboindex)
            initialstate=statecore.new_state(self.stacklist,self.buttonindex,self.matchup)
            if traverser in initialstate["prefloporderlist"][:-1]:
                self.walk_rfi_conditioned(traverser,handlist,boardlist,chanceweight,iterationseed+traverser)
            self.currentrandom=random.Random(iterationseed*17+traverser+1)
            self.traversalnodecount=0
            self.terminalnodecount=0
            self.showdowncache={}
            self.walk(initialstate,handlist,boardlist,traverser,chanceweight)
        self.iterationcount=self.iterationcount+1

    def average_strategy(self):
        output={}
        for key,node in self.nodelist.items():
            actionsignature=self.actionsignaturelist[node["actionindex"]]
            total=sum(node["strategysumlist"])
            if total>1e-15:
                strategy=[value/total for value in node["strategysumlist"]]
            else:
                strategy=None
            output[key]={
                "actions":[{"name":action[0],"kind":action[1],"amount":action[2],"allin":action[3]} for action in actionsignature],
                "frequency":strategy,
                "visitcount":node["visitcount"],
                "weight":total,
                "playerindex":key[0],
                "street":key[3],
                "publichistory":key[4],
                "holecardlist":key[1],
                "boardlist":key[2],
            }
        return output

    def preflop_frequency_list(self):
        contextmap={}
        for key,node in self.nodelist.items():
            if key[3]=="preflop":
                playerindex=key[0]
                publichistory=key[4]
                actionsignature=self.actionsignaturelist[node["actionindex"]]
                contextkey=(playerindex,publichistory,node["actionindex"])
                context=contextmap.get(contextkey)
                if context is None:
                    context={
                        "playerindex":playerindex,
                        "publichistory":publichistory,
                        "actions":[{"name":action[0],"kind":action[1],"amount":action[2],"allin":action[3]} for action in actionsignature],
                        "handmap":{},
                    }
                    contextmap[contextkey]=context
                label=hand_class(key[1])
                handentry=context["handmap"].get(label)
                if handentry is None:
                    handentry={"weight":0.0,"combinationlist":set(),"frequencylist":[0.0]*len(actionsignature)}
                    context["handmap"][label]=handentry
                weight=sum(node["strategysumlist"])
                if weight>1e-15:
                    handentry["weight"]=handentry["weight"]+weight
                    handentry["combinationlist"].add(key[1])
                    for actionindex in range(len(actionsignature)):
                        handentry["frequencylist"][actionindex]=handentry["frequencylist"][actionindex]+node["strategysumlist"][actionindex]
        output=[]
        for context in contextmap.values():
            frequencymap={}
            coverage={}
            for label,handentry in context["handmap"].items():
                if handentry["weight"]>1e-15:
                    frequencymap[label]={}
                    for actionindex in range(len(context["actions"])):
                        actionname=context["actions"][actionindex]["name"]
                        frequencymap[label][actionname]=handentry["frequencylist"][actionindex]/handentry["weight"]
                coverage[label]=len(handentry["combinationlist"])
            output.append({
                "playerindex":context["playerindex"],
                "publichistory":[list(item) for item in context["publichistory"]],
                "actions":context["actions"],
                "frequencymap":frequencymap,
                "canonicalcombocoverage":coverage,
            })
        return output

    def counterfactual_regret_summary(self):
        cumulativeregretlist=[0.0]*self.playercount
        for key,node in self.nodelist.items():
            playerindex=key[0]
            if node["regretlist"]:
                cumulativeregretlist[playerindex]=cumulativeregretlist[playerindex]+max(0.0,max(node["regretlist"]))
        perplayerlist=[]
        maximumaverage=None
        for playerindex in range(self.playercount):
            average=None
            if self.iterationcount>0:
                average=cumulativeregretlist[playerindex]/self.iterationcount
                if maximumaverage is None or average>maximumaverage:
                    maximumaverage=average
            perplayerlist.append({
                "playerindex":playerindex,
                "cumulativeregretbb":cumulativeregretlist[playerindex],
                "averagepositivecounterfactualregretbb":average,
            })
        return {
            "perplayerlist":perplayerlist,
            "maximumaveragepositivecounterfactualregretbb":maximumaverage,
            "interpretation":"sampled regret diagnostic; not a best-response EV certificate",
        }

    def walk_average_policy(self,state,handlist,boardlist,randomizer,missingcount):
        if statecore.terminal(state):
            return self.terminal_utility(state,handlist,boardlist)
        if statecore.round_complete(state):
            return self.walk_average_policy(statecore.advance_street(state),handlist,boardlist,randomizer,missingcount)
        playerindex=state["currentplayer"]
        actionlist=statecore.legal_actions(state,self.actiontree)
        if not actionlist:
            raise ValueError("nonterminal betting state has no legal action")
        key=information_key(playerindex,handlist,boardlist,state,self.abstraction,self.keytuplecache)
        node=self.nodelist.get(key)
        if node is None or node["actionindex"]!=self.actionsignaturecache.get(action_signature(actionlist)):
            missingcount[0]=missingcount[0]+1
            return None
        total=sum(node["strategysumlist"])
        if total<=1e-15:
            missingcount[0]=missingcount[0]+1
            return None
        strategy=[value/total for value in node["strategysumlist"]]
        actionindex=sample_action(strategy,randomizer)
        child=statecore.apply_action(state,actionlist[actionindex],self.actiontree)
        return self.walk_average_policy(child,handlist,boardlist,randomizer,missingcount)

    def evaluate_average_policy(self,samplecount,seed=20261020,cancellationchecker=None):
        if isinstance(samplecount,bool) or not isinstance(samplecount,int) or samplecount<1:
            raise ValueError("samplecount must be a positive integer")
        if cancellationchecker is not None and not callable(cancellationchecker):
            raise ValueError("cancellationchecker must be callable")
        utilitysumbyclass=[[0.0 for playerindex in range(self.playercount)] for handclassindex in range(HANDCLASSCOUNT)]
        utilitysquaresumbyclass=[[0.0 for playerindex in range(self.playercount)] for handclassindex in range(HANDCLASSCOUNT)]
        samplecountbyclass=[0 for handclassindex in range(HANDCLASSCOUNT)]
        missingdecisioncount=0
        for sampleindex in range(samplecount):
            if sampleindex%32==0 and cancellationchecker is not None and cancellationchecker():
                raise SolverCancelledError("preflop solve cancelled")
            if sampleindex>0 and sampleindex%32==0:
                self.check_process_resources()
            self.showdowncache={}
            handclassindex=sampleindex%HANDCLASSCOUNT
            handlist,boardlist=sample_stratified_deal(self.playercount,0,handclassindex,seed+sampleindex)[:2]
            randomizer=random.Random(seed*31+sampleindex)
            missingcount=[0]
            utilitylist=self.walk_average_policy(statecore.new_state(self.stacklist,self.buttonindex,self.matchup),handlist,boardlist,randomizer,missingcount)
            missingdecisioncount=missingdecisioncount+missingcount[0]
            if utilitylist is not None:
                if abs(sum(utilitylist))>1e-8:
                    raise ValueError("average-policy rollout is not zero-sum")
                samplecountbyclass[handclassindex]=samplecountbyclass[handclassindex]+1
                for playerindex in range(self.playercount):
                    utilitysumbyclass[handclassindex][playerindex]=utilitysumbyclass[handclassindex][playerindex]+utilitylist[playerindex]
                    utilitysquaresumbyclass[handclassindex][playerindex]=utilitysquaresumbyclass[handclassindex][playerindex]+utilitylist[playerindex]*utilitylist[playerindex]
        stratifiedsummary=stratified_ev_summary(utilitysumbyclass,utilitysquaresumbyclass,samplecountbyclass,self.playercount)
        completedhandcount=sum(samplecountbyclass)
        fullycovered=completedhandcount==samplecount and stratifiedsummary["fullycovered"]
        evmeanlist=stratifiedsummary["evmeanbbperhand"]
        evhalfwidthlist=stratifiedsummary["ev95halfwidthbb"]
        if not fullycovered:
            evmeanlist=[None for playerindex in range(self.playercount)]
            evhalfwidthlist=[None for playerindex in range(self.playercount)]
        return {
            "evaluationmethod":"169-class-stratified-v1",
            "requestedhandcount":samplecount,
            "completedhandcount":completedhandcount,
            "missingdecisioncount":missingdecisioncount,
            "strategycoverage":completedhandcount/samplecount,
            "evmeanbbperhand":evmeanlist,
            "ev95halfwidthbb":evhalfwidthlist,
            "coveredhandclasscount":stratifiedsummary["coveredhandclasscount"],
            "minimumstratumsamplecount":stratifiedsummary["minimumstratumsamplecount"],
            "requiredstratumsamplecount":MINSTRATUMSAMPLECOUNT,
            "precisioncomplete":fullycovered and stratifiedsummary["precisioncomplete"],
            "fullycovered":fullycovered,
        }

    def checkpoint_metadata(self):
        return {
            "solvername":SOLVERNAME,
            "solverversion":SOLVERVERSION,
            "stacklist":self.stacklist,
            "buttonindex":self.buttonindex,
            "matchup":self.matchup,
            "seed":self.seed,
            "abstraction":self.abstraction,
            "actiontree":self.actiontree,
            "iterationcount":self.iterationcount,
            "actionsignaturelist":[[list(action) for action in signature] for signature in self.actionsignaturelist],
        }

    def save_nodecache_checkpoint(self):
        if not isinstance(self.nodelist,SolverNodeStore):
            raise ValueError("disk-backed node cache is not enabled")
        self.nodelist.flush(self.checkpoint_metadata())

    def save_checkpoint(self,path=DEFAULTCHECKPOINT):
        directory=os.path.dirname(os.path.abspath(path))
        os.makedirs(directory,exist_ok=True)
        payload=self.checkpoint_metadata()
        if isinstance(self.nodelist,SolverNodeStore):
            self.nodelist.flush(payload)
        temporary=path+".tmp"
        with gzip.open(temporary,"wt",encoding="utf-8",compresslevel=6,newline="\n") as outputfile:
            outputfile.write(CHECKPOINTFORMAT+"\n")
            json.dump(payload,outputfile,ensure_ascii=False,separators=(",",":"))
            outputfile.write("\n")
            for key,node in self.nodelist.items():
                savednode={
                    "key":[key[0],list(key[1]),list(key[2]),key[3],[list(item) for item in key[4]],[list(item) for item in key[5]]],
                    "node":{
                        "actionindex":node["actionindex"],
                        "regretlist":list(node["regretlist"]),
                        "strategysumlist":list(node["strategysumlist"]),
                        "baselinevaluelist":list(node["baselinevaluelist"]),
                        "laststrategyiteration":node["laststrategyiteration"],
                        "visitcount":node["visitcount"],
                    },
                }
                json.dump(savednode,outputfile,ensure_ascii=False,separators=(",",":"))
                outputfile.write("\n")
        os.replace(temporary,path)

    @classmethod
    def load_checkpoint(cls,path,nodecachepath=None):
        with gzip.open(path,"rt",encoding="utf-8") as inputfile:
            checkpointprefix=inputfile.read(len(CHECKPOINTFORMAT)+1)
            if checkpointprefix==CHECKPOINTFORMAT+"\n":
                payload=json.loads(inputfile.readline())
                savednodelist=(json.loads(line) for line in inputfile if line.strip())
            else:
                inputfile.seek(0)
                payload=json.load(inputfile)
                savednodelist=payload["nodelist"]
            legacyaverageed=payload.get("solvername")==LEGACYSOLVERNAME and payload.get("solverversion") in [25,26,27]
            if payload.get("solvername")==LEGACYSIMPLEAVERAGESOLVERNAME and payload.get("solverversion") in [28,29]:
                legacyaverageed=True
            if (payload.get("solvername")!=SOLVERNAME or payload.get("solverversion")!=SOLVERVERSION) and not legacyaverageed:
                raise ValueError("checkpoint solver version does not match")
            solver=cls(payload["stacklist"],payload["buttonindex"],payload["seed"],payload.get("abstraction","exact"),payload.get("actiontree","initial"),nodecachepath,matchup=payload.get("matchup"))
            solver.iterationcount=payload["iterationcount"]
            for savedsignature in payload.get("actionsignaturelist",[]):
                signature=tuple(tuple(action) for action in savedsignature)
                if solver.action_signature_index(signature)!=len(solver.actionsignaturelist)-1:
                    raise ValueError("checkpoint action signature order is invalid")
            for savednode in savednodelist:
                savedkey=savednode["key"]
                if solver.keytuplecache is None:
                    key=freeze_key_value(savedkey)
                else:
                    key=(
                        savedkey[0],
                        intern_tuple(solver.keytuplecache,freeze_key_value(savedkey[1])),
                        intern_tuple(solver.keytuplecache,freeze_key_value(savedkey[2])),
                        savedkey[3],
                        intern_tuple(solver.keytuplecache,freeze_key_value(savedkey[4])),
                        intern_tuple(solver.keytuplecache,freeze_key_value(savedkey[5])),
                    )
                node=savednode["node"]
                if "laststrategyiteration" not in node:
                    raise ValueError("checkpoint is missing average-strategy iteration state")
                if "actionindex" not in node:
                    if "actions" not in node:
                        raise ValueError("checkpoint is missing action signatures")
                    node["actionindex"]=solver.action_signature_index(tuple(tuple(action) for action in node["actions"]))
                actionindex=node["actionindex"]
                if isinstance(actionindex,bool) or not isinstance(actionindex,int) or actionindex<0 or actionindex>=len(solver.actionsignaturelist):
                    raise ValueError("checkpoint action signature index is invalid")
                if "baselinevaluelist" not in node or len(node["baselinevaluelist"])!=len(solver.actionsignaturelist[actionindex]):
                    raise ValueError("checkpoint is missing action baseline values")
                if isinstance(node["laststrategyiteration"],bool) or not isinstance(node["laststrategyiteration"],int) or node["laststrategyiteration"]>=solver.iterationcount:
                    raise ValueError("checkpoint average-strategy iteration state is invalid")
                strategysumlist=array("d",node["strategysumlist"])
                laststrategyiteration=node["laststrategyiteration"]
                if legacyaverageed:
                    strategysumlist=array("d",[0.0])*len(node["strategysumlist"])
                    laststrategyiteration=-1
                node.pop("actions",None)
                node.pop("playerindex",None)
                node.pop("street",None)
                node.pop("publichistory",None)
                solver.nodelist[key]=SolverNode(
                    actionindex,
                    array("d",node["regretlist"]),
                    strategysumlist,
                    array("d",node["baselinevaluelist"]),
                    laststrategyiteration,
                    node["visitcount"],
                )
            if isinstance(solver.nodelist,SolverNodeStore):
                solver.nodelist.flush(solver.checkpoint_metadata())
        return solver

    @classmethod
    def load_nodecache(cls,path):
        store=SolverNodeStore(path,reseted=False)
        payload=store.load_metadata()
        store.close()
        if payload is None:
            return None
        if payload.get("solvername")!=SOLVERNAME or payload.get("solverversion")!=SOLVERVERSION:
            raise ValueError("disk-backed solver version does not match")
        solver=cls(
            payload["stacklist"],
            payload["buttonindex"],
            payload["seed"],
            payload.get("abstraction","exact"),
            payload.get("actiontree","initial"),
            path,
            False,
            payload.get("matchup"),
        )
        solver.iterationcount=payload["iterationcount"]
        for savedsignature in payload.get("actionsignaturelist",[]):
            signature=tuple(tuple(action) for action in savedsignature)
            if solver.action_signature_index(signature)!=len(solver.actionsignaturelist)-1:
                solver.close()
                raise ValueError("disk-backed action signature order is invalid")
        if len(solver.nodelist)>MAXDISKINFORMATIONSETCOUNT:
            solver.close()
            raise SolverResourceLimitError("disk-backed checkpoint exceeds %s information sets"%MAXDISKINFORMATIONSETCOUNT)
        return solver

    def close(self):
        if isinstance(self.nodelist,SolverNodeStore):
            self.nodelist.close()

    def result(self):
        return {
            "solver":SOLVERNAME,
            "version":SOLVERVERSION,
            "stacklist":self.stacklist,
            "buttonindex":self.buttonindex,
            "matchup":self.matchup,
            "seed":self.seed,
            "abstraction":self.abstraction,
            "actiontree":self.actiontree,
            "iterations":self.iterationcount,
            "infosetcount":len(self.nodelist),
            "counterfactualregret":self.counterfactual_regret_summary(),
            "strategylist":[
                {
                    "playerindex":key[0],
                    "holecardlist":list(key[1]),
                    "boardlist":list(key[2]),
                    "street":key[3],
                    "history":[list(item) for item in key[4]],
                    "observationhistory":[list(item) for item in key[5]],
                    "actions":value["actions"],
                    "frequency":value["frequency"],
                    "visitcount":value["visitcount"],
                    "weight":value["weight"],
                }
                for key,value in self.average_strategy().items()
            ],
            "preflopfrequencylist":self.preflop_frequency_list(),
        }


def selftest_rfi_conditioned_average():
    class Rfiaverageprobe(Solver):
        def check_process_resources(self):
            return None

        def walk(self,state,handlist,boardlist,traverser,chanceweight,samplingreachlog=0.0,averageenabled=True,regretupdatesenabled=True):
            if len(handlist)!=9 or len(boardlist)!=5 or traverser<0 or traverser>=self.playercount or chanceweight<=0.0 or samplingreachlog!=0.0 or averageenabled or regretupdatesenabled or state.get("street") not in ["preflop","flop","turn","river"]:
                raise AssertionError("conditioned RFI action-value sampling must use a complete deal without extra regret or average updates")
            self.conditionedwalkcount=self.conditionedwalkcount+1
            return 0.0

    cardlist=game.CARDLIST
    handlist=[]
    for playerindex in range(9):
        handlist.append((cardlist[playerindex*2],cardlist[playerindex*2+1]))
    boardlist=cardlist[18:23]
    buttonindexlist=[6,0]
    for buttonindex in buttonindexlist:
        probe=object.__new__(Rfiaverageprobe)
        probe.stacklist=[30.0]*9
        probe.playercount=9
        probe.buttonindex=buttonindex
        probe.matchup=None
        probe.actiontree="initial"
        probe.abstraction="exact"
        probe.keytuplecache={}
        probe.actionsignaturecache={}
        probe.actionsignaturelist=[]
        probe.nodelist={}
        probe.iterationcount=4
        probe.conditionedwalkcount=0
        initialstate=statecore.new_state(probe.stacklist,probe.buttonindex)
        prefloporderlist=initialstate["prefloporderlist"]
        rfitargetlist=prefloporderlist[:-1]
        for playerindex in rfitargetlist:
            probe.walk_rfi_conditioned(playerindex,handlist,boardlist,1.0,20261040+playerindex)
        coveredplayerlist=[]
        for context in probe.preflop_frequency_list():
            historyvalided=True
            for historyitem in context["publichistory"]:
                if historyitem[0]!="preflop" or historyitem[2]!="fold":
                    historyvalided=False
            if historyvalided and context["playerindex"] in rfitargetlist and context["frequencymap"]:
                coveredplayerlist.append(context["playerindex"])
                for actionfrequencymap in context["frequencymap"].values():
                    if abs(sum(actionfrequencymap.values())-1.0)>1e-12:
                        raise AssertionError("conditioned RFI average strategy must preserve normalized action frequencies")
        if set(coveredplayerlist)!=set(rfitargetlist) or probe.conditionedwalkcount==0:
            raise AssertionError("conditioned RFI averaging must cover every first-in seat in actual preflop order")
    return True


def selftest():
    class ProbeMemoryInfo(object):
        def __init__(self,privatebytes,ussbytes):
            self.private=privatebytes
            self.uss=ussbytes

    class ProbeProcess(object):
        def __init__(self,privatebytes,ussbytes):
            self.privatebytes=privatebytes
            self.ussbytes=ussbytes

        def memory_info(self):
            return ProbeMemoryInfo(self.privatebytes,None)

        def memory_full_info(self):
            return ProbeMemoryInfo(None,self.ussbytes)

    if process_private_memory(ProbeProcess(1024,2048))!=1024 or process_private_memory(ProbeProcess(None,2048))!=2048 or process_private_memory(ProbeProcess(None,None)) is not None:
        raise AssertionError("private-memory preflight must read Windows private bytes, fall back to USS, and fail closed")
    if regret_plus(0.0,-0.25)!=0.0 or regret_plus(0.1,-0.25)!=0.0 or regret_plus(0.1,0.25)!=0.35:
        raise AssertionError("regret-matching+ must floor cumulative regrets at zero")
    baselinepolicy=[0.3,0.7]
    baselinevalues=[2.0,5.0]
    baselineoutcomeone=baseline_corrected_node_value(baselinepolicy,baselinevalues,0,4.0)
    baselineoutcometwo=baseline_corrected_node_value(baselinepolicy,baselinevalues,1,-1.0)
    baselineexpectation=baselinepolicy[0]*baselineoutcomeone+baselinepolicy[1]*baselineoutcometwo
    trueexpectation=baselinepolicy[0]*4.0+baselinepolicy[1]*-1.0
    if abs(baselineexpectation-trueexpectation)>1e-12:
        raise AssertionError("action baseline correction must preserve the sampled node expectation")
    class Zerorandom(object):
        def random(self):
            return 0.0
    if sample_action([0.0,1.0],Zerorandom())!=1:
        raise AssertionError("sampled actions must not have zero probability")
    if HANDCLASSCOUNT!=169 or HANDCOMBOCOUNT!=1326:
        raise AssertionError("Hold’em hand-class index does not cover 169 classes and 1326 combos")
    probecountlist=[MINSTRATUMSAMPLECOUNT for handclassindex in range(HANDCLASSCOUNT)]
    probesumlist=[]
    probesquaresumlist=[]
    for handclassindex in range(HANDCLASSCOUNT):
        probevalue=1.0
        if handclassindex>0:
            probevalue=3.0
        probesumlist.append([probevalue*MINSTRATUMSAMPLECOUNT])
        probesquaresumlist.append([probevalue*probevalue*MINSTRATUMSAMPLECOUNT])
    probesummary=stratified_ev_summary(probesumlist,probesquaresumlist,probecountlist,1)
    probeexpectation=HANDCLASSPROBABILITYLIST[0]+(1.0-HANDCLASSPROBABILITYLIST[0])*3.0
    if abs(probesummary["evmeanbbperhand"][0]-probeexpectation)>1e-12 or probesummary["ev95halfwidthbb"][0]!=0.0:
        raise AssertionError("stratified EV mean must weight each class by its combo probability")
    probecountlist[0]=MINSTRATUMSAMPLECOUNT-1
    probesummary=stratified_ev_summary(probesumlist,probesquaresumlist,probecountlist,1)
    if probesummary["precisioncomplete"] or probesummary["ev95halfwidthbb"]!=[None]:
        raise AssertionError("stratified EV confidence intervals require enough samples in every class")
    pairindex=HANDCLASSLIST.index("AA")
    suitedindex=HANDCLASSLIST.index("AKs")
    offsuitindex=HANDCLASSLIST.index("AKo")
    if len(HANDCOMBOBYCLASS[HANDCLASSLIST[pairindex]])!=6 or len(HANDCOMBOBYCLASS[HANDCLASSLIST[suitedindex]])!=4 or len(HANDCOMBOBYCLASS[HANDCLASSLIST[offsuitindex]])!=12:
        raise AssertionError("hand-class combo counts are incorrect")
    handlist,boardlist,chanceweight=sample_stratified_deal(9,0,offsuitindex,20261010)
    allcardlist=[]
    for hand in handlist:
        allcardlist.extend(hand)
    allcardlist.extend(boardlist)
    if len(handlist)!=9 or len(boardlist)!=5 or len(set(allcardlist))!=23:
        raise AssertionError("stratified nine-player deal contains invalid card counts")
    if abs(chanceweight-HANDCLASSCOUNT*12/HANDCOMBOCOUNT)>1e-12:
        raise AssertionError("stratified deal importance weight is incorrect")
    comboindexedhandlist=[]
    for comboindex in range(len(HANDCOMBOBYCLASS[HANDCLASSLIST[offsuitindex]])):
        combohandlist,comboboardlist,comboweight=sample_stratified_deal(2,0,offsuitindex,20261010,comboindex)
        comboindexedhandlist.append(combohandlist[0])
    if comboindexedhandlist!=HANDCOMBOBYCLASS[HANDCLASSLIST[offsuitindex]]:
        raise AssertionError("cyclic combo stratification does not cover every combo once")
    rfiprobe=Solver([30.0]*9,6,20261010,"coarse")
    rfiprobe.run_iteration()
    coveredrfiindexlist=[]
    for context in rfiprobe.preflop_frequency_list():
        if context["playerindex"]<8 and len(context["publichistory"])==context["playerindex"]:
            validprefix=True
            for historyindex in range(len(context["publichistory"])):
                if context["publichistory"][historyindex][2]!="fold":
                    validprefix=False
            if validprefix:
                coveredrfiindexlist.append(context["playerindex"])
    if not set(range(8)).issubset(set(coveredrfiindexlist)):
        raise AssertionError("stratified RFI traversal did not reach every non-BB seat")
    averageweightprobe=Solver([2.0]*4,1,20261030,"coarse")
    averagehandlist,averageboardlist=game.sample_deal(4,20261030)
    averagestate=statecore.new_state(averageweightprobe.stacklist,averageweightprobe.buttonindex)
    averageactionlist=statecore.legal_actions(averagestate)
    averagefoldindex=-1
    for actionindex in range(len(averageactionlist)):
        if averageactionlist[actionindex]["kind"]=="fold":
            averagefoldindex=actionindex
    if averagefoldindex<0 or len(averageactionlist)<2:
        raise AssertionError("RFI weighting probe requires a fold and a continuing action")
    averageprefixkey=information_key(0,averagehandlist,averageboardlist,averagestate,"coarse")
    averageprefixnode=averageweightprobe.node_for(averageprefixkey,averageactionlist,0,averagestate)
    averageprefixnode["regretlist"]=[1.0 if actionindex==averagefoldindex else 4.0/(len(averageactionlist)-1) for actionindex in range(len(averageactionlist))]
    averageprefixprobability=current_strategy(averageprefixnode["regretlist"])[averagefoldindex]
    averageweightstate=statecore.apply_action(averagestate,averageactionlist[averagefoldindex])
    averageweightkey=information_key(1,averagehandlist,averageboardlist,averageweightstate,"coarse")
    averageweightprobe.walk_rfi_conditioned(1,averagehandlist,averageboardlist,1.0,20261031)
    averageweightnode=averageweightprobe.nodelist.get(averageweightkey)
    if averageweightnode is None or abs(sum(averageweightnode["strategysumlist"])-1.0)>1e-9 or abs(averageprefixprobability-0.2)>1e-9:
        raise AssertionError("conditioned RFI average strategy must use full chance weight independently of prefix fold probability")
    regretprobe=Solver([100.0,100.0],0)
    regretprobe.iterationcount=2
    regretprobe.nodelist={
        (0,"first"):{"regretlist":[0.1,-0.2,0.3]},
        (1,"second"):{"regretlist":[-0.1,0.5]},
    }
    regretreport=regretprobe.counterfactual_regret_summary()
    if abs(regretreport["maximumaveragepositivecounterfactualregretbb"]-0.25)>1e-12:
        raise AssertionError("counterfactual regret normalization is incorrect")
    selftest_average_strategy_weight()
    selftest_rfi_conditioned_average()
    emptyprobe=Solver([100.0,100.0],0)
    evaluation=emptyprobe.evaluate_average_policy(1)
    if evaluation["fullycovered"] or evaluation["completedhandcount"]!=0 or evaluation["ev95halfwidthbb"]!=[None,None]:
        raise AssertionError("untrained policy evaluation must fail closed")
    checkpointprobe=Solver([100.0,100.0],0,20261010,"coarse","expanded")
    checkpointstate={"street":"river","history":[]}
    checkpointhands=[("As","Ks")]
    checkpointboard=["2c","7d","Js","9h","4c"]
    checkpointkey=information_key(0,checkpointhands,checkpointboard,checkpointstate,"coarse")
    checkpointprobe.node_for(checkpointkey,[{"name":"check","kind":"check","amount":0.0,"allin":False}],0,checkpointstate)
    if len(checkpointkey[5])!=3:
        raise AssertionError("coarse checkpoint probe must retain preflop, flop and turn observations")
    checkpointprobe.iterationcount=20
    checkpointprobe.nodelist[checkpointkey]["strategysumlist"]=array("d",[2.0])
    checkpointprobe.nodelist[checkpointkey]["laststrategyiteration"]=7
    with tempfile.TemporaryDirectory() as temporarydirectory:
        checkpointpath=os.path.join(temporarydirectory,"solver.jsonl.gz")
        checkpointprobe.save_checkpoint(checkpointpath)
        with gzip.open(checkpointpath,"rt",encoding="utf-8") as checkpointfile:
            if checkpointfile.readline().strip()!=CHECKPOINTFORMAT:
                raise AssertionError("checkpoint must use the streaming JSONL format")
        resumedprobe=Solver.load_checkpoint(checkpointpath)
        resumednode=resumedprobe.nodelist.get(checkpointkey)
        if resumedprobe.iterationcount!=20 or resumedprobe.abstraction!="coarse" or resumedprobe.actiontree!="expanded" or resumednode is None or resumednode["laststrategyiteration"]!=7 or list(resumednode["strategysumlist"])!=[2.0]:
            raise AssertionError("checkpoint resume did not preserve average-strategy iteration state")
        legacyv26payload={
            "solvername":LEGACYSOLVERNAME,
            "solverversion":26,
            "stacklist":checkpointprobe.stacklist,
            "buttonindex":checkpointprobe.buttonindex,
            "seed":checkpointprobe.seed,
            "abstraction":checkpointprobe.abstraction,
            "actiontree":checkpointprobe.actiontree,
            "iterationcount":checkpointprobe.iterationcount,
            "actionsignaturelist":[[list(action) for action in signature] for signature in checkpointprobe.actionsignaturelist],
            "nodelist":[],
        }
        for key,node in checkpointprobe.nodelist.items():
            legacyv26payload["nodelist"].append({
                "key":[key[0],list(key[1]),list(key[2]),key[3],[list(item) for item in key[4]],[list(item) for item in key[5]]],
                "node":{
                    "actionindex":node["actionindex"],
                    "regretlist":list(node["regretlist"]),
                    "strategysumlist":list(node["strategysumlist"]),
                    "baselinevaluelist":list(node["baselinevaluelist"]),
                    "laststrategyiteration":node["laststrategyiteration"],
                    "visitcount":node["visitcount"],
                },
            })
        legacyv26path=os.path.join(temporarydirectory,"legacyv26.json.gz")
        with gzip.open(legacyv26path,"wt",encoding="utf-8") as checkpointfile:
            json.dump(legacyv26payload,checkpointfile,ensure_ascii=False,separators=(",",":"))
        legacyv26probe=Solver.load_checkpoint(legacyv26path)
        legacyv26node=legacyv26probe.nodelist.get(checkpointkey)
        if legacyv26probe.iterationcount!=20 or legacyv26node is None or list(legacyv26node["strategysumlist"])!=[0.0] or legacyv26node["laststrategyiteration"]!=-1:
            raise AssertionError("legacy v26 checkpoint did not reset incompatible average policy state")
        legacyv29payload=dict(legacyv26payload)
        legacyv29payload["solvername"]=LEGACYSIMPLEAVERAGESOLVERNAME
        legacyv29payload["solverversion"]=29
        legacyv29path=os.path.join(temporarydirectory,"legacyv29.json.gz")
        with gzip.open(legacyv29path,"wt",encoding="utf-8") as checkpointfile:
            json.dump(legacyv29payload,checkpointfile,ensure_ascii=False,separators=(",",":"))
        legacyv29probe=Solver.load_checkpoint(legacyv29path)
        legacyv29node=legacyv29probe.nodelist.get(checkpointkey)
        if legacyv29probe.iterationcount!=20 or legacyv29node is None or list(legacyv29node["strategysumlist"])!=[0.0] or legacyv29node["laststrategyiteration"]!=-1:
            raise AssertionError("legacy v29 checkpoint did not reset incompatible average policy state")
        legacyv25payload=dict(legacyv26payload)
        legacyv25payload["solverversion"]=25
        legacyv25payload.pop("actionsignaturelist")
        legacyv25payload["nodelist"]=[]
        for key,node in checkpointprobe.nodelist.items():
            legacyv25payload["nodelist"].append({
                "key":[key[0],list(key[1]),list(key[2]),key[3],[list(item) for item in key[4]],[list(item) for item in key[5]]],
                "node":{
                    "actions":[list(action) for action in checkpointprobe.actionsignaturelist[node["actionindex"]]],
                    "regretlist":list(node["regretlist"]),
                    "strategysumlist":list(node["strategysumlist"]),
                    "baselinevaluelist":list(node["baselinevaluelist"]),
                    "laststrategyiteration":node["laststrategyiteration"],
                    "visitcount":node["visitcount"],
                },
            })
        legacyv25path=os.path.join(temporarydirectory,"legacyv25.json.gz")
        with gzip.open(legacyv25path,"wt",encoding="utf-8") as checkpointfile:
            json.dump(legacyv25payload,checkpointfile,ensure_ascii=False,separators=(",",":"))
        legacyv25probe=Solver.load_checkpoint(legacyv25path)
        legacyv25node=legacyv25probe.nodelist.get(checkpointkey)
        if legacyv25probe.iterationcount!=20 or legacyv25node is None or list(legacyv25node["strategysumlist"])!=[0.0] or legacyv25node["laststrategyiteration"]!=-1:
            raise AssertionError("legacy v25 checkpoint did not reset incompatible average policy state")
        diskstorepath=os.path.join(temporarydirectory,"disknodes.sqlite3")
        diskprobe=Solver.load_checkpoint(checkpointpath,diskstorepath)
        disknode=diskprobe.nodelist.get(checkpointkey)
        if disknode is None or len(diskprobe.nodelist)!=1 or disknode["laststrategyiteration"]!=7 or list(disknode["strategysumlist"])!=[2.0]:
            raise AssertionError("disk-backed checkpoint load did not preserve node state")
        diskprobe.close()
        legacydiskpath=os.path.join(temporarydirectory,"legacyv29.sqlite3")
        legacydiskstore=SolverNodeStore(legacydiskpath)
        legacydiskstore.flush({"solvername":LEGACYSIMPLEAVERAGESOLVERNAME,"solverversion":29})
        legacydiskstore.close()
        legacydiskrejected=False
        try:
            Solver.load_nodecache(legacydiskpath)
        except ValueError:
            legacydiskrejected=True
        if not legacydiskrejected:
            raise AssertionError("legacy v29 SQLite nodecache must reject incompatible average-policy state")
        evictionstore=SolverNodeStore(os.path.join(temporarydirectory,"eviction.sqlite3"),1)
        evictionkeyone=(0,("As","Ks"),(),"preflop",(),())
        evictionkeytwo=(0,("Ah","Kh"),(),"preflop",(),())
        evictionstore[evictionkeyone]=SolverNode(0,array("d",[1.0]),array("d",[2.0]),array("d",[3.0]),4,5)
        evictionstore[evictionkeytwo]=SolverNode(0,array("d",[6.0]),array("d",[7.0]),array("d",[8.0]),9,10)
        evictionstore.flush()
        evictionnode=evictionstore.get(evictionkeyone)
        if len(evictionstore)!=2 or evictionnode is None or evictionnode["regretlist"][0]!=1.0 or evictionnode["visitcount"]!=5:
            raise AssertionError("disk-backed node cache did not restore an evicted node")
        evictionstore.close()
        memoryprobe=Solver([100.0,100.0],0,20261010,"coarse","initial")
        diskprobe=Solver([100.0,100.0],0,20261010,"coarse","initial",os.path.join(temporarydirectory,"resume.sqlite3"))
        diskprobe.nodelist.maxcachecount=10
        for iteration in range(2):
            memoryprobe.run_iteration()
            diskprobe.run_iteration()
        diskprobe.save_nodecache_checkpoint()
        nodecachepath=os.path.join(temporarydirectory,"resume.sqlite3")
        diskprobe.close()
        resumedprobe=Solver.load_nodecache(nodecachepath)
        resumedprobe.nodelist.maxcachecount=10
        for iteration in range(2):
            memoryprobe.run_iteration()
            resumedprobe.run_iteration()
        if memoryprobe.preflop_frequency_list()!=resumedprobe.preflop_frequency_list():
            raise AssertionError("disk-backed traversal and checkpoint resume changed the strategy output")
        resumedprobe.close()
    state={"street":"preflop","history":[]}
    handlistone=[("As","Ks"),("Qc","Qd")]
    handlisttwo=[("Ah","Kh"),("Qs","Qh")]
    first=information_key(0,handlistone,[],state)
    second=information_key(0,handlisttwo,[],state)
    if first!=second:
        raise AssertionError("preflop suit-isomorphic hands did not share an information set")
    offsuit=information_key(0,[("As","Kd"),("Qc","Qd")],[],state)
    if first==offsuit:
        raise AssertionError("suited and offsuit starting hands were merged")
    flopstate={"street":"flop","history":[]}
    boardone=["2c","7d","Js"]
    boardtwo=["2d","7h","Jc"]
    coarsefirst=information_key(0,[("As","Kh"),("Qc","Qd")],boardone,flopstate,"coarse")
    coarsesecond=information_key(0,[("Ac","Ks"),("Qd","Qh")],boardtwo,flopstate,"coarse")
    if coarsefirst!=coarsesecond:
        raise AssertionError("coarse postflop information key is not suit-isomorphic")
    boardone=["2c","7d","9h"]
    boardtwo=["9c","2d","7s"]
    flopone=information_key(0,[("As","Ks"),("Qc","Qd")],boardone,flopstate)
    floptwo=information_key(0,[("Ah","Kh"),("Qs","Qh")],boardtwo,flopstate)
    if flopone!=floptwo:
        raise AssertionError("suit-isomorphic flop states were not canonicalized")
    riverstate={"street":"river","history":[]}
    riverboardone=["2c","7d","Js","9h","4c"]
    riverboardtwo=["2c","7d","9h","Js","4c"]
    coarseone=information_key(0,[("As","Kh")],riverboardone,riverstate,"coarse")
    coarsetwo=information_key(0,[("As","Kh")],riverboardtwo,riverstate,"coarse")
    if coarseone[1]!=coarsetwo[1] or coarseone[2]!=coarsetwo[2] or coarseone[5]==coarsetwo[5]:
        raise AssertionError("coarse public information keys must preserve prior street observations")
    print("gtopreflopmccfr suit symmetry selftest passed")


def run_sample(stacklist,buttonindex=0,iterations=1,seed=20261010,checkpoint=None,solver=None,actiontree="initial"):
    if solver is None:
        solver=Solver(stacklist,buttonindex,seed,"exact",actiontree)
    started=time.perf_counter()
    progressinterval=max(1,iterations//10)
    for iteration in range(iterations):
        solver.run_iteration()
        if checkpoint and ((iteration+1)%CHECKPOINTCHUNK==0 or iteration+1==iterations):
            solver.save_checkpoint(checkpoint)
        if iteration==0 or (iteration+1)%progressinterval==0 or iteration+1==iterations:
            print(json.dumps({
                "iteration":solver.iterationcount,
                "infosets":len(solver.nodelist),
                "traversalnodes":solver.traversalnodecount,
                "terminalnodes":solver.terminalnodecount,
                "elapsedseconds":round(time.perf_counter()-started,3),
            },ensure_ascii=False))
    return solver


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--stack",type=float,default=100.0)
    parser.add_argument("--players",type=int,default=2)
    parser.add_argument("--stacks",default="")
    parser.add_argument("--buttonindex",type=int,default=-1)
    parser.add_argument("--iterations",type=int,default=1)
    parser.add_argument("--seed",type=int,default=20261010)
    parser.add_argument("--checkpoint",default="")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--output",default="")
    parser.add_argument("--evaluations",type=int,default=0)
    parser.add_argument("--evaluationseed",type=int,default=20261020)
    parser.add_argument("--abstraction",choices=["exact","coarse"],default="exact")
    parser.add_argument("--actiontree",choices=["initial","expanded"],default="initial")
    parser.add_argument("--selftest",action="store_true")
    arguments=parser.parse_args()
    if arguments.selftest:
        selftest()
    else:
        stacklist=[arguments.stack]*arguments.players
        if arguments.stacks:
            stacklist=[float(value) for value in arguments.stacks.split(",")]
            if len(stacklist)!=arguments.players:
                raise SystemExit("--stacks must contain one value per player")
        buttonindex=arguments.buttonindex
        if buttonindex<0:
            buttonindex=arguments.players-2 if arguments.players==2 else arguments.players-3
        if arguments.resume:
            if not arguments.checkpoint:
                raise SystemExit("--resume requires --checkpoint")
            solver=Solver.load_checkpoint(arguments.checkpoint)
            if solver.stacklist!=game.normalize_stacks(stacklist,len(stacklist)) or solver.buttonindex!=buttonindex or solver.seed!=arguments.seed or solver.abstraction!=arguments.abstraction or solver.actiontree!=arguments.actiontree:
                raise SystemExit("checkpoint scenario does not match command arguments")
        else:
            solver=Solver(stacklist,buttonindex,arguments.seed,arguments.abstraction,arguments.actiontree)
        solver=run_sample(solver.stacklist,solver.buttonindex,arguments.iterations,solver.seed,arguments.checkpoint or None,solver,arguments.actiontree)
        if arguments.evaluations<0:
            raise SystemExit("--evaluations must be zero or greater")
        result=solver.result()
        if arguments.evaluations>0:
            result["averagepolicyevaluation"]=solver.evaluate_average_policy(arguments.evaluations,arguments.evaluationseed)
        if arguments.output:
            with open(arguments.output,"w",encoding="utf-8") as outputfile:
                json.dump(result,outputfile,ensure_ascii=False,separators=(",",":"))
        print(json.dumps({"iterations":solver.iterationcount,"infosets":len(solver.nodelist),"evaluation":result.get("averagepolicyevaluation")},ensure_ascii=False))
