# -*- coding: utf-8 -*-
"""執行核准的翻前多街模型小型三種子成本試算。"""
import argparse
import json
import sys
import time

import gtopreflopgame as game
import gtopreflopstate as statecore
from gtopreflopmccfr import HANDCLASSLIST,SOLVERVERSION,Solver


if hasattr(sys.stdout,"reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def root_frequency(solver):
    frequencylist=solver.preflop_frequency_list()
    decisionfrequencymap={}
    decisioncontextlist=[]
    for context in frequencylist:
        actionlabelist=[]
        for action in context["actions"]:
            actionlabelist.append([action["name"],action["kind"],round(action["amount"],8),action["allin"]])
        contextlabel=json.dumps([context["playerindex"],context["publichistory"],actionlabelist],ensure_ascii=False,separators=(",",":"))
        decisioncontextlist.append({
            "contextid":contextlabel,
            "playerindex":context["playerindex"],
            "publichistory":context["publichistory"],
            "actions":context["actions"],
            "frequencymap":context["frequencymap"],
            "canonicalcombocoverage":context["canonicalcombocoverage"],
        })
        for handlabel,actionfrequencymap in context["frequencymap"].items():
            decisionfrequencymap[contextlabel+"|"+handlabel]=actionfrequencymap
    playerindexlist=[0]
    if solver.playercount>2:
        playerindexlist=list(range(solver.playercount-1))
    root={
        "playerindexlist":playerindexlist,
        "expectedcontextcount":len(playerindexlist),
        "contextcount":0,
        "contextcoverage":[],
        "frequencymap":{},
        "decisionfrequencymap":decisionfrequencymap,
        "decisioncontextlist":decisioncontextlist,
        "canonicalcombocoverage":{},
    }
    for playerindex in playerindexlist:
        matchingcontext=None
        for context in frequencylist:
            if context["playerindex"]!=playerindex:
                continue
            if len(context["publichistory"])!=playerindex:
                continue
            validhistory=True
            for historyindex in range(len(context["publichistory"])):
                historyitem=context["publichistory"][historyindex]
                if historyitem[0]!="preflop" or historyitem[1]!=historyindex or historyitem[2]!="fold":
                    validhistory=False
            if validhistory:
                matchingcontext=context
                break
        coveredcount=0
        if matchingcontext is not None:
            root["contextcount"]=root["contextcount"]+1
            for handlabel,actionfrequencymap in matchingcontext["frequencymap"].items():
                contextlabel=str(playerindex)+"|"+handlabel
                root["frequencymap"][contextlabel]=actionfrequencymap
                root["canonicalcombocoverage"][contextlabel]=matchingcontext["canonicalcombocoverage"].get(handlabel,0)
                coveredcount=coveredcount+1
        root["contextcoverage"].append({
            "playerindex":playerindex,
            "coveredhandclasscount":coveredcount,
            "expectedhandclasscount":len(HANDCLASSLIST),
        })
    return root


def compare_seed_frequency(rootlist):
    decisioncontextlist=[]
    for root in rootlist:
        decisioncontextlist.append(set(root.get("decisionfrequencymap",root["frequencymap"])))
    commondecisioncontextset=set.intersection(*decisioncontextlist) if decisioncontextlist else set()
    uniondecisioncontextset=set.union(*decisioncontextlist) if decisioncontextlist else set()
    maxdiff=0.0
    maxdiffcontext=None
    maxdiffaction=None
    maxdiffseedlist=None
    maxdifffrequencylist=None
    actionsetscompatible=True
    for handlabel in commondecisioncontextset:
        actionnamelist=[]
        for root in rootlist:
            frequencymap=root.get("decisionfrequencymap",root["frequencymap"])
            actionnamelist.append(set(frequencymap[handlabel]))
        commonactionset=set.intersection(*actionnamelist) if actionnamelist else set()
        for actionset in actionnamelist:
            if actionset!=commonactionset:
                actionsetscompatible=False
        for actionname in commonactionset:
            for leftindex in range(len(rootlist)):
                leftrootmap=rootlist[leftindex].get("decisionfrequencymap",rootlist[leftindex]["frequencymap"])
                for rightindex in range(leftindex+1,len(rootlist)):
                    rightrootmap=rootlist[rightindex].get("decisionfrequencymap",rootlist[rightindex]["frequencymap"])
                    leftfrequency=leftrootmap[handlabel][actionname]
                    rightfrequency=rightrootmap[handlabel][actionname]
                    difference=abs(leftfrequency-rightfrequency)
                    if difference>maxdiff:
                        maxdiff=difference
                        maxdiffcontext=handlabel
                        maxdiffaction=actionname
                        maxdiffseedlist=[rootlist[leftindex].get("seed"),rootlist[rightindex].get("seed")]
                        maxdifffrequencylist=[leftfrequency,rightfrequency]
    expectedrfiset=set()
    expectedplayerindexlist=rootlist[0]["playerindexlist"] if rootlist else []
    for playerindex in expectedplayerindexlist:
        for handlabel in HANDCLASSLIST:
            expectedrfiset.add(str(playerindex)+"|"+handlabel)
    rootfrequencylist=[]
    for root in rootlist:
        rootfrequencylist.append(set(root["frequencymap"]))
    commonrfi=set.intersection(*rootfrequencylist) if rootfrequencylist else set()
    allrequiredrficovered=commonrfi==expectedrfiset
    alldecisioncontextscovered=commondecisioncontextset==uniondecisioncontextset
    complete=allrequiredrficovered and alldecisioncontextscovered and actionsetscompatible
    return {
        "commonhandcontextcount":len(commondecisioncontextset),
        "unionhandcontextcount":len(uniondecisioncontextset),
        "commonhandcontextcoverage":len(commondecisioncontextset)/len(uniondecisioncontextset) if uniondecisioncontextset else 0.0,
        "expectedhandcontextcount":len(expectedrfiset),
        "allrequiredrficovered":allrequiredrficovered,
        "allshareddecisioncontextscovered":alldecisioncontextscovered,
        "coveredcontextcount":rootlist[0]["contextcount"] if rootlist else 0,
        "expectedcontextcount":len(expectedplayerindexlist),
        "allrequiredhandcontextscovered":complete,
        "actionsetscompatible":actionsetscompatible,
        "maxcommonhandactiondiff":maxdiff,
        "maxdifferencecontext":maxdiffcontext,
        "maxdifferenceaction":maxdiffaction,
        "maxdifferenceseedlist":maxdiffseedlist,
        "maxdifferencefrequencylist":maxdifffrequencylist,
    }


def selftest_compare_seed_frequency():
    rootlist=[
        {"seed":20261010,"playerindexlist":[0],"contextcount":1,"frequencymap":{"0|AA":{"fold":0.5}},"decisionfrequencymap":{"rfi|AA":{"fold":0.5}}},
        {"seed":20261011,"playerindexlist":[0],"contextcount":1,"frequencymap":{"0|AA":{"fold":0.1}},"decisionfrequencymap":{"rfi|AA":{"fold":0.1}}},
        {"seed":20261012,"playerindexlist":[0],"contextcount":1,"frequencymap":{"0|AA":{"fold":0.9}},"decisionfrequencymap":{"rfi|AA":{"fold":0.9}}},
    ]
    comparison=compare_seed_frequency(rootlist)
    if abs(comparison["maxcommonhandactiondiff"]-0.8)>1e-12 or comparison["maxdifferenceseedlist"]!=[20261011,20261012]:
        raise AssertionError("frequency comparison must check every seed pair")
    rfifrequencymap={"0|"+handlabel:{"fold":0.5} for handlabel in HANDCLASSLIST}
    decisionfrequencymap={"0|"+handlabel:{"fold":0.5} for handlabel in HANDCLASSLIST}
    decisionfrequencymap["branch|AA"]={"call":0.5,"raise":0.5}
    coverageprobe=[]
    for seed in [20261010,20261011,20261012]:
        coverageprobe.append({
            "seed":seed,
            "playerindexlist":[0],
            "contextcount":1,
            "frequencymap":rfifrequencymap.copy(),
            "decisionfrequencymap":decisionfrequencymap.copy(),
        })
    coveragecomparison=compare_seed_frequency(coverageprobe)
    if not coveragecomparison["allrequiredrficovered"] or not coveragecomparison["allshareddecisioncontextscovered"]:
        raise AssertionError("complete RFI and shared decision context coverage should pass")
    del coverageprobe[2]["decisionfrequencymap"]["branch|AA"]
    missingcomparison=compare_seed_frequency(coverageprobe)
    if missingcomparison["allshareddecisioncontextscovered"] or missingcomparison["allrequiredhandcontextscovered"]:
        raise AssertionError("a decision context missing from one seed must fail coverage")
    treebase={"actiontree":"initial","iterationsperseed":1000,"seedlist":[20261010,20261011,20261012],"pilotlist":[]}
    treeexpanded={"actiontree":"expanded","iterationsperseed":1000,"seedlist":[20261010,20261011,20261012],"pilotlist":[]}
    for report in [treebase,treeexpanded]:
        report["pilotlist"].append({"id":"hu-btn-bb-100","runlist":[],"seedcomparison":{"allrequiredhandcontextscovered":True}})
        for seed in report["seedlist"]:
            report["pilotlist"][0]["runlist"].append({
                "seed":seed,
                "decisionfrequencymap":{"RFI|AA":{"fold":0.5,"raise":0.5},"RFI|KK":{"fold":0.25,"raise":0.75}},
                "averagepolicyevaluation":{"fullycovered":True,"evmeanbbperhand":[0.0,0.0],"ev95halfwidthbb":[0.005,0.005]},
            })
    treecomparison=compare_actiontree_reports(treebase,treeexpanded)
    if not treecomparison["allpilotfrequencygatepassed"] or not treecomparison["allpilotevgatepassed"]:
        raise AssertionError("identical action tree strategies and close fully covered EVs should pass")
    treeexpanded["pilotlist"][0]["seedcomparison"]["allrequiredhandcontextscovered"]=False
    incompletebasecomparison=compare_actiontree_reports(treebase,treeexpanded)
    if incompletebasecomparison["allpilotfrequencygatepassed"]:
        raise AssertionError("a tree with incomplete within-tree seed coverage must fail the tree comparison")
    treeexpanded["pilotlist"][0]["seedcomparison"]["allrequiredhandcontextscovered"]=True
    treeexpanded["pilotlist"][0]["runlist"][2]["decisionfrequencymap"].pop("RFI|KK")
    missingtreecomparison=compare_actiontree_reports(treebase,treeexpanded)
    if missingtreecomparison["allpilotfrequencygatepassed"]:
        raise AssertionError("missing action tree context must fail frequency coverage")
    print("gtoprefloppilot seed comparison selftest passed")


def run_pilots(iterations,seedlist=None,abstraction="exact",pilotidlist=None,evaluations=0,actiontree="initial"):
    if seedlist is None:
        seedlist=game.PILOTSEEDS
    report={
        "solver":game.MODELNAME,
        "modelversion":game.MODELVERSION,
        "solverversion":SOLVERVERSION,
        "abstraction":abstraction,
        "actiontree":actiontree,
        "iterationsperseed":iterations,
        "seedlist":seedlist,
        "postflopbetfractions":game.postflop_bet_fractions(actiontree),
        "postflopaggressionlimit":game.postflop_aggression_limit(actiontree),
        "qualitystatus":"not-evaluated",
        "qualityreason":"The sampled regret summary is diagnostic only; unilateral best-response EV and EV confidence intervals remain uncomputed.",
        "pilotlist":[],
    }
    selectedpilotlist=[]
    for pilot in game.PILOTLIST:
        if pilotidlist is None or pilot["id"] in pilotidlist:
            selectedpilotlist.append(pilot)
    if not selectedpilotlist:
        raise ValueError("at least one known pilot id must be selected")
    for pilot in selectedpilotlist:
        buttonindex=0
        if pilot["tabletype"]=="9MAX":
            buttonindex=6
        rootlist=[]
        runlist=[]
        for seed in seedlist:
            started=time.perf_counter()
            solver=Solver(pilot["seatstacklist"],buttonindex,seed,abstraction,actiontree)
            for iteration in range(iterations):
                solver.run_iteration()
                if (iteration+1)%100==0 or iteration+1==iterations:
                    print(json.dumps({"pilot":pilot["id"],"seed":seed,"iteration":iteration+1,"infosets":len(solver.nodelist),"elapsedseconds":round(time.perf_counter()-started,3)},ensure_ascii=False),flush=True)
            duration=time.perf_counter()-started
            root=root_frequency(solver)
            regretreport=solver.counterfactual_regret_summary()
            evaluation=None
            if evaluations>0:
                evaluation=solver.evaluate_average_policy(evaluations,seed+900000)
            rootlist.append(root)
            runlist.append({
                "seed":seed,
                "elapsedseconds":round(duration,3),
                "infosetcount":len(solver.nodelist),
                "rootcontextcount":root["contextcount"],
                "expectedrootcontextcount":root["expectedcontextcount"],
                "rootcontextcoverage":root["contextcoverage"],
                "rootcoveredhandclasscount":len(root["frequencymap"]),
                "rootcoveredcanonicalcombocount":sum(root["canonicalcombocoverage"].values()),
                "counterfactualregret":regretreport,
                "averagepolicyevaluation":evaluation,
                "rootfrequencymap":root["frequencymap"],
                "decisionfrequencymap":root["decisionfrequencymap"],
            })
        comparison=compare_seed_frequency(rootlist)
        report["pilotlist"].append({
            "id":pilot["id"],
            "tabletype":pilot["tabletype"],
            "seatstacklist":pilot["seatstacklist"],
            "buttonindex":buttonindex,
            "runlist":runlist,
            "seedcomparison":comparison,
            "verified":False,
        })
        seedsummarylist=[]
        for run in runlist:
            seedsummarylist.append({
                "seed":run["seed"],
                "elapsedseconds":run["elapsedseconds"],
                "infosetcount":run["infosetcount"],
                "rootcoveredhandclasscount":run["rootcoveredhandclasscount"],
                "counterfactualregret":run["counterfactualregret"],
                "averagepolicyevaluation":run["averagepolicyevaluation"],
            })
        print(json.dumps({"pilot":pilot["id"],"actiontree":actiontree,"seedsummarylist":seedsummarylist,"comparison":comparison},ensure_ascii=False))
    return report


def compare_actiontree_reports(initialreport,expandedreport):
    if initialreport.get("actiontree")!="initial" or expandedreport.get("actiontree")!="expanded":
        raise ValueError("action tree comparison requires initial and expanded reports")
    initialpilotmap={pilot["id"]:pilot for pilot in initialreport["pilotlist"]}
    expandedpilotmap={pilot["id"]:pilot for pilot in expandedreport["pilotlist"]}
    if set(initialpilotmap)!=set(expandedpilotmap):
        raise ValueError("action tree reports must contain the same pilot ids")
    comparisonlist=[]
    for pilotid in sorted(initialpilotmap):
        initialrunmap={run["seed"]:run for run in initialpilotmap[pilotid]["runlist"]}
        expandedrunmap={run["seed"]:run for run in expandedpilotmap[pilotid]["runlist"]}
        if set(initialrunmap)!=set(expandedrunmap):
            raise ValueError("action tree reports must contain the same seed ids")
        maxfrequencydiff=0.0
        maxfrequencycontext=None
        maxfrequencyaction=None
        maxfrequencyseed=None
        maxfrequencylist=None
        commoncontextcount=0
        unioncontextcount=0
        actionsetscompatible=True
        maximumevdiff=None
        maximumevupper95diff=None
        evaluationcompleteed=True
        for seed in sorted(initialrunmap):
            initialfrequency=initialrunmap[seed]["decisionfrequencymap"]
            expandedfrequency=expandedrunmap[seed]["decisionfrequencymap"]
            commoncontextset=set(initialfrequency).intersection(set(expandedfrequency))
            unioncontextset=set(initialfrequency).union(set(expandedfrequency))
            commoncontextcount=commoncontextcount+len(commoncontextset)
            unioncontextcount=unioncontextcount+len(unioncontextset)
            for contextlabel in commoncontextset:
                initialactionset=set(initialfrequency[contextlabel])
                expandedactionset=set(expandedfrequency[contextlabel])
                commonactionset=initialactionset.intersection(expandedactionset)
                if initialactionset!=expandedactionset:
                    actionsetscompatible=False
                for actionname in commonactionset:
                    initialvalue=initialfrequency[contextlabel][actionname]
                    expandedvalue=expandedfrequency[contextlabel][actionname]
                    difference=abs(initialvalue-expandedvalue)
                    if difference>maxfrequencydiff:
                        maxfrequencydiff=difference
                        maxfrequencycontext=contextlabel
                        maxfrequencyaction=actionname
                        maxfrequencyseed=seed
                        maxfrequencylist=[initialvalue,expandedvalue]
            initialevaluation=initialrunmap[seed]["averagepolicyevaluation"]
            expandedevaluation=expandedrunmap[seed]["averagepolicyevaluation"]
            if initialevaluation is not None and expandedevaluation is not None:
                if not initialevaluation["fullycovered"] or not expandedevaluation["fullycovered"]:
                    evaluationcompleteed=False
                for playerindex in range(min(len(initialevaluation["evmeanbbperhand"]),len(expandedevaluation["evmeanbbperhand"]))):
                    initialmean=initialevaluation["evmeanbbperhand"][playerindex]
                    expandedmean=expandedevaluation["evmeanbbperhand"][playerindex]
                    initialwidth=initialevaluation["ev95halfwidthbb"][playerindex]
                    expandedwidth=expandedevaluation["ev95halfwidthbb"][playerindex]
                    if initialmean is not None and expandedmean is not None and initialwidth is not None and expandedwidth is not None:
                        difference=abs(initialmean-expandedmean)
                        upper95=difference+initialwidth+expandedwidth
                        if maximumevdiff is None or difference>maximumevdiff:
                            maximumevdiff=difference
                        if maximumevupper95diff is None or upper95>maximumevupper95diff:
                            maximumevupper95diff=upper95
            else:
                evaluationcompleteed=False
        coverage=commoncontextcount/unioncontextcount if unioncontextcount else 0.0
        initialseedcoverage=initialpilotmap[pilotid]["seedcomparison"]["allrequiredhandcontextscovered"]
        expandedseedcoverage=expandedpilotmap[pilotid]["seedcomparison"]["allrequiredhandcontextscovered"]
        comparisonlist.append({
            "pilotid":pilotid,
            "commoncontextcount":commoncontextcount,
            "unioncontextcount":unioncontextcount,
            "contextcoverage":coverage,
            "actionsetscompatible":actionsetscompatible,
            "maxactionfrequencydiff":maxfrequencydiff,
            "maxactionfrequencycontext":maxfrequencycontext,
            "maxactionfrequencyaction":maxfrequencyaction,
            "maxactionfrequencyseed":maxfrequencyseed,
            "maxactionfrequencyvalues":maxfrequencylist,
            "maxevmeanbbdiff":maximumevdiff,
            "maxevupper95bbdiff":maximumevupper95diff,
            "evcompletecoverage":evaluationcompleteed,
            "initialseedcoveragepassed":initialseedcoverage,
            "expandedseedcoveragepassed":expandedseedcoverage,
            "frequencygatepassed":coverage==1.0 and actionsetscompatible and initialseedcoverage and expandedseedcoverage and maxfrequencydiff<=game.MAXACTIONFREQDIFF,
            "evgatepassed":evaluationcompleteed and maximumevupper95diff is not None and maximumevupper95diff<=game.MAXTREEEVDIFFBB,
        })
    return {
        "iterationsperseed":initialreport["iterationsperseed"],
        "seedlist":initialreport["seedlist"],
        "initialtree":game.POSTFLOPBETFRACS,
        "expandedtree":game.EXPANDEDPOSTFLOPBETFRACS,
        "pilotlist":comparisonlist,
        "allpilotfrequencygatepassed":all(pilot["frequencygatepassed"] for pilot in comparisonlist),
        "allpilotevgatepassed":all(pilot["evgatepassed"] for pilot in comparisonlist),
    }


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--iterations",type=int,default=100)
    parser.add_argument("--abstraction",choices=["exact","coarse"],default="exact")
    parser.add_argument("--pilot",action="append",choices=[pilot["id"] for pilot in game.PILOTLIST])
    parser.add_argument("--evaluations",type=int,default=0)
    parser.add_argument("--actiontree",choices=["initial","expanded"],default="initial")
    parser.add_argument("--selftest",action="store_true")
    parser.add_argument("--output",default="")
    parser.add_argument("--compare-initial",default="")
    parser.add_argument("--compare-expanded",default="")
    parser.add_argument("--comparison-output",default="")
    arguments=parser.parse_args()
    if arguments.selftest:
        selftest_compare_seed_frequency()
    elif arguments.compare_initial or arguments.compare_expanded or arguments.comparison_output:
        if not arguments.compare_initial or not arguments.compare_expanded or not arguments.comparison_output:
            raise SystemExit("--compare-initial, --compare-expanded and --comparison-output must be used together")
        with open(arguments.compare_initial,"r",encoding="utf-8") as inputfile:
            initialreport=json.load(inputfile)
        with open(arguments.compare_expanded,"r",encoding="utf-8") as inputfile:
            expandedreport=json.load(inputfile)
        comparison=compare_actiontree_reports(initialreport,expandedreport)
        with open(arguments.comparison_output,"w",encoding="utf-8") as outputfile:
            json.dump(comparison,outputfile,ensure_ascii=False,indent=2)
        print(json.dumps({"comparisonoutput":arguments.comparison_output,"frequencygatepassed":comparison["allpilotfrequencygatepassed"],"evgatepassed":comparison["allpilotevgatepassed"]},ensure_ascii=False))
    elif arguments.output:
        report=run_pilots(arguments.iterations,abstraction=arguments.abstraction,pilotidlist=arguments.pilot,evaluations=arguments.evaluations,actiontree=arguments.actiontree)
        with open(arguments.output,"w",encoding="utf-8") as outputfile:
            json.dump(report,outputfile,ensure_ascii=False,indent=2)
        print(json.dumps({"output":arguments.output,"qualitystatus":report["qualitystatus"]},ensure_ascii=False))
    else:
        raise SystemExit("--output is required when not running --selftest")
