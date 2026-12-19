# -*- coding: utf-8 -*-
"""將通過品質 gate 的 API 結果轉成可稽核的情境化範圍檔。"""
import copy
import hashlib
import json
import math
import os
import sys


MODELNAME="preflop-multistreet-cfr"
RESULTVERSION=2
SOURCESCHEMAVERSION=4
PILOTRESULTVERSION=2
PILOTSEEDLIST=[20261010,20261011,20261012]
SEATLIST9MAX=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
RANKLIST="AKQJT98765432"
HANDLIST=[]
for highindex in range(len(RANKLIST)):
    for lowindex in range(len(RANKLIST)):
        highrank=RANKLIST[highindex]
        lowrank=RANKLIST[lowindex]
        if highindex==lowindex:
            HANDLIST.append(highrank+highrank)
        elif highindex<lowindex:
            HANDLIST.append(highrank+lowrank+"s")
        else:
            HANDLIST.append(RANKLIST[lowindex]+RANKLIST[highindex]+"o")
HANDSET=set(HANDLIST)
MAXACTIONFREQDIFF=0.02
MAXUNILATERALDEVIATIONBB=0.05
MAXEV95HALFWIDTHBB=0.02
MAXTREEEVDIFFBB=0.02
BESTRESPONSEMETHODLIST=["exact-best-response-v1"]


def valid_number(value,minimum,maximum):
    return not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value) and minimum<=value<=maximum


def validate_frequencymap(frequencymap,actionnamelist,requirecomplete,allowempty,contextlabel):
    issue=[]
    if not isinstance(frequencymap,dict):
        return [contextlabel+" 頻率表格式錯誤"]
    handset=set(frequencymap)
    if requirecomplete and handset!=HANDSET:
        issue.append(contextlabel+" 沒有完整 169 手頻率")
    if not requirecomplete and not allowempty and not handset:
        issue.append(contextlabel+" 沒有任何手牌頻率")
    if not handset.issubset(HANDSET):
        issue.append(contextlabel+" 含不合法的手牌標籤")
    actionset=set(actionnamelist)
    for handlabel,actionmap in frequencymap.items():
        if not isinstance(actionmap,dict) or not actionmap:
            issue.append(contextlabel+" "+str(handlabel)+" 缺少動作頻率")
            continue
        if not set(actionmap).issubset(actionset):
            issue.append(contextlabel+" "+str(handlabel)+" 含不屬於該情境的動作")
        total=0.0
        valided=True
        for frequency in actionmap.values():
            if not valid_number(frequency,0.0,1.0):
                valided=False
                break
            total=total+frequency
        if not valided or abs(total-1.0)>1e-6:
            issue.append(contextlabel+" "+str(handlabel)+" 的頻率未落在 0–1 或加總不是 1")
        if len(issue)>=20:
            break
    return issue


def calculate_strategy_hash(seatlist,frequencymap,positionlist):
    payload={
        "seatlist":seatlist,
        "frequencymap":frequencymap,
        "positionlist":positionlist,
    }
    encoded=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def calculate_pilot_strategy_hash(pilotid,seed,actiontree,abstraction,pilot,decisionfrequencymap):
    payload={
        "pilotid":pilotid,
        "seed":seed,
        "actiontree":actiontree,
        "abstraction":abstraction,
        "seatstacklist":pilot.get("seatstacklist"),
        "buttonindex":pilot.get("buttonindex"),
        "decisionfrequencymap":decisionfrequencymap,
    }
    encoded=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def flatten_pilot_frequencies(decisionfrequencymap):
    if not isinstance(decisionfrequencymap,dict) or not decisionfrequencymap:
        raise ValueError("pilot 缺少翻前決策頻率")
    mainactionfreq={}
    for contextlabel,actionmap in decisionfrequencymap.items():
        if not isinstance(contextlabel,str) or not contextlabel or not isinstance(actionmap,dict) or not actionmap:
            raise ValueError("pilot 決策情境或動作頻率格式錯誤")
        total=0.0
        for actionname,frequency in actionmap.items():
            if not isinstance(actionname,str) or not actionname or not valid_number(frequency,0.0,1.0):
                raise ValueError("pilot 動作名稱或頻率值無效")
            total=total+frequency
            key=contextlabel+"|"+actionname
            mainactionfreq[key]={"frequency":float(frequency),"weight":1.0}
        if abs(total-1.0)>1e-6:
            raise ValueError(contextlabel+" 的 pilot 動作頻率總和不等於 1")
    return mainactionfreq


def validate_bestresponse_certificate(certificate,playercount,strategyhash):
    issue=[]
    if not isinstance(certificate,dict) or certificate.get("status")!="verified":
        return ["缺少已驗證的單方最佳回應收益證書"]
    if certificate.get("method") not in BESTRESPONSEMETHODLIST:
        issue.append("單方偏離證書方法不在稽核白名單")
    if certificate.get("strategyhash")!=strategyhash:
        issue.append("單方偏離證書未綁定目前輸出的策略頻率")
    playerlist=certificate.get("playerlist")
    if not isinstance(playerlist,list) or len(playerlist)!=playercount:
        return issue+["單方偏離證書的座位數不完整"]
    playerindexlist=[]
    for player in playerlist:
        if not isinstance(player,dict):
            issue.append("單方偏離證書含無效座位資料")
            continue
        playerindex=player.get("playerindex")
        if isinstance(playerindex,bool) or not isinstance(playerindex,int) or playerindex<0 or playerindex>=playercount:
            issue.append("單方偏離證書的座位索引無效")
        else:
            playerindexlist.append(playerindex)
        if player.get("fullycovered") is not True or player.get("confidencelevel")!=0.95:
            issue.append("單方偏離證書缺少完整覆蓋或 95% 上界")
        deviation=player.get("deviationupper95bbperhand")
        if not valid_number(deviation,0.0,MAXUNILATERALDEVIATIONBB):
            issue.append("單方偏離收益 95% 上界超過 0.05bb／手或缺值")
        samplecount=player.get("samplecount")
        if isinstance(samplecount,bool) or not isinstance(samplecount,int) or samplecount<1:
            issue.append("單方偏離證書的獨立評估樣本數無效")
    if sorted(playerindexlist)!=list(range(playercount)):
        issue.append("單方偏離證書未逐座位覆蓋")
    return issue


def validate_published_result(result):
    """驗證可供批次 manifest 引用的完整、已驗證情境結果。"""
    issue=[]
    if not isinstance(result,dict):
        return ["結果必須是 JSON 物件"]
    if result.get("model")!=MODELNAME or result.get("version")!=RESULTVERSION:
        issue.append("結果模型或情境化 schema 版本不符")
    if result.get("status")!="validated":
        issue.append("結果 status 不等於 validated")
    if isinstance(result.get("modelversion"),bool) or not isinstance(result.get("modelversion"),int) or result.get("modelversion")<1:
        issue.append("結果缺少來源模型版本")
    if result.get("resultschemaversion")!=SOURCESCHEMAVERSION:
        issue.append("來源 solver 結果 schema 版本不符")
    if not isinstance(result.get("solvername"),str) or not result.get("solvername"):
        issue.append("結果缺少 solver 名稱")
    tabletype=result.get("tabletype")
    if tabletype=="9MAX":
        expectedseatlist=SEATLIST9MAX
        playercount=9
    elif tabletype=="2MAX":
        matchup=result.get("matchup")
        if not isinstance(matchup,str) or matchup.count("v")!=1:
            return issue+["2MAX 結果缺少位置對位"]
        matchuplist=matchup.split("v")
        if len(matchuplist)!=2 or not all(matchuplist):
            return issue+["2MAX 結果的位置對位格式錯誤"]
        expectedseatlist=[matchuplist[1],matchuplist[0]]
        playercount=2
    else:
        return issue+["結果桌型不支援"]
    if result.get("seatlist")!=expectedseatlist:
        issue.append("結果座位順序與位置對位不一致")
    stacklist=result.get("stacklist")
    stackbb=result.get("stackbb")
    if isinstance(stackbb,bool) or not isinstance(stackbb,int) or stackbb<1 or stackbb>47:
        issue.append("結果 stackbb 必須是 1–47bb 的整數檔位")
    if not isinstance(stacklist,list) or stacklist!=[stackbb]*playercount:
        issue.append("結果計分牌向量不是指定的全桌同深度檔位")
    seedlist=result.get("seedlist")
    if seedlist!=PILOTSEEDLIST:
        issue.append("結果沒有使用三個指定的獨立種子")
    if isinstance(result.get("solverversion"),bool) or not isinstance(result.get("solverversion"),int) or result.get("solverversion")<1:
        issue.append("結果缺少 solver 版本")
    actiontree=result.get("actiontree")
    if not isinstance(actiontree,dict) or actiontree.get("selected") not in ["initial","expanded"]:
        issue.append("結果缺少實際下注樹設定")
    convergence=result.get("convergence")
    if not isinstance(convergence,dict):
        issue.append("結果缺少收斂資料")
        convergence={}
    quality=convergence.get("quality")
    if not isinstance(quality,dict) or quality.get("verified") is not True or quality.get("status")!="verified":
        issue.append("結果品質尚未完整通過 gate")
        quality={}
    frequencygate=quality.get("frequencygate")
    if not isinstance(frequencygate,dict) or frequencygate.get("passed") is not True or frequencygate.get("completecoverage") is not True or frequencygate.get("rficompletecoverage") is not True or frequencygate.get("decisioncontextscomplete") is not True or frequencygate.get("decisioncontextcoverage")!=1.0:
        issue.append("跨種子頻率穩定性或完整覆蓋未通過")
    elif not valid_number(frequencygate.get("maxdifference"),0.0,MAXACTIONFREQDIFF):
        issue.append("跨種子主要動作頻率差異超過 2 個百分點")
    deviationgate=quality.get("unilateraldeviationgate")
    if not isinstance(deviationgate,dict) or deviationgate.get("passed") is not True or deviationgate.get("measured") is not True:
        issue.append("單方偏離收益 gate 尚未實際量測")
    elif not valid_number(deviationgate.get("maximumbbperhand"),0.0,MAXUNILATERALDEVIATIONBB):
        issue.append("單方偏離收益超過 0.05bb／手")
    try:
        strategyhash=calculate_strategy_hash(result.get("seatlist"),result.get("frequencymap"),result.get("positionlist"))
    except (TypeError,ValueError):
        strategyhash=""
        issue.append("策略頻率無法建立穩定 hash")
    if result.get("strategyhash")!=strategyhash:
        issue.append("結果策略 hash 與情境頻率內容不一致")
    certificate=deviationgate.get("certificate") if isinstance(deviationgate,dict) else None
    issue.extend(validate_bestresponse_certificate(certificate,playercount,strategyhash))
    maxcertifieddeviation=0.0
    if isinstance(certificate,dict) and isinstance(certificate.get("playerlist"),list):
        for player in certificate["playerlist"]:
            if isinstance(player,dict) and valid_number(player.get("deviationupper95bbperhand"),0.0,1000000.0):
                if player["deviationupper95bbperhand"]>maxcertifieddeviation:
                    maxcertifieddeviation=player["deviationupper95bbperhand"]
    if isinstance(deviationgate,dict) and valid_number(deviationgate.get("maximumbbperhand"),0.0,1000000.0) and abs(deviationgate["maximumbbperhand"]-maxcertifieddeviation)>1e-9:
        issue.append("品質摘要的單方偏離值與座位證書不一致")
    evgate=quality.get("evconfidencegate")
    if not isinstance(evgate,dict) or evgate.get("passed") is not True or evgate.get("fullycovered") is not True:
        issue.append("EV 信賴區間或覆蓋 gate 未通過")
    elif not valid_number(evgate.get("maximum95halfwidthbb"),0.0,MAXEV95HALFWIDTHBB):
        issue.append("EV 95% 信賴區間半寬超過 0.02bb／手")
    actiontreegate=quality.get("actiontreegate")
    if not isinstance(actiontreegate,dict) or actiontreegate.get("passed") is not True:
        issue.append("起始／擴充下注樹穩定性 gate 未通過")
    else:
        if not isinstance(actiontree,dict) or actiontreegate.get("selectedtree")!=actiontree.get("selected"):
            issue.append("下注樹穩定性證據未對應目前選用的樹")
        if actiontreegate.get("frequencycontextcoverage")!=1.0 or actiontreegate.get("evcompletecoverage") is not True:
            issue.append("下注樹比較的情境或 EV 覆蓋不完整")
        if not valid_number(actiontreegate.get("maxactionfrequencydiff"),0.0,MAXACTIONFREQDIFF):
            issue.append("下注樹動作頻率差異超過 2 個百分點")
        if not valid_number(actiontreegate.get("maxevupper95bbdiff"),0.0,MAXTREEEVDIFFBB):
            issue.append("下注樹 EV 差異的 95% 上界超過 0.02bb")
        if not isinstance(actiontree,dict) or actiontree.get("stability")!=actiontreegate:
            issue.append("下注樹設定未保存相同的穩定性證據")
    seedcomparison=convergence.get("seedcomparison")
    if not isinstance(seedcomparison,dict) or seedcomparison.get("allrequiredhandcontextscovered") is not True or seedcomparison.get("allshareddecisioncontextscovered") is not True or seedcomparison.get("actionsetscompatible") is not True:
        issue.append("原始種子比較缺少必要決策情境覆蓋")
    elif not valid_number(seedcomparison.get("maxcommonhandactiondiff"),0.0,MAXACTIONFREQDIFF) or seedcomparison.get("commonhandcontextcoverage")!=1.0:
        issue.append("原始種子比較的頻率差或情境覆蓋超出 gate")
    if isinstance(seedcomparison,dict) and isinstance(frequencygate,dict):
        if seedcomparison.get("maxcommonhandactiondiff")!=frequencygate.get("maxdifference"):
            issue.append("頻率 gate 摘要與原始種子比較不一致")
    runlist=convergence.get("runlist")
    if not isinstance(runlist,list) or len(runlist)!=len(PILOTSEEDLIST):
        issue.append("收斂資料沒有三個種子原始 run")
        runlist=[]
    runseedlist=[]
    maxrunhalfwidth=0.0
    for run in runlist:
        if not isinstance(run,dict):
            issue.append("種子 run 格式錯誤")
            continue
        seed=run.get("seed")
        runseedlist.append(seed)
        iterationcount=run.get("iterationcount")
        infosetcount=run.get("infosetcount")
        if isinstance(iterationcount,bool) or not isinstance(iterationcount,int) or iterationcount<1 or isinstance(infosetcount,bool) or not isinstance(infosetcount,int) or infosetcount<1:
            issue.append("種子 run 缺少迭代或資訊集數")
        evaluation=run.get("averagepolicyevaluation")
        if not isinstance(evaluation,dict) or evaluation.get("fullycovered") is not True:
            issue.append("種子 run 的平均策略 EV 未完整覆蓋")
        else:
            requestedhandcount=evaluation.get("requestedhandcount")
            completedhandcount=evaluation.get("completedhandcount")
            if isinstance(requestedhandcount,bool) or not isinstance(requestedhandcount,int) or requestedhandcount<1 or completedhandcount!=requestedhandcount or evaluation.get("strategycoverage")!=1.0 or evaluation.get("missingdecisioncount")!=0:
                issue.append("種子 run 的 EV 樣本或策略覆蓋資料不完整")
            evmeanlist=evaluation.get("evmeanbbperhand")
            if not isinstance(evmeanlist,list) or len(evmeanlist)!=playercount:
                issue.append("種子 run 的 EV 平均值座位數不完整")
            else:
                evmeanvalided=True
                evtotal=0.0
                for evmean in evmeanlist:
                    if not valid_number(evmean,-1000000.0,1000000.0):
                        evmeanvalided=False
                        break
                    evtotal=evtotal+evmean
                if not evmeanvalided or abs(evtotal)>1e-6:
                    issue.append("種子 run 的玩家 EV 不合法或總和不為零")
            halfwidthlist=evaluation.get("ev95halfwidthbb")
            if not isinstance(halfwidthlist,list) or len(halfwidthlist)!=playercount:
                issue.append("種子 run 的 EV 信賴區間座位數不完整")
            else:
                for halfwidth in halfwidthlist:
                    if not valid_number(halfwidth,0.0,MAXEV95HALFWIDTHBB):
                        issue.append("種子 run 的 EV 95% 半寬超過 0.02bb／手或缺值")
                    elif halfwidth>maxrunhalfwidth:
                        maxrunhalfwidth=halfwidth
    if isinstance(evgate,dict) and valid_number(evgate.get("maximum95halfwidthbb"),0.0,1000000.0) and abs(evgate["maximum95halfwidthbb"]-maxrunhalfwidth)>1e-9:
        issue.append("品質摘要 EV 半寬與種子 run 不一致")
    if runseedlist!=PILOTSEEDLIST:
        issue.append("種子 run 順序與核准清單不一致")
    positionlist=result.get("positionlist")
    if not isinstance(positionlist,list) or len(positionlist)!=playercount:
        issue.append("結果位置清單不完整")
        return issue
    expectedfrequencymap=result.get("frequencymap")
    if not isinstance(expectedfrequencymap,dict) or set(expectedfrequencymap)!=set(expectedseatlist):
        issue.append("根節點 frequencymap 座位集合不完整")
        expectedfrequencymap={}
    seenpositionlist=[]
    rootrequiredseatlist=expectedseatlist if tabletype=="9MAX" else [expectedseatlist[0]]
    for playerindex in range(playercount):
        position=positionlist[playerindex]
        if not isinstance(position,dict):
            issue.append("位置結果格式錯誤")
            continue
        seat=expectedseatlist[playerindex]
        if position.get("position")!=seat or position.get("playerindex")!=playerindex:
            issue.append(seat+" 的位置索引不一致")
        seenpositionlist.append(position.get("position"))
        rootmap=position.get("frequencymap")
        if expectedfrequencymap.get(seat)!=rootmap:
            issue.append(seat+" 根節點 frequencymap 與位置結果不一致")
        contextlist=position.get("contextlist")
        if not isinstance(contextlist,list) or not contextlist:
            issue.append(seat+" 缺少行動情境")
            contextlist=[]
        actionnamelist=[]
        contextidset=set()
        unionhandset=set(rootmap) if isinstance(rootmap,dict) else set()
        for contextindex in range(len(contextlist)):
            context=contextlist[contextindex]
            contextlabel=seat+" 情境 "+str(contextindex)
            if not isinstance(context,dict):
                issue.append(contextlabel+" 格式錯誤")
                continue
            contextid=context.get("contextid")
            if not isinstance(contextid,str) or not contextid or contextid in contextidset:
                issue.append(contextlabel+" contextid 缺失或重複")
            elif isinstance(contextid,str):
                contextidset.add(contextid)
            if not isinstance(context.get("publichistory"),list):
                issue.append(contextlabel+" 缺少公開行動歷史")
            actions=context.get("actions")
            if not isinstance(actions,list) or not actions:
                issue.append(contextlabel+" 缺少合法動作清單")
                actions=[]
            actionnamelist=[]
            for action in actions:
                if not isinstance(action,dict) or not isinstance(action.get("name"),str) or not action.get("name"):
                    issue.append(contextlabel+" 動作定義無效")
                    continue
                actionnamelist.append(action["name"])
            if len(set(actionnamelist))!=len(actionnamelist):
                issue.append(contextlabel+" 動作名稱重複")
            contextfrequencymap=context.get("frequencymap")
            issue.extend(validate_frequencymap(contextfrequencymap,actionnamelist,False,False,contextlabel))
            if isinstance(contextfrequencymap,dict):
                unionhandset.update(contextfrequencymap)
            coverage=context.get("canonicalcombocoverage")
            coveragevalided=isinstance(coverage,dict) and isinstance(contextfrequencymap,dict) and set(coverage)==set(contextfrequencymap)
            if not coveragevalided:
                issue.append(contextlabel+" canonical combo coverage 與頻率手牌不一致")
            elif isinstance(coverage,dict):
                for handlabel,combocount in coverage.items():
                    if isinstance(combocount,bool) or not isinstance(combocount,int) or combocount<1 or combocount>12:
                        issue.append(contextlabel+" "+str(handlabel)+" 的 combo coverage 無效")
            if not isinstance(contextfrequencymap,dict) or context.get("coveredhandclasscount")!=len(contextfrequencymap):
                issue.append(contextlabel+" coveredhandclasscount 不一致")
        requirecomplete=seat in rootrequiredseatlist
        rootactionset=set()
        for context in contextlist:
            if isinstance(context,dict) and isinstance(context.get("actions"),list):
                for action in context["actions"]:
                    if isinstance(action,dict) and isinstance(action.get("name"),str):
                        rootactionset.add(action["name"])
        issue.extend(validate_frequencymap(rootmap,rootactionset,requirecomplete,not requirecomplete,seat+" 根節點"))
        coverage=position.get("canonicalcombocoverage")
        if not isinstance(coverage,dict) or set(coverage)!=(set(rootmap) if isinstance(rootmap,dict) else set()):
            issue.append(seat+" 根節點 canonical combo coverage 不一致")
        elif isinstance(coverage,dict):
            for handlabel,combocount in coverage.items():
                if isinstance(combocount,bool) or not isinstance(combocount,int) or combocount<1 or combocount>12:
                    issue.append(seat+" 根節點 "+str(handlabel)+" 的 combo coverage 無效")
        if not isinstance(rootmap,dict) or position.get("coveredhandclasscount")!=len(rootmap):
            issue.append(seat+" 根節點 coveredhandclasscount 不一致")
        if unionhandset!=HANDSET:
            issue.append(seat+" 所有根節點與情境合併後未涵蓋 169 手")
        if len(issue)>=50:
            break
    if seenpositionlist!=expectedseatlist:
        issue.append("位置結果重複或順序不一致")
    return issue


def build_published_result(result):
    """只有所有品質證據完整且已通過時，才建立可發布格式。"""
    if not isinstance(result,dict) or result.get("modelname")!=MODELNAME:
        raise ValueError("來源不是支援的多街翻前 solver 結果")
    if result.get("resultschemaversion")!=SOURCESCHEMAVERSION:
        raise ValueError("來源 solver 結果 schema 版本不支援")
    quality=result.get("quality")
    if not isinstance(quality,dict) or quality.get("verified") is not True or quality.get("status")!="verified":
        raise ValueError("solver 品質 gate 尚未通過，拒絕匯出範圍")
    if not isinstance(quality.get("actiontreegate"),dict) or quality["actiontreegate"].get("passed") is not True:
        raise ValueError("下注樹穩定性 gate 尚未通過，拒絕匯出範圍")
    runlist=result.get("runlist")
    if not isinstance(runlist,list):
        raise ValueError("來源缺少種子 run")
    seedlist=[run.get("seed") for run in runlist if isinstance(run,dict)]
    stacklist=result.get("seatstacklist")
    if not isinstance(stacklist,list) or not stacklist:
        raise ValueError("來源缺少計分牌向量")
    stackbb=stacklist[0]
    if not valid_number(stackbb,1,47) or int(stackbb)!=stackbb or stacklist!=[stackbb]*len(stacklist):
        raise ValueError("批次結果必須使用全桌同深度的整數計分牌檔位")
    if result.get("tabletype")=="2MAX" and not isinstance(result.get("matchup"),str):
        raise ValueError("2MAX 批次結果必須指定位置對位")
    positions=copy.deepcopy(result.get("positionlist"))
    if not isinstance(positions,list):
        raise ValueError("來源缺少位置情境結果")
    rootfrequencymap={}
    for position in positions:
        if isinstance(position,dict) and isinstance(position.get("position"),str):
            rootfrequencymap[position["position"]]=copy.deepcopy(position.get("frequencymap"))
    output={
        "model":MODELNAME,
        "version":RESULTVERSION,
        "status":"validated",
        "modelversion":result.get("modelversion"),
        "solvername":result.get("solvername"),
        "solverversion":result.get("solverversion"),
        "resultschemaversion":result.get("resultschemaversion"),
        "tabletype":result.get("tabletype"),
        "matchup":result.get("matchup"),
        "stackbb":int(stackbb),
        "stacklist":stacklist.copy(),
        "seatlist":copy.deepcopy(result.get("seatlist")),
        "seedlist":seedlist,
        "actiontree":{
            "selected":result.get("actiontree"),
            "stability":copy.deepcopy(quality["actiontreegate"]),
        },
        "convergence":{
            "quality":copy.deepcopy(quality),
            "seedcomparison":copy.deepcopy(result.get("seedcomparison")),
            "runlist":copy.deepcopy(runlist),
        },
        "frequencymap":rootfrequencymap,
        "positionlist":positions,
    }
    output["strategyhash"]=calculate_strategy_hash(output["seatlist"],output["frequencymap"],output["positionlist"])
    issue=validate_published_result(output)
    if issue:
        raise ValueError("結果未符合可發布 schema："+"；".join(issue[:5]))
    return output


def write_published_result(result,path):
    output=build_published_result(result)
    destination=os.path.abspath(path)
    if os.path.exists(destination):
        raise FileExistsError("refusing to overwrite an existing validated result")
    os.makedirs(os.path.dirname(destination),exist_ok=True)
    temporary=destination+".tmp"
    with open(temporary,"w",encoding="utf-8") as outputfile:
        json.dump(output,outputfile,ensure_ascii=False,separators=(",",":"))
    os.replace(temporary,destination)
    return destination


def make_selftest_result():
    actionlist=[{"name":"open","kind":"raise","amount":2.5,"allin":False}]
    responseactionlist=[{"name":"fold","kind":"fold","amount":0.0,"allin":False},{"name":"call","kind":"call","amount":2.0,"allin":False}]
    rootfrequencymap={}
    btnfrequencymap={}
    bbfrequencymap={}
    btncoverage={}
    bbcoverage={}
    for handlabel in HANDLIST:
        btnfrequencymap[handlabel]={"open":1.0}
        bbfrequencymap[handlabel]={"fold":0.5,"call":0.5}
        if len(handlabel)==2:
            combocount=6
        elif handlabel.endswith("s"):
            combocount=4
        else:
            combocount=12
        btncoverage[handlabel]=combocount
        bbcoverage[handlabel]=combocount
    rootfrequencymap["BTN"]=copy.deepcopy(btnfrequencymap)
    rootfrequencymap["BB"]={}
    positionlist=[
        {
            "playerindex":0,
            "position":"BTN",
            "frequencymap":btnfrequencymap,
            "canonicalcombocoverage":btncoverage,
            "coveredhandclasscount":len(btnfrequencymap),
            "contextlist":[{
                "contextid":"btn-open",
                "publichistory":[],
                "actions":actionlist,
                "frequencymap":btnfrequencymap,
                "canonicalcombocoverage":btncoverage,
                "coveredhandclasscount":len(btnfrequencymap),
            }],
        },
        {
            "playerindex":1,
            "position":"BB",
            "frequencymap":{},
            "canonicalcombocoverage":{},
            "coveredhandclasscount":0,
            "contextlist":[{
                "contextid":"bb-vs-open",
                "publichistory":[["preflop",0,"open",2.5]],
                "actions":responseactionlist,
                "frequencymap":bbfrequencymap,
                "canonicalcombocoverage":bbcoverage,
                "coveredhandclasscount":len(bbfrequencymap),
            }],
        },
    ]
    playercertificate=[]
    for playerindex in range(2):
        playercertificate.append({
            "playerindex":playerindex,
            "deviationupper95bbperhand":0.04,
            "confidencelevel":0.95,
            "fullycovered":True,
            "samplecount":10000,
        })
    runlist=[]
    for seed in PILOTSEEDLIST:
        runlist.append({
            "seed":seed,
            "iterationcount":1000,
            "infosetcount":1000,
            "averagepolicyevaluation":{
                "requestedhandcount":100,
                "completedhandcount":100,
                "missingdecisioncount":0,
                "strategycoverage":1.0,
                "evmeanbbperhand":[0.0,0.0],
                "ev95halfwidthbb":[0.01,0.01],
                "fullycovered":True,
            },
        })
    actiontreegate={
        "passed":True,
        "selectedtree":"initial",
        "frequencycontextcoverage":1.0,
        "evcompletecoverage":True,
        "maxactionfrequencydiff":0.01,
        "maxevupper95bbdiff":0.01,
    }
    quality={
        "verified":True,
        "status":"verified",
        "frequencygate":{"passed":True,"maxdifference":0.01,"completecoverage":True,"rficompletecoverage":True,"decisioncontextscomplete":True,"decisioncontextcoverage":1.0},
        "unilateraldeviationgate":{"passed":True,"measured":True,"maximumbbperhand":0.04},
        "evconfidencegate":{"passed":True,"fullycovered":True,"maximum95halfwidthbb":0.01},
        "actiontreegate":actiontreegate,
    }
    quality["unilateraldeviationgate"]["certificate"]={
        "status":"verified",
        "method":"exact-best-response-v1",
        "strategyhash":calculate_strategy_hash(["BTN","BB"],rootfrequencymap,positionlist),
        "playerlist":copy.deepcopy(playercertificate),
    }
    return {
        "modelname":MODELNAME,
        "modelversion":9,
        "solvername":"selftest-solver",
        "solverversion":1,
        "resultschemaversion":4,
        "actiontree":"initial",
        "tabletype":"2MAX",
        "matchup":"BBvBTN",
        "seatstacklist":[20.0,20.0],
        "seatlist":["BTN","BB"],
        "runlist":runlist,
        "seedcomparison":{"allrequiredhandcontextscovered":True,"allshareddecisioncontextscovered":True,"actionsetscompatible":True,"commonhandcontextcoverage":1.0,"maxcommonhandactiondiff":0.01},
        "positionlist":positionlist,
        "quality":quality,
    }


def selftest():
    output=build_published_result(make_selftest_result())
    if output.get("version")!=RESULTVERSION or output.get("status")!="validated" or len(output.get("positionlist",[]))!=2:
        raise AssertionError("validated result export did not preserve position contexts")
    invalidresult=make_selftest_result()
    invalidresult["quality"]["verified"]=False
    try:
        build_published_result(invalidresult)
        raise AssertionError("unverified solver output was exported")
    except ValueError:
        pass
    invalidresult=build_published_result(make_selftest_result())
    invalidresult["positionlist"][1]["contextlist"][0]["frequencymap"]["AA"]["fold"]=0.4
    invalidresult["strategyhash"]=calculate_strategy_hash(invalidresult["seatlist"],invalidresult["frequencymap"],invalidresult["positionlist"])
    invalidresult["convergence"]["quality"]["unilateraldeviationgate"]["certificate"]["strategyhash"]=invalidresult["strategyhash"]
    frequencyissue=validate_published_result(invalidresult)
    if not any("頻率未落在" in item for item in frequencyissue):
        raise AssertionError("invalid context frequency total was accepted")
    invalidresult=build_published_result(make_selftest_result())
    invalidresult["convergence"]["quality"]["unilateraldeviationgate"]["certificate"]["strategyhash"]="0"*64
    if not any("未綁定目前輸出的策略頻率" in item for item in validate_published_result(invalidresult)):
        raise AssertionError("best response certificate detached from strategy was accepted")
    print("gtopreflopexport selftest passed")


if __name__=="__main__" and "--selftest" in sys.argv:
    selftest()
