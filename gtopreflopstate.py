# -*- coding: utf-8 -*-
"""翻前及翻後抽象下注樹的公開狀態轉移。"""
import gtopreflopgame as game


STREETLIST=["preflop","flop","turn","river"]
BIGBLIND=1.0
SMALLBLIND=0.5
PREFLOPOPEN=2.5
PREFLOPTHREEBETIP=3.0
PREFLOPTHREEBETOOP=4.0
PREFLOPFOURBET=2.2


def clockwise_list(playercount,startindex):
    """從指定座位開始，依桌面順序列出每位選手。"""
    return [(startindex+offset)%playercount for offset in range(playercount)]


def blinds_for_button(playercount,buttonindex):
    if playercount==2:
        return buttonindex,(buttonindex+1)%playercount
    return (buttonindex+1)%playercount,(buttonindex+2)%playercount


def new_state(stacklist,buttonindex=0,matchup=None):
    """建立翻前初始狀態；stacklist 是每位選手發牌前的有效計分牌。"""
    playercount=len(stacklist)
    normalized=game.normalize_stacks(stacklist,playercount)
    if isinstance(buttonindex,bool) or not isinstance(buttonindex,int) or buttonindex<0 or buttonindex>=playercount:
        raise ValueError("buttonindex must identify a seat in the stack vector")
    matchupdetails=None
    if matchup is not None:
        if playercount!=2 or buttonindex!=0:
            raise ValueError("a position matchup requires a two-player vector and buttonindex zero")
        matchupdetails=game.matchup_details(matchup)
    remaining=normalized.copy()
    contribution=[0.0]*playercount
    roundcontribution=[0.0]*playercount
    deadpot=0.0
    if matchupdetails is not None:
        playerpositionlist=matchupdetails["playerpositionlist"]
        smallblindindex=playerpositionlist.index("SB") if "SB" in playerpositionlist else None
        bigblindindex=playerpositionlist.index("BB") if "BB" in playerpositionlist else None
        for blindseat,amount in [("SB",SMALLBLIND),("BB",BIGBLIND)]:
            if blindseat in playerpositionlist:
                seatindex=playerpositionlist.index(blindseat)
                posted=min(remaining[seatindex],amount)
                remaining[seatindex]=remaining[seatindex]-posted
                contribution[seatindex]=posted
                roundcontribution[seatindex]=posted
            else:
                deadpot=deadpot+amount
        prefloporderlist=[0,1]
        postfloporderlist=matchupdetails["postfloporderlist"]
    else:
        smallblindindex,bigblindindex=blinds_for_button(playercount,buttonindex)
        for seatindex,amount in [(smallblindindex,SMALLBLIND),(bigblindindex,BIGBLIND)]:
            posted=min(remaining[seatindex],amount)
            remaining[seatindex]=remaining[seatindex]-posted
            contribution[seatindex]=posted
            roundcontribution[seatindex]=posted
        prefloporderlist=clockwise_list(playercount,(bigblindindex+1)%playercount)
        postfloporderlist=clockwise_list(playercount,(buttonindex+1)%playercount)
    folded=[False]*playercount
    allin=[remaining[index]<=1e-9 for index in range(playercount)]
    pending=[]
    if sum(1 for index in range(playercount) if not folded[index] and not allin[index])>=2:
        pending=[index for index in prefloporderlist if not folded[index] and not allin[index]]
    elif sum(1 for index in range(playercount) if not folded[index] and not allin[index])==1:
        pending=[index for index in prefloporderlist if not folded[index] and not allin[index]]
    return {
        "startstacklist":normalized,
        "stacklist":remaining,
        "contributionlist":contribution,
        "roundcontributionlist":roundcontribution,
        "foldedlist":folded,
        "allinlist":allin,
        "actedlist":[False]*playercount,
        "canraiselist":[True]*playercount,
        "pendinglist":pending,
        "currentplayer":pending[0] if pending else None,
        "currentbet":max([BIGBLIND]+roundcontribution) if matchupdetails is not None else max(roundcontribution),
        "minraise":BIGBLIND,
        "raiseroundcount":0,
        "streetaggressioncount":0,
        "lastaggressor":None,
        "street":"preflop",
        "buttonindex":buttonindex,
        "smallblindindex":smallblindindex,
        "bigblindindex":bigblindindex,
        "deadpot":deadpot,
        "matchup":matchup,
        "playerpositionlist":matchupdetails["playerpositionlist"] if matchupdetails is not None else None,
        "prefloporderlist":prefloporderlist,
        "postfloporderlist":postfloporderlist,
        "history":[],
    }


def pot_size(state):
    return sum(state["contributionlist"])+state.get("deadpot",0.0)


def active_playerlist(state):
    return [index for index in range(len(state["stacklist"])) if not state["foldedlist"][index]]


def available_playerlist(state):
    return [index for index in range(len(state["stacklist"])) if not state["foldedlist"][index] and not state["allinlist"][index]]


def is_ip_against(state,playerindex,opponentindex):
    order=state.get("postfloporderlist")
    if not order:
        playercount=len(state["stacklist"])
        order=clockwise_list(playercount,(state["buttonindex"]+1)%playercount)
    return order.index(playerindex)>order.index(opponentindex)


def add_unique_action(actionlist,name,kind,amount,allined):
    amount=max(0.0,float(amount))
    for action in actionlist:
        if abs(action["amount"]-amount)<=1e-9:
            if allined and not action["allin"]:
                action["allin"]=True
            return
    actionlist.append({"name":name,"kind":kind,"amount":amount,"allin":allined})


def legal_actions(state,actiontree="initial"):
    """回傳目前抽象樹中的合法動作；amount 是本次投入量。"""
    playerindex=state["currentplayer"]
    if playerindex is None or not state["pendinglist"] or state["pendinglist"][0]!=playerindex:
        return []
    if len(active_playerlist(state))<=1:
        return []
    stack=state["stacklist"][playerindex]
    facing=max(0.0,state["currentbet"]-state["roundcontributionlist"][playerindex])
    actionlist=[]
    available=available_playerlist(state)
    if facing>1e-9:
        add_unique_action(actionlist,"fold","fold",0.0,False)
        callamount=min(stack,facing)
        add_unique_action(actionlist,"call","call",callamount,stack<=facing+1e-9)
        if state["canraiselist"][playerindex] and len(available)>=2 and stack>facing+1e-9:
            if state["street"]=="preflop":
                if state["raiseroundcount"]==0:
                    target=PREFLOPOPEN
                    amount=min(stack,target-state["roundcontributionlist"][playerindex])
                    if amount>facing+1e-9:
                        add_unique_action(actionlist,"raise","raise",amount,amount>=stack-1e-9)
                elif state["raiseroundcount"]==1 and state["lastaggressor"] is not None:
                    multiplier=PREFLOPTHREEBETIP if is_ip_against(state,playerindex,state["lastaggressor"]) else PREFLOPTHREEBETOOP
                    target=state["currentbet"]*multiplier
                    amount=min(stack,target-state["roundcontributionlist"][playerindex])
                    if amount>facing+1e-9:
                        add_unique_action(actionlist,"raise","raise",amount,amount>=stack-1e-9)
                elif state["raiseroundcount"]==2:
                    target=state["currentbet"]*PREFLOPFOURBET
                    amount=min(stack,target-state["roundcontributionlist"][playerindex])
                    if amount>facing+1e-9:
                        add_unique_action(actionlist,"raise","raise",amount,amount>=stack-1e-9)
            elif state["streetaggressioncount"]<game.postflop_aggression_limit(actiontree):
                potaftercall=pot_size(state)+facing
                for fraction in game.postflop_bet_fractions(actiontree):
                    raiseincrement=fraction*(potaftercall+facing)
                    raiseincrement=max(state["minraise"],raiseincrement)
                    amount=min(stack,facing+raiseincrement)
                    if amount>facing+1e-9:
                        add_unique_action(actionlist,"raise%.0f"%(fraction*100.0),"raise",amount,amount>=stack-1e-9)
            if stack>facing+1e-9:
                add_unique_action(actionlist,"allin","raise",stack,True)
    else:
        add_unique_action(actionlist,"check","check",0.0,False)
        if len(available)>=2 and stack>1e-9:
            if state["street"]=="preflop":
                target=PREFLOPOPEN
                amount=min(stack,target-state["roundcontributionlist"][playerindex])
                if amount>1e-9:
                    add_unique_action(actionlist,"raise","bet",amount,amount>=stack-1e-9)
            else:
                currentpot=pot_size(state)
                for fraction in game.postflop_bet_fractions(actiontree):
                    amount=min(stack,max(state["minraise"],fraction*currentpot))
                    if amount>1e-9:
                        add_unique_action(actionlist,"bet%.0f"%(fraction*100.0),"bet",amount,amount>=stack-1e-9)
                add_unique_action(actionlist,"allin","bet",stack,True)
    return actionlist


def next_pendinglist(state,afterindex):
    playercount=len(state["stacklist"])
    startindex=(afterindex+1)%playercount
    pending=[]
    for index in clockwise_list(playercount,startindex):
        if not state["foldedlist"][index] and not state["allinlist"][index]:
            owes=max(0.0,state["currentbet"]-state["roundcontributionlist"][index])>1e-9
            if owes or not state["actedlist"][index]:
                pending.append(index)
    return pending


def apply_action(state,chosenaction,actiontree="initial"):
    """套用一個 legal_actions 回傳的動作並產生新狀態。"""
    playerindex=state["currentplayer"]
    if playerindex is None:
        raise ValueError("there is no player to act")
    matched=None
    for action in legal_actions(state,actiontree):
        if action["name"]==chosenaction.get("name") and action["kind"]==chosenaction.get("kind") and abs(action["amount"]-float(chosenaction.get("amount",-1.0)))<=1e-9:
            matched=action
            break
    if matched is None:
        raise ValueError("chosen action is not legal in this state")
    nextstate=state.copy()
    for key in ["stacklist","contributionlist","roundcontributionlist","foldedlist","allinlist","actedlist","canraiselist","pendinglist","history"]:
        nextstate[key]=state[key].copy()
    oldcurrentbet=nextstate["currentbet"]
    if nextstate["street"]!="preflop" and matched["kind"] in ["bet","raise"]:
        nextstate["streetaggressioncount"]=nextstate["streetaggressioncount"]+1
    if matched["kind"]=="fold":
        nextstate["foldedlist"][playerindex]=True
    elif matched["amount"]>0.0:
        paid=min(nextstate["stacklist"][playerindex],matched["amount"])
        nextstate["stacklist"][playerindex]=nextstate["stacklist"][playerindex]-paid
        nextstate["contributionlist"][playerindex]=nextstate["contributionlist"][playerindex]+paid
        nextstate["roundcontributionlist"][playerindex]=nextstate["roundcontributionlist"][playerindex]+paid
        nextstate["allinlist"][playerindex]=nextstate["stacklist"][playerindex]<=1e-9
    nextstate["actedlist"][playerindex]=True
    nextstate["canraiselist"][playerindex]=False
    nextstate["currentbet"]=max(nextstate["roundcontributionlist"])
    raiseincrement=nextstate["currentbet"]-oldcurrentbet
    if raiseincrement>1e-9:
        nextstate["raiseroundcount"]=nextstate["raiseroundcount"]+1
        nextstate["lastaggressor"]=playerindex
        if raiseincrement>=nextstate["minraise"]-1e-9:
            nextstate["minraise"]=raiseincrement
            for index in range(len(nextstate["stacklist"])):
                if not nextstate["foldedlist"][index] and not nextstate["allinlist"][index]:
                    nextstate["actedlist"][index]=index==playerindex
                    nextstate["canraiselist"][index]=index!=playerindex
    nextstate["history"].append({
        "street":nextstate["street"],
        "player":playerindex,
        "name":matched["name"],
        "kind":matched["kind"],
        "amount":matched["amount"],
    })
    if len(active_playerlist(nextstate))<=1:
        nextstate["pendinglist"]=[]
    else:
        nextstate["pendinglist"]=next_pendinglist(nextstate,playerindex)
    nextstate["currentplayer"]=nextstate["pendinglist"][0] if nextstate["pendinglist"] else None
    return nextstate


def round_complete(state):
    return len(state["pendinglist"])==0


def advance_street(state):
    """下注輪結束後進入下一街；牌張由外層 chance sampler 發出。"""
    if not round_complete(state):
        raise ValueError("cannot advance while a player still has an action")
    streetindex=STREETLIST.index(state["street"])
    if streetindex>=len(STREETLIST)-1:
        raise ValueError("river is the last street")
    nextstate=state.copy()
    nextstate["street"]=STREETLIST[streetindex+1]
    nextstate["roundcontributionlist"]=[0.0]*len(nextstate["stacklist"])
    nextstate["currentbet"]=0.0
    nextstate["minraise"]=BIGBLIND
    nextstate["streetaggressioncount"]=0
    nextstate["actedlist"]=[False]*len(nextstate["stacklist"])
    nextstate["canraiselist"]=[True]*len(nextstate["stacklist"])
    available=available_playerlist(nextstate)
    if len(available)>=2:
        nextstate["pendinglist"]=[index for index in nextstate["postfloporderlist"] if not nextstate["foldedlist"][index] and not nextstate["allinlist"][index]]
    else:
        nextstate["pendinglist"]=[]
    nextstate["currentplayer"]=nextstate["pendinglist"][0] if nextstate["pendinglist"] else None
    return nextstate


def terminal(state):
    if len(active_playerlist(state))<=1:
        return True
    return state["street"]=="river" and round_complete(state)


def utilitylist(state,scorelist=None):
    """回傳每人的淨收益；棄牌終局不需要牌力分數。"""
    if len(active_playerlist(state))>1 and scorelist is None:
        raise ValueError("showdown terminal requires hand scores")
    return game.settle_pots(state["contributionlist"],state["foldedlist"],scorelist or [],state.get("deadpot",0.0))


def selftest():
    failures=[]
    state=new_state([100.0,100.0],0)
    if state["smallblindindex"]!=0 or state["bigblindindex"]!=1 or state["currentplayer"]!=0:
        failures.append("heads-up blinds or preflop actor are incorrect")
    originalstacklist=state["stacklist"].copy()
    callaction=[action for action in legal_actions(state) if action["kind"]=="call"][0]
    branchedstate=apply_action(state,callaction)
    if state["history"] or state["stacklist"]!=originalstacklist or len(branchedstate["history"])!=1 or state["history"] is branchedstate["history"] or state["stacklist"] is branchedstate["stacklist"]:
        failures.append("action branches must copy mutable state without changing their parent")
    actions=legal_actions(state)
    if [action["kind"] for action in actions][:2]!=["fold","call"]:
        failures.append("facing blind actions do not begin with fold and call")
    openaction=[action for action in actions if action["kind"]=="raise"]
    if not openaction or abs(openaction[0]["amount"]-2.0)>1e-9:
        failures.append("heads-up button open does not reach 2.5 bb")
    callaction=[action for action in actions if action["kind"]=="call"][0]
    state=apply_action(state,callaction)
    if state["currentplayer"]!=1 or state["roundcontributionlist"]!=[1.0,1.0]:
        failures.append("small blind call did not leave the big blind option")
    checkaction=[action for action in legal_actions(state) if action["kind"]=="check"][0]
    state=apply_action(state,checkaction)
    if not round_complete(state) or pot_size(state)!=2.0:
        failures.append("preflop check did not close the round")
    state=advance_street(state)
    if state["street"]!="flop" or state["currentplayer"]!=1:
        failures.append("postflop first actor or street transition is incorrect")
    if abs(pot_size(state)-2.0)>1e-9:
        failures.append("street transition changed the pot")
    state=new_state([100.0,100.0],0)
    raiseaction=[action for action in legal_actions(state) if action["kind"]=="raise"][0]
    state=apply_action(state,raiseaction)
    callaction=[action for action in legal_actions(state) if action["kind"]=="call"][0]
    state=apply_action(state,callaction)
    state=advance_street(state)
    initialactionlist=legal_actions(state,"initial")
    expandedactionlist=legal_actions(state,"expanded")
    initialnamelist=[action["name"] for action in initialactionlist]
    expandednamelist=[action["name"] for action in expandedactionlist]
    if "bet25" in initialnamelist or "bet25" not in expandednamelist or "bet100" not in expandednamelist:
        failures.append("expanded postflop tree does not add the requested pot-size dimensions")
    cappedstate=new_state([100.0,100.0],0)
    cappedstate=apply_action(cappedstate,[action for action in legal_actions(cappedstate) if action["kind"]=="call"][0])
    cappedstate=apply_action(cappedstate,[action for action in legal_actions(cappedstate) if action["kind"]=="check"][0])
    cappedstate=advance_street(cappedstate)
    cappedstate=apply_action(cappedstate,[action for action in legal_actions(cappedstate,"initial") if action["kind"]=="bet" and not action["allin"]][0],"initial")
    cappedstate=apply_action(cappedstate,[action for action in legal_actions(cappedstate,"initial") if action["kind"]=="raise" and not action["allin"]][0],"initial")
    cappedstate=apply_action(cappedstate,[action for action in legal_actions(cappedstate,"initial") if action["kind"]=="raise" and not action["allin"]][0],"initial")
    initialcapactions=legal_actions(cappedstate,"initial")
    if cappedstate["streetaggressioncount"]!=3 or any(action["kind"]=="raise" and not action["allin"] for action in initialcapactions) or not any(action["name"]=="allin" for action in initialcapactions):
        failures.append("initial postflop tree must stop sized raises at its cap while preserving an all-in raise")
    expandedstate=new_state([100.0,100.0],0)
    expandedstate=apply_action(expandedstate,[action for action in legal_actions(expandedstate) if action["kind"]=="call"][0])
    expandedstate=apply_action(expandedstate,[action for action in legal_actions(expandedstate) if action["kind"]=="check"][0])
    expandedstate=advance_street(expandedstate)
    expandedstate=apply_action(expandedstate,[action for action in legal_actions(expandedstate,"expanded") if action["kind"]=="bet" and not action["allin"]][0],"expanded")
    expandedstate=apply_action(expandedstate,[action for action in legal_actions(expandedstate,"expanded") if action["kind"]=="raise" and not action["allin"]][0],"expanded")
    expandedstate=apply_action(expandedstate,[action for action in legal_actions(expandedstate,"expanded") if action["kind"]=="raise" and not action["allin"]][0],"expanded")
    expandedcapactions=legal_actions(expandedstate,"expanded")
    if expandedstate["streetaggressioncount"]!=3 or not any(action["kind"]=="raise" and not action["allin"] for action in expandedcapactions) or not any(action["name"]=="allin" for action in expandedcapactions):
        failures.append("expanded postflop tree must add another sized raise while preserving the all-in path")
    state=new_state([10.0,10.0,10.0,10.0,10.0,10.0,10.0,10.0,10.0],6)
    if state["currentplayer"]!=0 or state["smallblindindex"]!=7 or state["bigblindindex"]!=8:
        failures.append("nine-player preflop order or blind positions are incorrect")
    state=new_state([100.0,100.0],0,"BBvBTN")
    if state["currentplayer"]!=0 or state["deadpot"]!=0.5 or state["contributionlist"]!=[0.0,1.0] or pot_size(state)!=1.5:
        failures.append("BTN versus BB matchup did not preserve the folded small blind and live big blind")
    if not is_ip_against(state,0,1):
        failures.append("BTN was not marked in position against the big blind")
    openaction=[action for action in legal_actions(state) if action["kind"]=="raise"][0]
    state=apply_action(state,openaction)
    threebetlist=[action for action in legal_actions(state) if action["kind"]=="raise"]
    if not threebetlist or abs(threebetlist[0]["amount"]-9.0)>1e-9:
        failures.append("out-of-position BB three-bet size did not use its position-specific multiplier")
    callaction=[action for action in legal_actions(state) if action["kind"]=="call"][0]
    state=apply_action(state,callaction)
    state=advance_street(state)
    if state["currentplayer"]!=1:
        failures.append("BTN versus BB postflop order did not start with the big blind")
    state=new_state([100.0,100.0],0,"COvUTG")
    if state["playerpositionlist"]!=["UTG","CO"] or state["deadpot"]!=1.5 or not is_ip_against(state,1,0):
        failures.append("UTG versus CO matchup did not preserve its positions and folded blinds")
    state=new_state([100.0,100.0],0)
    state=apply_action(state,[action for action in legal_actions(state) if action["kind"]=="call"][0])
    state=apply_action(state,[action for action in legal_actions(state) if action["kind"]=="check"][0])
    state=advance_street(state)
    betaction=[action for action in legal_actions(state) if action["kind"]=="bet"][0]
    smallbet=[action for action in legal_actions(state) if action["name"]=="bet33"][0]
    if abs(smallbet["amount"]-1.0)>1e-9:
        failures.append("postflop opening bet is below the minimum bet size")
    state=apply_action(state,betaction)
    if state["lastaggressor"]!=1 or state["currentplayer"]!=0:
        failures.append("postflop bet did not return action to the opponent")
    foldaction=[action for action in legal_actions(state) if action["kind"]=="fold"][0]
    state=apply_action(state,foldaction)
    if not terminal(state) or len(utilitylist(state))!=2 or abs(sum(utilitylist(state)))>1e-9:
        failures.append("fold terminal utility is not zero-sum")
    if failures:
        raise AssertionError("; ".join(failures))
    print("gtopreflopstate selftest passed")


if __name__=="__main__":
    selftest()
