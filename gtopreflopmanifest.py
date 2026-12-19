# -*- coding: utf-8 -*-
"""由完整且已驗證的翻前批次結果建立 manifest。"""
import argparse
import json
import os
import re
import sys
import tempfile

ROOT=os.path.dirname(os.path.abspath(__file__))
AUDITPATH=os.path.join(ROOT,"tools","audit")
if ROOT not in sys.path:
    sys.path.insert(0,ROOT)
if AUDITPATH not in sys.path:
    sys.path.insert(0,AUDITPATH)

from gtopreflopexport import PILOTRESULTVERSION,validate_published_result
import checkpreflop as audit

MODELNAME="preflop-multistreet-cfr"
MANIFESTVERSION=1
RESULTROOT=os.path.join(ROOT,"gtopreflopresults")
RESULTFILECOUNT=36*47+22


def load_source_profiles(source):
    matchupmatch=re.search(r'let\s+GTO3BETMATCHUPS\s*=\s*\[([^\]]*)\]',source)
    stackblock=audit.readconstblock(source,"GTOSTACKS")
    stackmatch=re.search(r'"DEEPTREE"\s*:\s*\[([^\]]*)\]',stackblock)
    if not matchupmatch or not stackmatch:
        raise ValueError("無法從 gto 資料讀取對位與 DEEPTREE 檔位")
    matchuplist=re.findall(r'"([^\"]+)"',matchupmatch.group(1))
    stacklist=sorted(set(int(value) for value in re.findall(r"\d+",stackmatch.group(1))))
    if len(matchuplist)!=36 or len(set(matchuplist))!=36 or len(stacklist)!=47:
        raise ValueError("gto 資料必須列出 36 個對位與 47 檔 DEEPTREE")
    return matchuplist,stacklist


def read_json_file(path,description):
    try:
        with open(path,"r",encoding="utf-8") as inputfile:
            return json.load(inputfile)
    except (OSError,ValueError) as error:
        raise ValueError(description+" 無法讀取："+str(error))


def read_valid_result(resultroot,relativepath,tabletype,profilevalue):
    filepath=os.path.realpath(os.path.join(resultroot,relativepath))
    rootpath=os.path.realpath(resultroot)
    try:
        insideed=os.path.commonpath([rootpath,filepath])==rootpath
    except ValueError:
        insideed=False
    if not insideed or not os.path.isfile(filepath):
        raise ValueError("缺少結果檔："+relativepath)
    result=read_json_file(filepath,"結果檔 "+relativepath)
    issue=validate_published_result(result)
    if issue:
        raise ValueError(relativepath+" 尚未通過品質驗證："+"；".join(issue[:4]))
    if result.get("tabletype")!=tabletype:
        raise ValueError(relativepath+" 桌型與檔案位置不一致")
    if tabletype=="2MAX":
        if result.get("matchup")!=profilevalue:
            raise ValueError(relativepath+" 對位與檔案路徑不一致")
    elif result.get("stackbb")!=profilevalue or result.get("stacklist")!=[profilevalue]*9:
        raise ValueError(relativepath+" 9MAX 計分牌向量與檔案路徑不一致")
    return result


def collect_result_files(resultroot,matchuplist,stacklist):
    resultfilelist=[]
    twoplayerresultlist=[]
    ninemaxresultlist=[]
    for matchup in matchuplist:
        for stackbb in stacklist:
            relativepath="2max/%s/%s.json"%(matchup,stackbb)
            result=read_valid_result(resultroot,relativepath,"2MAX",matchup)
            if result.get("stackbb")!=stackbb or result.get("stacklist")!=[stackbb,stackbb]:
                raise ValueError(relativepath+" HU 計分牌與檔案路徑不一致")
            resultfilelist.append(relativepath)
            twoplayerresultlist.append(result)
    for stackbb in range(19,41):
        relativepath="9max/%s.json"%stackbb
        result=read_valid_result(resultroot,relativepath,"9MAX",stackbb)
        resultfilelist.append(relativepath)
        ninemaxresultlist.append(result)
    if len(resultfilelist)!=RESULTFILECOUNT:
        raise ValueError("批次結果數不等於 1,714")
    return resultfilelist,twoplayerresultlist,ninemaxresultlist


def collect_pilots(resultroot):
    pilotfilemap={}
    pilotmap={}
    for pilotid in audit.PILOTIDS:
        relativepathlist=[]
        seedresultlist=[]
        for seed in audit.PILOTSEEDS:
            relativepath="pilot/%s/%s.json"%(pilotid,seed)
            filepath=os.path.realpath(os.path.join(resultroot,relativepath))
            rootpath=os.path.realpath(resultroot)
            try:
                insideed=os.path.commonpath([rootpath,filepath])==rootpath
            except ValueError:
                insideed=False
            if not insideed or not os.path.isfile(filepath):
                raise ValueError("缺少 pilot 種子檔："+relativepath)
            result=read_json_file(filepath,"pilot "+relativepath)
            if not isinstance(result,dict) or result.get("model")!=MODELNAME or result.get("version")!=PILOTRESULTVERSION or result.get("pilotid")!=pilotid:
                raise ValueError(relativepath+" pilot 格式或情境識別不符")
            relativepathlist.append(relativepath)
            seedresultlist.append(result)
        issue,metrics=audit.validatepilotseedresults(seedresultlist)
        if issue:
            raise ValueError(pilotid+" pilot 品質 gate 未通過："+"；".join(issue[:4]))
        pilotfilemap[pilotid]=relativepathlist
        pilotmap[pilotid]={
            "seeds":audit.PILOTSEEDS.copy(),
            "passed":True,
            "actionfrequencydiff":metrics["actionfrequencydiff"],
            "maxunilateraldeviationbb":metrics["maxunilateraldeviationbb"],
            "ev95halfwidthbb":metrics["ev95halfwidthbb"],
        }
    return pilotfilemap,pilotmap


def result_quality_maximum(resultlist,keypath):
    maximum=0.0
    for result in resultlist:
        value=result
        for key in keypath:
            value=value[key]
        if value>maximum:
            maximum=value
    return maximum


def build_coverage(resultlist,presentcount,firstcountname,firstcount,secondcountname,secondcount):
    return {
        "presentCount":presentcount,
        firstcountname:firstcount,
        secondcountname:secondcount,
        "frequenciesValid":True,
        "maxUnilateralDeviationBB":result_quality_maximum(resultlist,["convergence","quality","unilateraldeviationgate","maximumbbperhand"]),
        "maxEV95HalfWidthBB":result_quality_maximum(resultlist,["convergence","quality","evconfidencegate","maximum95halfwidthbb"]),
        "treeActionFrequencyDiff":result_quality_maximum(resultlist,["convergence","quality","actiontreegate","maxactionfrequencydiff"]),
        "treeEVDiffBB":result_quality_maximum(resultlist,["convergence","quality","actiontreegate","maxevupper95bbdiff"]),
    }


def build_manifest(resultroot=RESULTROOT):
    sourcepath=os.path.join(ROOT,"frontend","gtodata.js")
    try:
        with open(sourcepath,"r",encoding="utf-8") as sourcefile:
            source=sourcefile.read()
    except OSError as error:
        raise ValueError("無法讀取 frontend/gtodata.js："+str(error))
    matchuplist,stacklist=load_source_profiles(source)
    resultfilelist,twoplayerresultlist,ninemaxresultlist=collect_result_files(resultroot,matchuplist,stacklist)
    pilotfilemap,pilotmap=collect_pilots(resultroot)
    manifest={
        "model":MODELNAME,
        "version":MANIFESTVERSION,
        "status":"validated",
        "pilots":pilotmap,
        "pilotFiles":pilotfilemap,
        "coverage":{
            "twoPlayer":build_coverage(twoplayerresultlist,36*47,"matchupCount",36,"stackCount",47),
            "nineMaxEqualStack":build_coverage(ninemaxresultlist,22,"profileCount",22,"seatCount",9),
        },
        "resultFiles":resultfilelist,
    }
    issue=audit.validatepreflopmanifest(manifest)
    issue=issue+audit.validate_solver_pilot_files(manifest,resultroot)
    if os.path.realpath(resultroot)==os.path.realpath(RESULTROOT):
        issue=issue+audit.validate_solver_result_files(manifest,source)
    if issue:
        raise ValueError("manifest 未通過逐檔稽核："+"；".join(issue[:6]))
    return manifest


def write_manifest(manifestpath,replaceed=False):
    if os.path.exists(manifestpath) and not replaceed:
        raise FileExistsError("manifest 已存在；確認後使用 --replace 才能更新")
    manifest=build_manifest()
    os.makedirs(os.path.dirname(manifestpath),exist_ok=True)
    temporarypath=manifestpath+".tmp"
    with open(temporarypath,"w",encoding="utf-8") as outputfile:
        json.dump(manifest,outputfile,ensure_ascii=False,separators=(",",":"))
    os.replace(temporarypath,manifestpath)
    return manifestpath


def selftest():
    with tempfile.TemporaryDirectory() as temporarydirectory:
        try:
            build_manifest(temporarydirectory)
            raise AssertionError("an empty result directory produced a validated manifest")
        except ValueError as error:
            if "缺少結果檔" not in str(error):
                raise
    print("gtopreflopmanifest fail-closed selftest passed")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--replace",action="store_true")
    parser.add_argument("--selftest",action="store_true")
    args=parser.parse_args()
    if args.selftest:
        selftest()
    else:
        path=write_manifest(os.path.join(RESULTROOT,"manifest.json"),args.replace)
        print("validated preflop manifest written: "+path)


if __name__=="__main__":
    main()
