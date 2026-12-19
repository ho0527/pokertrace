# -*- coding: utf-8 -*-
"""有限、完整資訊集樹的精確單方最佳回應 oracle。"""
import math
import json
import sys


MAXEXACTBRNODECOUNT=50000
MAXEXACTBRVALUECOUNT=500000
MAXEXACTBRDEALCOUNT=128
MAXEXACTBRTESTNODECOUNT=5000
MAXEXACTBRRESOURCECHECKINTERVAL=1000


def policy_distribution(node,policymap):
    policykey=(node["playerindex"],node["infoset"])
    distribution=policymap.get(policykey)
    if not isinstance(distribution,dict):
        raise ValueError("policy is missing an information set")
    actionnamelist=[]
    for action in node["actions"]:
        actionnamelist.append(action["name"])
    if set(distribution.keys())!=set(actionnamelist):
        raise ValueError("policy actions do not match the information set")
    probabilitytotal=0.0
    output={}
    for actionname in actionnamelist:
        probability=distribution[actionname]
        if isinstance(probability,bool) or not isinstance(probability,(int,float)) or not math.isfinite(probability) or probability<0.0 or probability>1.0:
            raise ValueError("policy probabilities must be finite values from zero to one")
        probabilitytotal=probabilitytotal+probability
        output[actionname]=float(probability)
    if abs(probabilitytotal-1.0)>1e-12:
        raise ValueError("policy probabilities must sum to one")
    return output


def best_response(rootnode,policymap,playerindex,playercount,maxnodecount=MAXEXACTBRNODECOUNT,maxvaluecount=MAXEXACTBRVALUECOUNT,resourcechecker=None):
    if isinstance(playercount,bool) or not isinstance(playercount,int) or playercount<=0:
        raise ValueError("playercount must be a positive integer")
    if isinstance(playerindex,bool) or not isinstance(playerindex,int) or playerindex<0 or playerindex>=playercount:
        raise ValueError("playerindex is outside the game")
    if not isinstance(policymap,dict):
        raise ValueError("policymap must be a dictionary")
    if isinstance(maxnodecount,bool) or not isinstance(maxnodecount,int) or maxnodecount<=0:
        raise ValueError("maxnodecount must be a positive integer")
    if isinstance(maxvaluecount,bool) or not isinstance(maxvaluecount,int) or maxvaluecount<=0:
        raise ValueError("maxvaluecount must be a positive integer")
    if resourcechecker is not None and not callable(resourcechecker):
        raise ValueError("resourcechecker must be callable")
    infosetmap={}
    visitednodeidset=set()

    def collect(node,counterfactualreach,ownsequencelist):
        if not isinstance(node,dict):
            raise ValueError("every game-tree node must be a dictionary")
        nodeidentity=id(node)
        if nodeidentity in visitednodeidset:
            raise ValueError("the best-response oracle requires a tree without shared nodes")
        visitednodeidset.add(nodeidentity)
        if len(visitednodeidset)>maxnodecount:
            raise RuntimeError("exact best-response tree node limit exceeded")
        if resourcechecker is not None and len(visitednodeidset)%MAXEXACTBRRESOURCECHECKINTERVAL==0:
            resourcechecker()
        nodetype=node.get("type")
        if nodetype=="terminal":
            utilitylist=node.get("utilitylist")
            if not isinstance(utilitylist,list) or len(utilitylist)!=playercount:
                raise ValueError("terminal utility count does not match playercount")
            for utility in utilitylist:
                if isinstance(utility,bool) or not isinstance(utility,(int,float)) or not math.isfinite(utility):
                    raise ValueError("terminal utilities must be finite numbers")
            return
        if nodetype=="chance":
            outcomelist=node.get("outcomes")
            if not isinstance(outcomelist,list) or not outcomelist:
                raise ValueError("chance nodes require outcomes")
            probabilitytotal=0.0
            for outcome in outcomelist:
                probability=outcome.get("probability")
                if isinstance(probability,bool) or not isinstance(probability,(int,float)) or not math.isfinite(probability) or probability<0.0 or probability>1.0:
                    raise ValueError("chance probabilities must be finite values from zero to one")
                probabilitytotal=probabilitytotal+probability
            if abs(probabilitytotal-1.0)>1e-12:
                raise ValueError("chance probabilities must sum to one")
            for outcome in outcomelist:
                nextreach=counterfactualreach*outcome["probability"]
                if counterfactualreach>0.0 and outcome["probability"]>0.0 and nextreach==0.0:
                    raise OverflowError("positive chance reach underflowed to zero")
                collect(outcome["child"],nextreach,ownsequencelist)
            return
        if nodetype!="decision":
            raise ValueError("node type must be chance, decision, or terminal")
        currentplayer=node.get("playerindex")
        if isinstance(currentplayer,bool) or not isinstance(currentplayer,int) or currentplayer<0 or currentplayer>=playercount:
            raise ValueError("decision player is outside the game")
        infoset=node.get("infoset")
        if not isinstance(infoset,str) or not infoset:
            raise ValueError("decision nodes require a non-empty information-set key")
        actionlist=node.get("actions")
        if not isinstance(actionlist,list) or not actionlist:
            raise ValueError("decision nodes require actions")
        actionnamelist=[]
        for action in actionlist:
            if not isinstance(action,dict) or not isinstance(action.get("name"),str) or not action["name"]:
                raise ValueError("each decision action requires a non-empty name")
            actionnamelist.append(action["name"])
        if len(actionnamelist)!=len(set(actionnamelist)):
            raise ValueError("decision action names must be unique")
        probabilitymap=policy_distribution(node,policymap)
        nextownsequencelist=ownsequencelist
        if currentplayer==playerindex:
            if infoset in [sequenceitem[0] for sequenceitem in ownsequencelist]:
                raise ValueError("the same information set cannot recur in a perfect-recall sequence")
            if infoset not in infosetmap:
                infosetmap[infoset]={
                    "actionnamelist":actionnamelist,
                    "ownsequencelist":ownsequencelist,
                    "nodelist":[],
                }
            infosetentry=infosetmap[infoset]
            if infosetentry["actionnamelist"]!=actionnamelist or infosetentry["ownsequencelist"]!=ownsequencelist:
                raise ValueError("information set violates perfect recall or has inconsistent actions")
            infosetentry["nodelist"].append({
                "node":node,
                "counterfactualreach":counterfactualreach,
            })
            for action in actionlist:
                nextownsequencelist=ownsequencelist+((infoset,action["name"]),)
                collect(action["child"],counterfactualreach,nextownsequencelist)
        else:
            for action in actionlist:
                nextreach=counterfactualreach*probabilitymap[action["name"]]
                if counterfactualreach>0.0 and probabilitymap[action["name"]]>0.0 and nextreach==0.0:
                    raise OverflowError("positive opponent reach underflowed to zero")
                collect(action["child"],nextreach,ownsequencelist)

    collect(rootnode,1.0,())
    infosetentrylist=list(infosetmap.items())

    def sequence_depth(infosetentry):
        return len(infosetentry[1]["ownsequencelist"])

    infosetentrylist.sort(key=sequence_depth,reverse=True)
    bestresponseaction={}
    counterfactualactionvalues={}
    valuevisitcountlist=[0]

    def value(node,usebestresponse):
        valuevisitcountlist[0]=valuevisitcountlist[0]+1
        if valuevisitcountlist[0]>maxvaluecount:
            raise RuntimeError("exact best-response value evaluation limit exceeded")
        if resourcechecker is not None and valuevisitcountlist[0]%MAXEXACTBRRESOURCECHECKINTERVAL==0:
            resourcechecker()
        nodetype=node["type"]
        if nodetype=="terminal":
            return float(node["utilitylist"][playerindex])
        if nodetype=="chance":
            nodevalue=0.0
            for outcome in node["outcomes"]:
                nodevalue=nodevalue+outcome["probability"]*value(outcome["child"],usebestresponse)
            return nodevalue
        currentplayer=node["playerindex"]
        if currentplayer==playerindex and usebestresponse:
            selectedaction=bestresponseaction.get(node["infoset"])
            if selectedaction is None:
                raise ValueError("best-response information sets are not in backward order")
            for action in node["actions"]:
                if action["name"]==selectedaction:
                    return value(action["child"],usebestresponse)
            raise ValueError("selected best-response action is missing")
        probabilitymap=policy_distribution(node,policymap)
        nodevalue=0.0
        for action in node["actions"]:
            nodevalue=nodevalue+probabilitymap[action["name"]]*value(action["child"],usebestresponse)
        return nodevalue

    for infoset,infosetentry in infosetentrylist:
        actionvaluelist=[]
        for actionindex in range(len(infosetentry["actionnamelist"])):
            actionname=infosetentry["actionnamelist"][actionindex]
            actionvalue=0.0
            for stateentry in infosetentry["nodelist"]:
                node=stateentry["node"]
                actionvalue=actionvalue+stateentry["counterfactualreach"]*value(node["actions"][actionindex]["child"],True)
            actionvaluelist.append((actionname,actionvalue))
        selectedaction=actionvaluelist[0][0]
        selectedvalue=actionvaluelist[0][1]
        for actionname,actionvalue in actionvaluelist[1:]:
            if actionvalue>selectedvalue:
                selectedaction=actionname
                selectedvalue=actionvalue
        bestresponseaction[infoset]=selectedaction
        counterfactualactionvalues[infoset]={}
        for actionname,actionvalue in actionvaluelist:
            counterfactualactionvalues[infoset][actionname]=actionvalue

    onpolicyvalue=value(rootnode,False)
    bestresponsevalue=value(rootnode,True)
    deviationgain=bestresponsevalue-onpolicyvalue
    if deviationgain<-1e-10:
        raise AssertionError("best response value is below the on-policy value")
    return {
        "bestresponseaction":bestresponseaction,
        "counterfactualactionvalues":counterfactualactionvalues,
        "onpolicyvalue":onpolicyvalue,
        "bestresponsevalue":bestresponsevalue,
        "deviationgain":deviationgain,
        "treenodecount":len(visitednodeidset),
    }


def poker_action_signature(actionlist):
    signature=[]
    for action in actionlist:
        if not isinstance(action,dict) or not isinstance(action.get("name"),str) or not isinstance(action.get("kind"),str):
            raise ValueError("poker actions must include a name and kind")
        amount=action.get("amount")
        allin=action.get("allin")
        if isinstance(amount,bool) or not isinstance(amount,(int,float)) or not math.isfinite(amount) or not isinstance(allin,bool):
            raise ValueError("poker actions must include a finite amount and boolean allin flag")
        signature.append((action["name"],action["kind"],round(float(amount),8),allin))
    return tuple(signature)


def average_strategy_policy(averagestrategymap,infosetkey,actionlist):
    entry=averagestrategymap.get(infosetkey)
    if not isinstance(entry,dict):
        raise ValueError("average strategy is missing a reachable poker information set")
    sourceactionlist=entry.get("actions")
    frequencylist=entry.get("frequency")
    if not isinstance(sourceactionlist,list) or poker_action_signature(sourceactionlist)!=poker_action_signature(actionlist):
        raise ValueError("average strategy actions do not match the reachable poker state")
    if not isinstance(frequencylist,list) or len(frequencylist)!=len(actionlist):
        raise ValueError("average strategy has no complete frequency vector for a reachable poker state")
    distribution={}
    for index in range(len(actionlist)):
        distribution[actionlist[index]["name"]]=frequencylist[index]
    return distribution


class SolverAveragePolicyProvider(object):
    """只讀取目前最佳回應樹實際觸及的 solver 平均策略資訊集。"""

    def __init__(self,solver):
        self.solver=solver

    def __call__(self,infosetkey,actionlist):
        node=self.solver.nodelist.get(infosetkey)
        if node is None:
            raise ValueError("solver average strategy is missing a reachable information set")
        actionindex=node["actionindex"]
        if isinstance(actionindex,bool) or not isinstance(actionindex,int) or actionindex<0 or actionindex>=len(self.solver.actionsignaturelist):
            raise ValueError("solver average strategy has an invalid action signature index")
        sourceactionlist=[]
        for action in self.solver.actionsignaturelist[actionindex]:
            if not isinstance(action,(tuple,list)) or len(action)!=4:
                raise ValueError("solver average strategy has a malformed action signature")
            sourceactionlist.append({
                "name":action[0],
                "kind":action[1],
                "amount":action[2],
                "allin":action[3],
            })
        if poker_action_signature(sourceactionlist)!=poker_action_signature(actionlist):
            raise ValueError("solver average strategy actions do not match the reachable poker state")
        strategysumlist=node["strategysumlist"]
        if len(strategysumlist)!=len(actionlist):
            raise ValueError("solver average strategy has an incomplete frequency vector")
        total=0.0
        for value in strategysumlist:
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0.0:
                raise ValueError("solver average strategy contains an invalid cumulative frequency")
            total=total+value
        if not math.isfinite(total) or total<=1e-15:
            raise ValueError("solver average strategy has no visited frequency for a reachable state")
        distribution={}
        for index in range(len(actionlist)):
            distribution[actionlist[index]["name"]]=strategysumlist[index]/total
        return distribution

    def check_resources(self):
        resourcechecker=getattr(self.solver,"check_process_resources",None)
        if callable(resourcechecker):
            resourcechecker()


def build_poker_policy_tree(rootstate,deallist,strategymap,actiontree="initial",abstraction="exact",maxnodecount=MAXEXACTBRNODECOUNT):
    import gtopreflopgame as game
    import gtopreflopmccfr as mccfr
    import gtopreflopstate as statecore

    if not isinstance(rootstate,dict) or not isinstance(deallist,list) or not deallist:
        raise ValueError("a root state and at least one complete deal are required")
    if not callable(strategymap) and not isinstance(strategymap,dict):
        raise ValueError("strategymap must be an average strategy map or policy provider")
    if isinstance(maxnodecount,bool) or not isinstance(maxnodecount,int) or maxnodecount<=0:
        raise ValueError("maxnodecount must be a positive integer")
    if len(deallist)>=maxnodecount:
        raise RuntimeError("exact best-response tree node limit exceeded")
    if len(deallist)>MAXEXACTBRDEALCOUNT:
        raise RuntimeError("exact best-response deal list limit exceeded")
    game.postflop_bet_fractions(actiontree)
    if abstraction not in ["exact","coarse"]:
        raise ValueError("abstraction must be exact or coarse")
    playercount=len(rootstate.get("stacklist",[]))
    if playercount<2 or playercount>9:
        raise ValueError("root state must contain between two and nine players")
    normalizeddeallist=[]
    probabilitytotal=0.0
    for deal in deallist:
        if not isinstance(deal,dict):
            raise ValueError("each deal must be a dictionary")
        probability=deal.get("probability")
        handlist=deal.get("handlist")
        boardlist=deal.get("boardlist")
        if isinstance(probability,bool) or not isinstance(probability,(int,float)) or not math.isfinite(probability) or probability<=0.0 or probability>1.0:
            raise ValueError("deal probabilities must be finite positive values no greater than one")
        if not isinstance(handlist,list) or len(handlist)!=playercount or not isinstance(boardlist,list) or len(boardlist)!=5:
            raise ValueError("each deal must have one two-card hand per player and a five-card board")
        usedcardset=set()
        for hand in handlist:
            if not isinstance(hand,(list,tuple)) or len(hand)!=2:
                raise ValueError("each dealt hand must contain two cards")
            for card in hand:
                if not isinstance(card,str) or card not in game.CARDOBJECT or card in usedcardset:
                    raise ValueError("dealt private cards must be valid and unique")
                usedcardset.add(card)
        for card in boardlist:
            if not isinstance(card,str) or card not in game.CARDOBJECT or card in usedcardset:
                raise ValueError("dealt board cards must be valid and unique")
            usedcardset.add(card)
        scorelist=game.hand_scores(handlist,boardlist)
        normalizeddeallist.append({
            "probability":float(probability),
            "handlist":handlist,
            "boardlist":boardlist,
            "scorelist":scorelist,
        })
        probabilitytotal=probabilitytotal+probability
    if abs(probabilitytotal-1.0)>1e-12:
        raise ValueError("deal probabilities must sum to one")

    nodecountlist=[1]
    policycache={}
    policymap={}

    def addnode():
        nodecountlist[0]=nodecountlist[0]+1
        if nodecountlist[0]>maxnodecount:
            raise RuntimeError("exact best-response tree node limit exceeded")
        if nodecountlist[0]%MAXEXACTBRRESOURCECHECKINTERVAL==0:
            resourcechecker=getattr(strategymap,"check_resources",None)
            if callable(resourcechecker):
                resourcechecker()

    def buildstate(state,deal):
        if statecore.terminal(state):
            activeplayerlist=statecore.active_playerlist(state)
            scorelist=deal["scorelist"] if len(activeplayerlist)>1 else None
            return {"type":"terminal","utilitylist":statecore.utilitylist(state,scorelist)}
        if statecore.round_complete(state):
            return buildstate(statecore.advance_street(state),deal)
        playerindex=state.get("currentplayer")
        if isinstance(playerindex,bool) or not isinstance(playerindex,int) or playerindex<0 or playerindex>=playercount:
            raise ValueError("nonterminal poker state has no valid current player")
        actionlist=statecore.legal_actions(state,actiontree)
        if not actionlist:
            raise ValueError("nonterminal poker state has no legal action")
        infosetkey=mccfr.information_key(playerindex,deal["handlist"],deal["boardlist"],state,abstraction)
        infosettext=json.dumps(infosetkey,ensure_ascii=False,separators=(",",":"))
        cached=policycache.get(infosetkey)
        if cached is None:
            if callable(strategymap):
                distribution=strategymap(infosetkey,actionlist)
            else:
                distribution=average_strategy_policy(strategymap,infosetkey,actionlist)
            if not isinstance(distribution,dict):
                raise ValueError("policy provider must return an action-probability dictionary")
            cached={"actionsignature":poker_action_signature(actionlist),"distribution":distribution.copy()}
            policycache[infosetkey]=cached
        elif cached["actionsignature"]!=poker_action_signature(actionlist):
            raise ValueError("one poker information set produced incompatible legal actions")
        policymap[(playerindex,infosettext)]=cached["distribution"]
        policynode={"playerindex":playerindex,"infoset":infosettext,"actions":actionlist}
        policy_distribution(policynode,policymap)
        treenode={
            "type":"decision",
            "playerindex":playerindex,
            "infoset":infosettext,
            "actions":[],
        }
        for action in actionlist:
            addnode()
            childstate=statecore.apply_action(state,action,actiontree)
            treenode["actions"].append({
                "name":action["name"],
                "kind":action["kind"],
                "amount":action["amount"],
                "allin":action["allin"],
                "child":buildstate(childstate,deal),
            })
        return treenode

    rootnode={"type":"chance","outcomes":[]}
    for deal in normalizeddeallist:
        addnode()
        rootnode["outcomes"].append({
            "probability":deal["probability"],
            "child":buildstate(rootstate,deal),
        })
    if nodecountlist[0]>maxnodecount:
        raise RuntimeError("exact best-response tree node limit exceeded")
    return rootnode,policymap,nodecountlist[0]


def poker_best_response(rootstate,deallist,strategymap,playerindex,actiontree="initial",abstraction="exact",maxnodecount=MAXEXACTBRNODECOUNT,maxvaluecount=MAXEXACTBRVALUECOUNT):
    rootnode,policymap,builtnodecount=build_poker_policy_tree(rootstate,deallist,strategymap,actiontree,abstraction,maxnodecount)
    resourcechecker=getattr(strategymap,"check_resources",None)
    result=best_response(rootnode,policymap,playerindex,len(rootstate["stacklist"]),maxnodecount,maxvaluecount,resourcechecker)
    result["status"]="finite-support-diagnostic"
    result["fullycovered"]=False
    result["confidencelevel"]=None
    result["builtnodecount"]=builtnodecount
    result["dealcount"]=len(deallist)
    return result


def poker_utility_range(rootstate):
    if not isinstance(rootstate,dict):
        raise ValueError("rootstate must be a dictionary")
    stacklist=rootstate.get("stacklist")
    if not isinstance(stacklist,list) or not stacklist:
        raise ValueError("rootstate must include a non-empty stacklist")
    contributionlist=rootstate.get("contributionlist",[0.0]*len(stacklist))
    if not isinstance(contributionlist,list) or len(contributionlist)!=len(stacklist):
        raise ValueError("rootstate contributionlist must match stacklist")
    currenttotal=0.0
    for index in range(len(stacklist)):
        stack=stacklist[index]
        contribution=contributionlist[index]
        if isinstance(stack,bool) or not isinstance(stack,(int,float)) or not math.isfinite(stack) or stack<0.0:
            raise ValueError("rootstate stacks must be non-negative finite numbers")
        if isinstance(contribution,bool) or not isinstance(contribution,(int,float)) or not math.isfinite(contribution) or contribution<0.0:
            raise ValueError("rootstate contributions must be non-negative finite numbers")
        currenttotal=currenttotal+stack+contribution
    startstacklist=rootstate.get("startstacklist")
    if startstacklist is not None:
        if not isinstance(startstacklist,list) or len(startstacklist)!=len(stacklist):
            raise ValueError("rootstate startstacklist must match stacklist")
        totalstack=0.0
        for stack in startstacklist:
            if isinstance(stack,bool) or not isinstance(stack,(int,float)) or not math.isfinite(stack) or stack<0.0:
                raise ValueError("rootstate starting stacks must be non-negative finite numbers")
            totalstack=totalstack+stack
        if abs(totalstack-currenttotal)>1e-8:
            raise ValueError("rootstate starting stacks do not match remaining stacks and contributions")
    else:
        totalstack=currenttotal
    deadpot=rootstate.get("deadpot",0.0)
    if isinstance(deadpot,bool) or not isinstance(deadpot,(int,float)) or not math.isfinite(deadpot) or deadpot<0.0:
        raise ValueError("rootstate deadpot must be a non-negative finite number")
    return totalstack+deadpot


def poker_best_response_batch(rootstate,deallist,strategymap,actiontree="initial",abstraction="exact",maxnodecount=MAXEXACTBRNODECOUNT,maxvaluecount=MAXEXACTBRVALUECOUNT):
    rootnode,policymap,builtnodecount=build_poker_policy_tree(rootstate,deallist,strategymap,actiontree,abstraction,maxnodecount)
    playercount=len(rootstate["stacklist"])
    utilityrange=poker_utility_range(rootstate)
    resourcechecker=getattr(strategymap,"check_resources",None)
    playerlist=[]
    for playerindex in range(playercount):
        result=best_response(rootnode,policymap,playerindex,playercount,maxnodecount,maxvaluecount,resourcechecker)
        deviationgain=result["deviationgain"]
        if deviationgain<-1e-10 or deviationgain>utilityrange+1e-8:
            raise AssertionError("poker best-response gain exceeded the zero-sum utility range")
        if deviationgain<0.0:
            deviationgain=0.0
        playerlist.append({
            "playerindex":playerindex,
            "onpolicyvaluebb":result["onpolicyvalue"],
            "bestresponsevaluebb":result["bestresponsevalue"],
            "deviationgainbb":deviationgain,
        })
    return {
        "status":"finite-sample-batch",
        "fullycovered":False,
        "confidencelevel":None,
        "dealcount":len(deallist),
        "builtnodecount":builtnodecount,
        "utilityrangebb":utilityrange,
        "playerlist":playerlist,
    }


def deviation_confidence_upper_bound(deviationgainlist,utilityrange,confidencelevel):
    """以獨立樣本批次的精確最佳回應差，計算全 chance game 的單側上界。

    樣本最佳回應差的期望不低於全局最佳回應差；單批值仍可能低於真值。
    批次差在零與效用跨度間，因此可對獨立批次平均值套用 Hoeffding 上界。
    呼叫端必須確保批次獨立、
    每批抽樣來自完整 chance 分布，而且每批都精確求得有限樣本最佳回應。
    """
    if not isinstance(deviationgainlist,list) or not deviationgainlist:
        raise ValueError("deviationgainlist must contain independent batch gains")
    if isinstance(utilityrange,bool) or not isinstance(utilityrange,(int,float)) or not math.isfinite(utilityrange) or utilityrange<=0.0:
        raise ValueError("utilityrange must be a positive finite number")
    if isinstance(confidencelevel,bool) or not isinstance(confidencelevel,(int,float)) or not math.isfinite(confidencelevel) or confidencelevel<=0.0 or confidencelevel>=1.0:
        raise ValueError("confidencelevel must be between zero and one")
    gainsum=0.0
    for deviationgain in deviationgainlist:
        if isinstance(deviationgain,bool) or not isinstance(deviationgain,(int,float)) or not math.isfinite(deviationgain) or deviationgain<0.0 or deviationgain>utilityrange:
            raise ValueError("each batch gain must be within the utility range")
        gainsum=gainsum+deviationgain
    samplecount=len(deviationgainlist)
    samplemean=gainsum/samplecount
    confidenceerror=utilityrange*math.sqrt(-math.log(1.0-confidencelevel)/(2.0*samplecount))
    upperbound=min(float(utilityrange),samplemean+confidenceerror)
    return {
        "method":"jensen-hoeffding-independent-batches-v1",
        "confidencelevel":float(confidencelevel),
        "samplecount":samplecount,
        "samplemeanbb":samplemean,
        "confidenceerrorbb":confidenceerror,
        "upperboundbb":upperbound,
        "utilityrangebb":float(utilityrange),
    }


def selftest_deviation_confidence_upper_bound():
    def hidden_decision(hiddenstate):
        if hiddenstate=="high":
            takeutility=2.0
            safeutility=0.0
        else:
            takeutility=0.0
            safeutility=1.0
        return {
            "type":"decision",
            "playerindex":0,
            "infoset":"same-observation",
            "actions":[
                {"name":"take","child":{"type":"terminal","utilitylist":[takeutility,-takeutility]}},
                {"name":"safe","child":{"type":"terminal","utilitylist":[safeutility,-safeutility]}},
            ],
        }

    policymap={(0,"same-observation"): {"take":0.0,"safe":1.0}}
    fullrootnode={
        "type":"chance",
        "outcomes":[
            {"probability":0.5,"child":hidden_decision("high")},
            {"probability":0.5,"child":hidden_decision("low")},
        ],
    }
    fullresult=best_response(fullrootnode,policymap,0,2)
    batchoutcomelist=[("high","high"),("high","low"),("low","high"),("low","low")]
    batchgainlist=[]
    for batchoutcome in batchoutcomelist:
        batchrootnode={"type":"chance","outcomes":[]}
        for hiddenstate in batchoutcome:
            batchrootnode["outcomes"].append({"probability":0.5,"child":hidden_decision(hiddenstate)})
        batchresult=best_response(batchrootnode,policymap,0,2)
        batchgainlist.append(batchresult["deviationgain"])
    batchmean=sum(batchgainlist)/len(batchgainlist)
    if abs(fullresult["deviationgain"]-0.5)>1e-12 or batchgainlist!=[2.0,0.5,0.5,0.0] or batchmean<fullresult["deviationgain"]:
        raise AssertionError("sampled best-response gains must have expectation at least as large as the full-chance gain")
    report=deviation_confidence_upper_bound(batchgainlist,2.0,0.95)
    if report["method"]!="jensen-hoeffding-independent-batches-v1" or report["samplecount"]!=4 or report["upperboundbb"]<fullresult["deviationgain"] or report["samplemeanbb"]!=batchmean:
        raise AssertionError("the one-sided confidence upper bound did not cover the exact full-chance deviation")
    rejectedlist=[[-0.01,0.1],[2.01,0.1],[float("nan"),0.1]]
    for invalidgainlist in rejectedlist:
        try:
            deviation_confidence_upper_bound(invalidgainlist,2.0,0.95)
        except ValueError:
            pass
        else:
            raise AssertionError("out-of-range or non-finite batch gains must be rejected")
    return True


def selftest():
    def terminal(playerutility):
        return {"type":"terminal","utilitylist":[playerutility,0.0,0.0]}

    def hidden_decision(playerutility):
        return {
            "type":"decision",
            "playerindex":0,
            "infoset":"hidden",
            "actions":[
                {"name":"call","child":terminal(playerutility)},
                {"name":"fold","child":terminal(0.0)},
            ],
        }

    def opponent_decision(infoset,playerutility):
        return {
            "type":"decision",
            "playerindex":2,
            "infoset":infoset,
            "actions":[
                {"name":"u","child":hidden_decision(playerutility)},
                {"name":"v","child":hidden_decision(playerutility)},
            ],
        }

    rootnode={
        "type":"decision",
        "playerindex":0,
        "infoset":"pre",
        "actions":[
            {
                "name":"enter",
                "child":{
                    "type":"chance",
                    "outcomes":[
                        {
                            "probability":0.5,
                            "child":{
                                "type":"decision",
                                "playerindex":1,
                                "infoset":"red",
                                "actions":[
                                    {"name":"x","child":opponent_decision("redx",3.0)},
                                    {"name":"y","child":opponent_decision("redy",-1.0)},
                                ],
                            },
                        },
                        {
                            "probability":0.5,
                            "child":{
                                "type":"decision",
                                "playerindex":1,
                                "infoset":"blue",
                                "actions":[
                                    {"name":"x","child":opponent_decision("bluex",-2.0)},
                                    {"name":"y","child":opponent_decision("bluey",4.0)},
                                ],
                            },
                        },
                    ],
                },
            },
            {"name":"fold","child":terminal(0.0)},
        ],
    }
    policymap={
        (0,"pre"):{"enter":0.25,"fold":0.75},
        (0,"hidden"):{"call":0.4,"fold":0.6},
        (1,"red"):{"x":0.9,"y":0.1},
        (1,"blue"):{"x":0.2,"y":0.8},
        (2,"redx"):{"u":0.25,"v":0.75},
        (2,"redy"):{"u":0.6,"v":0.4},
        (2,"bluex"):{"u":0.35,"v":0.65},
        (2,"bluey"):{"u":0.8,"v":0.2},
    }
    result=best_response(rootnode,policymap,0,3)
    if result["bestresponseaction"]!={"hidden":"call","pre":"enter"}:
        raise AssertionError("best response did not aggregate hidden states into information sets")
    if abs(result["counterfactualactionvalues"]["hidden"]["call"]-2.7)>1e-12:
        raise AssertionError("counterfactual value included own reach or omitted hidden-state reach")
    if abs(result["counterfactualactionvalues"]["hidden"]["fold"])>1e-12:
        raise AssertionError("fold counterfactual value is incorrect")
    if abs(result["onpolicyvalue"]-0.27)>1e-12 or abs(result["bestresponsevalue"]-2.7)>1e-12 or abs(result["deviationgain"]-2.43)>1e-12:
        raise AssertionError("best-response or on-policy value is incorrect")
    try:
        best_response(rootnode,policymap,0,3,1,MAXEXACTBRVALUECOUNT)
    except RuntimeError:
        pass
    else:
        raise AssertionError("the exact best-response node limit did not stop an oversized tree")
    try:
        best_response(rootnode,policymap,0,3,MAXEXACTBRNODECOUNT,1)
    except RuntimeError:
        pass
    else:
        raise AssertionError("the exact best-response evaluation limit did not stop excess work")
    import gtopreflopmccfr as mccfr
    import gtopreflopstate as statecore

    def uniform_policy(infosetkey,actionlist):
        probability=1.0/len(actionlist)
        distribution={}
        for action in actionlist:
            distribution[action["name"]]=probability
        return distribution

    def apply_named_action(state,actionname):
        selectedaction=None
        for action in statecore.legal_actions(state):
            if action["name"]==actionname:
                selectedaction=action
        if selectedaction is None:
            raise AssertionError("the nine-player fixture requested an unavailable action")
        return statecore.apply_action(state,selectedaction)

    def collectstreets(node,streetset):
        if node["type"]=="decision":
            infoset=json.loads(node["infoset"])
            streetset.add(infoset[3])
            for action in node["actions"]:
                collectstreets(action["child"],streetset)
        elif node["type"]=="chance":
            for outcome in node["outcomes"]:
                collectstreets(outcome["child"],streetset)

    def collectstreetvisitcounts(node,streetvisitcountmap):
        if node["type"]=="decision":
            infoset=json.loads(node["infoset"])
            street=infoset[3]
            if street not in streetvisitcountmap:
                streetvisitcountmap[street]={}
            streetvisitcountmap[street][node["infoset"]]=streetvisitcountmap[street].get(node["infoset"],0)+1
            for action in node["actions"]:
                collectstreetvisitcounts(action["child"],streetvisitcountmap)
        elif node["type"]=="chance":
            for outcome in node["outcomes"]:
                collectstreetvisitcounts(outcome["child"],streetvisitcountmap)

    def collectplayers(node,playerset):
        if node["type"]=="decision":
            playerset.add(node["playerindex"])
            for action in node["actions"]:
                collectplayers(action["child"],playerset)
        elif node["type"]=="chance":
            for outcome in node["outcomes"]:
                collectplayers(outcome["child"],playerset)

    def collectaverage(node,averagestrategymap):
        if node["type"]=="decision":
            infosetkey=mccfr.freeze_key_value(json.loads(node["infoset"]))
            distribution=pokerpolicymap[(node["playerindex"],node["infoset"])]
            actionlist=[]
            frequencylist=[]
            for action in node["actions"]:
                actionlist.append({
                    "name":action["name"],
                    "kind":action["kind"],
                    "amount":action["amount"],
                    "allin":action["allin"],
                })
                frequencylist.append(distribution[action["name"]])
            existing=averagestrategymap.get(infosetkey)
            if existing is None:
                averagestrategymap[infosetkey]={"actions":actionlist,"frequency":frequencylist}
            elif poker_action_signature(existing["actions"])!=poker_action_signature(actionlist) or existing["frequency"]!=frequencylist:
                raise AssertionError("one information set produced inconsistent average strategy data")
            for action in node["actions"]:
                collectaverage(action["child"],averagestrategymap)
        elif node["type"]=="chance":
            for outcome in node["outcomes"]:
                collectaverage(outcome["child"],averagestrategymap)

    class FakeSolver(object):
        def __init__(self):
            self.nodelist={}
            self.actionsignaturelist=[]
            self.actionsignaturecache={}
            self.resourcecheckcount=0

        def check_process_resources(self):
            self.resourcecheckcount=self.resourcecheckcount+1

    def makefakeaveragesolver(averagestrategymap):
        solver=FakeSolver()
        for infosetkey,entry in averagestrategymap.items():
            signature=mccfr.action_signature(entry["actions"])
            actionindex=solver.actionsignaturecache.get(signature)
            if actionindex is None:
                actionindex=len(solver.actionsignaturelist)
                solver.actionsignaturecache[signature]=actionindex
                solver.actionsignaturelist.append(signature)
            solver.nodelist[infosetkey]={
                "actionindex":actionindex,
                "strategysumlist":[frequency*100.0 for frequency in entry["frequency"]],
            }
        return solver

    pokerrootstate=statecore.new_state([1.5,1.5],0)
    deallist=[
        {
            "probability":0.5,
            "handlist":[("As","Ks"),("Qc","Qd")],
            "boardlist":["2c","3d","4h","5s","9c"],
        },
        {
            "probability":0.5,
            "handlist":[("As","Ks"),("Jc","Jd")],
            "boardlist":["2c","3d","4h","5s","9c"],
        },
    ]
    pokerrootnode,pokerpolicymap,pokernodecount=build_poker_policy_tree(pokerrootstate,deallist,uniform_policy,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    pokerstreets=set()
    collectstreets(pokerrootnode,pokerstreets)
    averagestrategymap={}
    collectaverage(pokerrootnode,averagestrategymap)
    callbackresult=best_response(pokerrootnode,pokerpolicymap,0,2,MAXEXACTBRTESTNODECOUNT,MAXEXACTBRVALUECOUNT)
    pokerresult=poker_best_response(pokerrootstate,deallist,averagestrategymap,0,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    pokerbatchresult=poker_best_response_batch(pokerrootstate,deallist,averagestrategymap,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    callbackplayeroneresult=best_response(pokerrootnode,pokerpolicymap,1,2,MAXEXACTBRTESTNODECOUNT,MAXEXACTBRVALUECOUNT)
    matchupstate=statecore.new_state([100.0,80.0],0,"UTG1vUTG")
    streamsolver=makefakeaveragesolver(averagestrategymap)
    streamprovider=SolverAveragePolicyProvider(streamsolver)
    streamedresult=poker_best_response(pokerrootstate,deallist,streamprovider,0,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    streamprovider.check_resources()
    if not {"preflop","flop","turn","river"}.issubset(pokerstreets):
        raise AssertionError("the poker best-response tree did not preserve all four betting streets")
    if pokernodecount>=MAXEXACTBRTESTNODECOUNT or pokerresult["builtnodecount"]!=pokernodecount:
        raise AssertionError("the bounded poker tree node count is incorrect")
    if pokerresult["deviationgain"]<-1e-10 or not math.isfinite(pokerresult["onpolicyvalue"]):
        raise AssertionError("the real poker state best response produced invalid values")
    if pokerresult["status"]!="finite-support-diagnostic" or pokerresult["fullycovered"] or pokerresult["confidencelevel"] is not None:
        raise AssertionError("a finite deal list must never produce a full-game best-response certificate")
    if pokerbatchresult["status"]!="finite-sample-batch" or pokerbatchresult["fullycovered"] or pokerbatchresult["confidencelevel"] is not None or len(pokerbatchresult["playerlist"])!=2:
        raise AssertionError("a finite poker batch must retain its diagnostic status and include every player")
    if poker_utility_range(matchupstate)!=181.5 or abs(pokerbatchresult["utilityrangebb"]-3.0)>1e-12:
        raise AssertionError("poker utility ranges must include starting stacks and dead money")
    if abs(pokerbatchresult["playerlist"][0]["deviationgainbb"]-pokerresult["deviationgain"])>1e-12 or abs(pokerbatchresult["playerlist"][1]["deviationgainbb"]-callbackplayeroneresult["deviationgain"])>1e-12:
        raise AssertionError("multi-player batch best responses must match independent seat evaluations")
    try:
        build_poker_policy_tree(pokerrootstate,deallist,{},maxnodecount=MAXEXACTBRTESTNODECOUNT)
    except ValueError:
        pass
    else:
        raise AssertionError("a missing average-strategy information set must not receive a fallback policy")
    try:
        build_poker_policy_tree(pokerrootstate,deallist*(MAXEXACTBRDEALCOUNT+1),uniform_policy,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    except RuntimeError:
        pass
    else:
        raise AssertionError("the exact best-response deal limit did not stop an oversized input")
    if abs(pokerresult["onpolicyvalue"]-callbackresult["onpolicyvalue"])>1e-12 or abs(pokerresult["bestresponsevalue"]-callbackresult["bestresponsevalue"])>1e-12:
        raise AssertionError("MCCFR average-strategy records changed the real poker best-response result")
    if abs(streamedresult["onpolicyvalue"]-callbackresult["onpolicyvalue"])>1e-12 or abs(streamedresult["bestresponsevalue"]-callbackresult["bestresponsevalue"])>1e-12:
        raise AssertionError("lazy solver-node average-strategy reads changed the best-response result")
    if streamsolver.resourcecheckcount<streamedresult["builtnodecount"]//MAXEXACTBRRESOURCECHECKINTERVAL+1:
        raise AssertionError("the lazy solver provider did not invoke its resource check at the configured node interval")

    runoutdeallist=[
        {
            "probability":0.5,
            "handlist":[("As","Ks"),("Qc","Qd")],
            "boardlist":["2c","3d","4h","5s","9c"],
        },
        {
            "probability":0.5,
            "handlist":[("As","Ks"),("Qc","Qd")],
            "boardlist":["2c","3d","4h","5s","9h"],
        },
    ]
    runoutrootnode,runoutpolicymap,runoutnodecount=build_poker_policy_tree(pokerrootstate,runoutdeallist,uniform_policy,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    runoutstreetvisitcountmap={}
    if not runoutpolicymap:
        raise AssertionError("the two-runout fixture did not produce any poker decision policies")
    collectstreetvisitcounts(runoutrootnode,runoutstreetvisitcountmap)
    for street in ["flop","turn"]:
        if not runoutstreetvisitcountmap[street] or max(runoutstreetvisitcountmap[street].values())!=2:
            raise AssertionError("future public cards must remain hidden in earlier street information sets")
    if not runoutstreetvisitcountmap["river"] or max(runoutstreetvisitcountmap["river"].values())!=1:
        raise AssertionError("river information sets must reveal the river card")
    if runoutnodecount>=MAXEXACTBRTESTNODECOUNT:
        raise AssertionError("the two-runout perfect-recall fixture exceeded its node budget")

    ninemaxstate=statecore.new_state([1.5]*9,6)
    for playerindex in range(6):
        if ninemaxstate["currentplayer"]!=playerindex:
            raise AssertionError("the nine-player fixture preflop order is incorrect")
        ninemaxstate=apply_named_action(ninemaxstate,"fold")
    ninemaxstate=apply_named_action(ninemaxstate,"call")
    ninemaxstate=apply_named_action(ninemaxstate,"call")
    ninemaxstate=apply_named_action(ninemaxstate,"check")
    if not statecore.round_complete(ninemaxstate):
        raise AssertionError("the nine-player fixture did not close its preflop round")
    ninemaxstate=statecore.advance_street(ninemaxstate)
    ninemaxdeallist=[
        {
            "probability":0.5,
            "handlist":[("Jc","Jd"),("Tc","Td"),("8c","8d"),("7c","7d"),("6c","6d"),("5d","5h"),("As","Ks"),("Qc","Qd"),("Jh","Js")],
            "boardlist":["2c","3d","4h","5s","9c"],
        },
        {
            "probability":0.5,
            "handlist":[("Ah","Ad"),("Kh","Kd"),("8s","7s"),("7c","7d"),("6c","6d"),("5d","5h"),("As","Ks"),("Qh","Qs"),("Jh","Js")],
            "boardlist":["2c","3d","4h","5s","9c"],
        },
    ]
    ninemaxrootnode,ninemaxpolicymap,ninemaxnodecount=build_poker_policy_tree(ninemaxstate,ninemaxdeallist,uniform_policy,maxnodecount=MAXEXACTBRTESTNODECOUNT)
    ninemaxresult=best_response(ninemaxrootnode,ninemaxpolicymap,6,9,MAXEXACTBRTESTNODECOUNT,MAXEXACTBRVALUECOUNT)
    ninemaxplayerset=set()
    collectplayers(ninemaxrootnode,ninemaxplayerset)
    if not {6,7,8}.issubset(ninemaxplayerset):
        raise AssertionError("the nine-player state tree did not preserve all three live seats")
    if ninemaxnodecount>=MAXEXACTBRTESTNODECOUNT or ninemaxresult["deviationgain"]<-1e-10:
        raise AssertionError("the bounded multi-player state tree produced invalid best-response evidence")
    if not selftest_deviation_confidence_upper_bound():
        raise AssertionError("the full-chance unilateral-deviation confidence-bound selftest failed")
    return True


if __name__=="__main__" and len(sys.argv)==2 and sys.argv[1]=="--selftest":
    selftest()
    print("exact finite-tree best-response selftest passed")
