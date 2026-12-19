# -*- coding: utf-8 -*-
"""把有完整最佳回應與 EV 證據的 pilot 報告轉為稽核用逐種子檔案。"""
import argparse
import json
import os
import sys

ROOT=os.path.dirname(os.path.abspath(__file__))
AUDITPATH=os.path.join(ROOT,"tools","audit")
if ROOT not in sys.path:
    sys.path.insert(0,ROOT)
if AUDITPATH not in sys.path:
    sys.path.insert(0,AUDITPATH)

import checkpreflop as audit
import gtopreflopgame as game
from gtopreflopmccfr import SOLVERVERSION
from gtopreflopexport import PILOTRESULTVERSION,calculate_pilot_strategy_hash,flatten_pilot_frequencies,validate_bestresponse_certificate


MODELNAME="preflop-multistreet-cfr"
RESULTVERSION=PILOTRESULTVERSION
PILOTSEEDLIST=audit.PILOTSEEDS.copy()
PILOTPROFILEMAP={}
for pilot in game.PILOTLIST:
    PILOTPROFILEMAP[pilot["id"]]=pilot


def valid_number(value,minimum,maximum):
    return not isinstance(value,bool) and isinstance(value,(int,float)) and minimum<=value<=maximum


def deviation_summary(certificate,playercount,strategyhash):
    issue=validate_bestresponse_certificate(certificate,playercount,strategyhash)
    if issue:
        raise ValueError("pilot 最佳回應證書無效："+issue[0])
    maximum=0.0
    for player in certificate["playerlist"]:
        value=player["deviationupper95bbperhand"]
        if value>maximum:
            maximum=value
    if maximum>audit.MAXPILOTUNILATERAL:
        raise ValueError("pilot 最大單方偏離收益超過 0.05bb／手")
    return maximum


def evaluation_summary(evaluation,playercount):
    if not isinstance(evaluation,dict) or evaluation.get("fullycovered") is not True:
        raise ValueError("pilot 平均策略 EV 未完整覆蓋")
    requested=evaluation.get("requestedhandcount")
    completed=evaluation.get("completedhandcount")
    if isinstance(requested,bool) or not isinstance(requested,int) or requested<30 or completed!=requested or evaluation.get("strategycoverage")!=1.0 or evaluation.get("missingdecisioncount")!=0:
        raise ValueError("pilot EV rollout 樣本或決策覆蓋不完整")
    meanlist=evaluation.get("evmeanbbperhand")
    halfwidthlist=evaluation.get("ev95halfwidthbb")
    if not isinstance(meanlist,list) or len(meanlist)!=playercount or not isinstance(halfwidthlist,list) or len(halfwidthlist)!=playercount:
        raise ValueError("pilot EV 的座位資料不完整")
    totalmean=0.0
    maximum=0.0
    for playerindex in range(playercount):
        if not valid_number(meanlist[playerindex],-1000000.0,1000000.0) or not valid_number(halfwidthlist[playerindex],0.0,audit.MAXPILOTEVHALFWIDTH):
            raise ValueError("pilot EV 平均值或 95% 信賴區間無效")
        totalmean=totalmean+meanlist[playerindex]
        if halfwidthlist[playerindex]>maximum:
            maximum=halfwidthlist[playerindex]
    if abs(totalmean)>1e-6:
        raise ValueError("pilot 玩家 EV 平均值總和不為零")
    return maximum


def build_seed_result(report,pilotresult,run):
    pilotid=pilotresult.get("id")
    if not isinstance(pilotid,str) or pilotid not in PILOTPROFILEMAP:
        raise ValueError("pilot 情境不在核准清單")
    expectedpilot=PILOTPROFILEMAP[pilotid]
    if pilotresult.get("tabletype")!=expectedpilot["tabletype"] or pilotresult.get("seatstacklist")!=expectedpilot["seatstacklist"]:
        raise ValueError(pilotid+" 計分牌向量或桌型不符合 pilot 設定")
    expectedbuttonindex=0
    if expectedpilot["tabletype"]=="9MAX":
        expectedbuttonindex=6
    if pilotresult.get("buttonindex")!=expectedbuttonindex:
        raise ValueError(pilotid+" button index 不符合 pilot 設定")
    if report.get("modelversion")!=game.MODELVERSION or report.get("solverversion")!=SOLVERVERSION:
        raise ValueError("pilot 報告模型或 solver 版本過期")
    if run.get("seed") not in PILOTSEEDLIST:
        raise ValueError(pilotid+" 種子不在核准清單")
    seed=run["seed"]
    decisionfrequencymap=run.get("decisionfrequencymap")
    mainactionfreq=flatten_pilot_frequencies(decisionfrequencymap)
    strategyhash=calculate_pilot_strategy_hash(pilotid,seed,report.get("actiontree"),report.get("abstraction"),pilotresult,decisionfrequencymap)
    certificate=run.get("bestresponsecertificate")
    deviation=deviation_summary(certificate,len(expectedpilot["seatstacklist"]),strategyhash)
    halfwidth=evaluation_summary(run.get("averagepolicyevaluation"),len(expectedpilot["seatstacklist"]))
    return {
        "model":MODELNAME,
        "version":RESULTVERSION,
        "pilotid":pilotid,
        "seed":seed,
        "modelversion":report.get("modelversion"),
        "solverversion":report.get("solverversion"),
        "tabletype":expectedpilot["tabletype"],
        "seatstacklist":expectedpilot["seatstacklist"],
        "buttonindex":expectedbuttonindex,
        "actiontree":report.get("actiontree"),
        "abstraction":report.get("abstraction"),
        "strategyhash":strategyhash,
        "decisionfrequencymap":decisionfrequencymap,
        "bestresponsecertificate":certificate,
        "averagepolicyevaluation":run.get("averagepolicyevaluation"),
        "mainactionfreq":mainactionfreq,
        "maxunilateraldeviationbb":deviation,
        "ev95halfwidthbb":halfwidth,
    }


def build_pilot_files(report):
    if not isinstance(report,dict) or report.get("solver")!=game.MODELNAME or report.get("actiontree") not in ["initial","expanded"] or report.get("abstraction") not in ["exact","coarse"]:
        raise ValueError("pilot 報告的模型或行動樹設定不支援")
    if report.get("seedlist")!=PILOTSEEDLIST:
        raise ValueError("pilot 報告未依序包含三個核准種子")
    pilotlist=report.get("pilotlist")
    if not isinstance(pilotlist,list) or set(pilot.get("id") for pilot in pilotlist if isinstance(pilot,dict))!=set(audit.PILOTIDS):
        raise ValueError("pilot 報告必須完整包含三個核准情境")
    if len(pilotlist)!=len(audit.PILOTIDS) or not all(isinstance(pilot,dict) for pilot in pilotlist):
        raise ValueError("pilot 報告含重複或無效情境")
    outputfilemap={}
    for pilotresult in pilotlist:
        pilotid=pilotresult["id"]
        runlist=pilotresult.get("runlist")
        if not isinstance(runlist,list) or len(runlist)!=len(PILOTSEEDLIST) or not all(isinstance(run,dict) for run in runlist) or [run.get("seed") for run in runlist]!=PILOTSEEDLIST:
            raise ValueError(pilotid+" pilot 缺少完整且有序的三個 seed run")
        seedresultlist=[]
        for run in runlist:
            output=build_seed_result(report,pilotresult,run)
            relativepath="pilot/%s/%s.json"%(pilotid,output["seed"])
            outputfilemap[relativepath]=output
            seedresultlist.append(output)
        issue,metrics=audit.validatepilotseedresults(seedresultlist)
        if issue:
            raise ValueError(pilotid+" pilot 穩定性 gate 未通過："+issue[0])
        if set(metrics)!={"actionfrequencydiff","maxunilateraldeviationbb","ev95halfwidthbb"}:
            raise ValueError(pilotid+" pilot 稽核摘要不完整")
    return outputfilemap


def write_pilot_files(report,resultroot,replaceed=False):
    outputfilemap=build_pilot_files(report)
    destinationroot=os.path.abspath(resultroot)
    for relativepath in outputfilemap:
        destination=os.path.join(destinationroot,relativepath)
        if os.path.exists(destination) and not replaceed:
            raise FileExistsError("pilot 結果已存在；確認後使用 --replace 才能更新")
    temporaryfilelist=[]
    for relativepath,output in outputfilemap.items():
        destination=os.path.join(destinationroot,relativepath)
        os.makedirs(os.path.dirname(destination),exist_ok=True)
        temporary=destination+".tmp"
        with open(temporary,"w",encoding="utf-8") as outputfile:
            json.dump(output,outputfile,ensure_ascii=False,separators=(",",":"))
        temporaryfilelist.append((temporary,destination))
    for temporary,destination in temporaryfilelist:
        os.replace(temporary,destination)
    return len(outputfilemap)


def make_selftest_report():
    report={
        "solver":game.MODELNAME,
        "modelversion":game.MODELVERSION,
        "solverversion":SOLVERVERSION,
        "actiontree":"initial",
        "abstraction":"exact",
        "seedlist":PILOTSEEDLIST.copy(),
        "pilotlist":[],
    }
    for pilot in game.PILOTLIST:
        buttonindex=0
        if pilot["tabletype"]=="9MAX":
            buttonindex=6
        pilotresult={
            "id":pilot["id"],
            "tabletype":pilot["tabletype"],
            "seatstacklist":pilot["seatstacklist"],
            "buttonindex":buttonindex,
            "runlist":[],
        }
        for seed in PILOTSEEDLIST:
            decisionfrequencymap={
                "RFI|AA":{"fold":0.2,"raise":0.8},
                "RFI|KK":{"fold":0.1,"raise":0.9},
            }
            playerlist=[]
            for playerindex in range(len(pilot["seatstacklist"])):
                playerlist.append({
                    "playerindex":playerindex,
                    "deviationupper95bbperhand":0.03,
                    "confidencelevel":0.95,
                    "fullycovered":True,
                    "samplecount":10000,
                })
            certificate={
                "status":"verified",
                "method":"exact-best-response-v1",
                "strategyhash":calculate_pilot_strategy_hash(pilot["id"],seed,"initial","exact",pilotresult,decisionfrequencymap),
                "playerlist":playerlist,
            }
            meanlist=[0.0]*len(pilot["seatstacklist"])
            halflist=[0.01]*len(pilot["seatstacklist"])
            pilotresult["runlist"].append({
                "seed":seed,
                "decisionfrequencymap":decisionfrequencymap,
                "bestresponsecertificate":certificate,
                "averagepolicyevaluation":{
                    "requestedhandcount":1000,
                    "completedhandcount":1000,
                    "missingdecisioncount":0,
                    "strategycoverage":1.0,
                    "evmeanbbperhand":meanlist,
                    "ev95halfwidthbb":halflist,
                    "fullycovered":True,
                },
            })
        report["pilotlist"].append(pilotresult)
    return report


def selftest():
    report=make_selftest_report()
    outputfilemap=build_pilot_files(report)
    if len(outputfilemap)!=len(audit.PILOTIDS)*len(PILOTSEEDLIST):
        raise AssertionError("pilot exporter did not produce every seed result")
    invalidreport=make_selftest_report()
    del invalidreport["pilotlist"][0]["runlist"][0]["bestresponsecertificate"]
    try:
        build_pilot_files(invalidreport)
        raise AssertionError("pilot without a best-response certificate was exported")
    except ValueError as error:
        if "最佳回應證書" not in str(error):
            raise
    print("gtoprefloppilotexport selftest passed")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("report",nargs="?")
    parser.add_argument("--resultroot",default=os.path.join(ROOT,"gtopreflopresults"))
    parser.add_argument("--replace",action="store_true")
    parser.add_argument("--selftest",action="store_true")
    args=parser.parse_args()
    if args.selftest:
        selftest()
    elif args.report:
        report=read_report(args.report)
        writtencount=write_pilot_files(report,args.resultroot,args.replace)
        print("verified pilot seed files written: "+str(writtencount))
    else:
        parser.error("report path is required unless --selftest is used")


def read_report(path):
    try:
        with open(path,"r",encoding="utf-8") as inputfile:
            return json.load(inputfile)
    except (OSError,ValueError) as error:
        raise ValueError("pilot 報告無法讀取："+str(error))


if __name__=="__main__":
    main()
