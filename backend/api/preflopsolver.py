# -*- coding: utf-8 -*-
"""以檔案佇列、原子檢查點與單一背景執行緒提供翻前多街試算。"""
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import sys
import threading
import time
import uuid

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from function.function import errorresponse


PROJECTROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if PROJECTROOT not in sys.path:
    sys.path.insert(0,PROJECTROOT)

from gtopreflopconfig import MAXACTIONFREQDIFF,MAXEV95HALFWIDTHBB,MAXSOLVERPRIVATEBYTES,MAXSOLVERRSSBYTES,MAXUNILATERALDEVIATIONBB,MINAVAILABLECOMMITBYTES,MINAVAILABLEDISKBYTES,MINAVAILABLEMEMORYBYTES,MODELNAME,MODELVERSION,PILOTSEEDS,SOLVERNAME,SOLVERVERSION,SolverResourceLimitError,available_commit_memory,process_private_memory,psutil


STOREPATH=os.path.join(os.path.dirname(__file__),"..","log","preflopsolve")
JOBPATH=os.path.join(STOREPATH,"job")
CACHEPATH=os.path.join(STOREPATH,"cache")
STATELOCKPATH=os.path.join(STOREPATH,"state.lock")
WORKERLOCKPATH=os.path.join(STOREPATH,"worker.lock")
WORKERTHREAD=None
WORKERSTARTLOCK=threading.Lock()
WORKERSTARTED=False
solvercoremodule=None
gamecoremodule=None
CHECKPOINTCHUNK=200
DEFAULTITERATIONSPERSEED=1000
MAXITERATIONSPERSEED=50000
EVALUATIONCOUNT=1000
ACTIONTREE="initial"
RESULTSCHEMAVERSION=5
QUALITYSCHEMAVERSION=3
EXPECTEDEVALUATIONCLASSCOUNT=169
MAXQUEUEDJOBCOUNT=12
MAXACTIVEJOBSPERIP=2
MAXJOBSPERIPPERMINUTE=3
MAXRESUMEATTEMPTS=3
RATELIMITWINDOW=60
POSITIONLIST=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
HEADSUPPOSITIONLIST=["BTN","BB"]


class JobCancellationChecker(object):
    def __init__(self,jobid):
        self.jobid=jobid

    def __call__(self):
        job=read_job(self.jobid)
        if job is None:
            return True
        return job.get("state")=="cancelled" or job.get("cancelrequested") is True


def get_solver_core():
    global solvercoremodule
    if solvercoremodule is None:
        import gtopreflopmccfr
        solvercoremodule=gtopreflopmccfr
    return solvercoremodule


def get_game_core():
    global gamecoremodule
    if gamecoremodule is None:
        import gtopreflopgame
        gamecoremodule=gtopreflopgame
    return gamecoremodule


def ensure_store():
    os.makedirs(JOBPATH,exist_ok=True)
    os.makedirs(CACHEPATH,exist_ok=True)


def acquire_file_lock(path,blockinged):
    ensure_store()
    lockfile=open(path,"a+b")
    if os.path.getsize(path)==0:
        lockfile.write(b"0")
        lockfile.flush()
    lockfile.seek(0)
    while True:
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(lockfile.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lockfile.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            return lockfile
        except OSError:
            if not blockinged:
                lockfile.close()
                return None
            time.sleep(0.05)


def release_file_lock(lockfile):
    if lockfile is not None:
        try:
            lockfile.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(lockfile.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(lockfile.fileno(),fcntl.LOCK_UN)
        finally:
            lockfile.close()


def job_file_path(jobid):
    if not isinstance(jobid,str) or re.fullmatch(r"[a-f0-9]{32}",jobid) is None:
        return None
    return os.path.join(JOBPATH,jobid+".json")


def atomic_write_json(path,payload):
    os.makedirs(os.path.dirname(path),exist_ok=True)
    temporarypath=path+".tmp"
    with open(temporarypath,"w",encoding="utf-8") as outputfile:
        json.dump(payload,outputfile,ensure_ascii=False,separators=(",",":"))
    os.replace(temporarypath,path)


def read_json(path):
    if not os.path.isfile(path):
        return None
    with open(path,"r",encoding="utf-8") as inputfile:
        return json.load(inputfile)


def read_job(jobid):
    path=job_file_path(jobid)
    if path is None:
        return None
    try:
        return read_json(path)
    except (OSError,ValueError):
        return None


def update_job(jobid,changes):
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        path=job_file_path(jobid)
        if path is None:
            return None
        job=read_json(path)
        if job is None:
            return None
        for key,value in changes.items():
            job[key]=value
        job["updatedat"]=time.time()
        atomic_write_json(path,job)
        return job
    finally:
        release_file_lock(lockfile)


def cancel_job_record(jobid,clienthash):
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        path=job_file_path(jobid)
        if path is None:
            return None,"notfound"
        job=read_json(path)
        if not isinstance(job,dict) or job.get("clienthash")!=clienthash:
            return None,"notfound"
        if job.get("state")=="cancelled":
            return job,None
        if job.get("state")=="queued":
            job["state"]="cancelled"
            job["cancelrequested"]=True
            job["cancelledat"]=time.time()
        elif job.get("state")=="running":
            job["cancelrequested"]=True
            job["cancelrequestedat"]=time.time()
        else:
            return None,"notcancelable"
        job["updatedat"]=time.time()
        atomic_write_json(path,job)
        return job,None
    finally:
        release_file_lock(lockfile)


def cache_key(stacklist,buttonindex,iterationsperseed,abstraction,actiontree,matchup=None):
    payload={
        "modelname":MODELNAME,
        "modelversion":MODELVERSION,
        "solvername":SOLVERNAME,
        "solverversion":SOLVERVERSION,
        "resultschemaversion":RESULTSCHEMAVERSION,
        "qualityschemaversion":QUALITYSCHEMAVERSION,
        "stacklist":stacklist,
        "buttonindex":buttonindex,
        "matchup":matchup,
        "iterationsperseed":iterationsperseed,
        "seedlist":PILOTSEEDS,
        "evaluationcount":EVALUATIONCOUNT,
        "abstraction":abstraction,
        "actiontree":actiontree,
    }
    encoded=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def cache_file_path(cachekey):
    if not isinstance(cachekey,str) or re.fullmatch(r"[a-f0-9]{64}",cachekey) is None:
        return None
    return os.path.join(CACHEPATH,cachekey+".json.gz")


def load_cached_result(cachekey):
    path=cache_file_path(cachekey)
    if path is None or not os.path.isfile(path):
        return None
    try:
        with gzip.open(path,"rt",encoding="utf-8") as inputfile:
            result=json.load(inputfile)
        if not isinstance(result,dict) or result.get("resultschemaversion")!=RESULTSCHEMAVERSION:
            return None
        return result
    except (OSError,ValueError):
        return None


def write_gzip_json(path,data):
    temporarypath=path+".tmp"
    with gzip.open(temporarypath,"wt",encoding="utf-8",compresslevel=6) as outputfile:
        json.dump(data,outputfile,ensure_ascii=False,separators=(",",":"))
    os.replace(temporarypath,path)


def result_summary(result):
    summary=result.copy()
    positionlist=[]
    for position in result["positionlist"]:
        positionsummary=position.copy()
        contextlist=[]
        sourcecontextlist=position.get("contextlist",[])
        for contextindex in range(len(sourcecontextlist)):
            context=sourcecontextlist[contextindex]
            contextlist.append({
                "contextindex":contextindex,
                "publichistory":context["publichistory"],
                "coveredhandclasscount":context["coveredhandclasscount"],
            })
        positionsummary["contextlist"]=contextlist
        positionlist.append(positionsummary)
    summary["positionlist"]=positionlist
    return summary


def write_job_results(jobdirectory,result):
    write_gzip_json(os.path.join(jobdirectory,"result.json.gz"),result)
    write_gzip_json(os.path.join(jobdirectory,"result-summary.json.gz"),result_summary(result))
    for position in result["positionlist"]:
        positionresult={
            "playerindex":position["playerindex"],
            "position":position["position"],
            "contextlist":position["contextlist"],
        }
        write_gzip_json(os.path.join(jobdirectory,"position_%s.json.gz"%position["playerindex"]),positionresult)


def read_gzip_json(path):
    try:
        with gzip.open(path,"rt",encoding="utf-8") as inputfile:
            return json.load(inputfile)
    except (OSError,ValueError):
        return None


def load_full_job_result(job):
    resultpath=os.path.join(JOBPATH,job["jobid"],"result.json.gz")
    result=read_gzip_json(resultpath)
    if result is None:
        result=load_cached_result(job["cachekey"])
    return result


def load_job_result_summary(job):
    summarypath=os.path.join(JOBPATH,job["jobid"],"result-summary.json.gz")
    summary=read_gzip_json(summarypath)
    if summary is None:
        result=load_full_job_result(job)
        if result is not None:
            summary=result_summary(result)
    return summary


def save_cached_result(cachekey,result):
    path=cache_file_path(cachekey)
    temporarypath=path+".tmp"
    with gzip.open(temporarypath,"wt",encoding="utf-8",compresslevel=6) as outputfile:
        json.dump(result,outputfile,ensure_ascii=False,separators=(",",":"))
    os.replace(temporarypath,path)


def public_job(job):
    output={
        "jobid":job["jobid"],
        "state":job["state"],
        "progresspercent":job.get("progresspercent",0),
        "iterationsperseed":job["iterationsperseed"],
        "matchup":job.get("matchup"),
        "seedcount":len(job["seedlist"]),
        "currentseedindex":job.get("currentseedindex",0),
        "currentiteration":job.get("currentiteration",0),
        "currentinfosetcount":job.get("currentinfosetcount",0),
        "cachehit":job.get("cachehit",False),
        "createdat":job["createdat"],
        "updatedat":job["updatedat"],
    }
    if job.get("errorcode"):
        output["errorcode"]=job["errorcode"]
    if job.get("resourcelimited"):
        output["resourcelimited"]=True
        checkpointavailable=job.get("currentseedindex",0)>0 or job.get("currentiteration",0)>0
        resumeattemptcount=job.get("resumeattemptcount",0)
        output["checkpointavailable"]=checkpointavailable
        output["resumable"]=job.get("state")=="failed" and checkpointavailable and isinstance(resumeattemptcount,int) and not isinstance(resumeattemptcount,bool) and 0<=resumeattemptcount<MAXRESUMEATTEMPTS
    if job.get("resourcewait"):
        output["resourcewait"]=True
    if job.get("cancelrequested") or job.get("state")=="cancelled":
        output["cancelrequested"]=True
    return output


def get_request_ip(request):
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR","")


def request_hash(request):
    return hashlib.sha256(get_request_ip(request).encode("utf-8")).hexdigest()[:24]


def validate_job_request(data):
    if not isinstance(data,dict):
        raise ValueError("request")
    game=get_game_core()
    if set(data.keys())-set(["stacklist","iterationsperseed","abstraction","matchup"]):
        raise ValueError("request")
    stacklist=data.get("stacklist")
    if not isinstance(stacklist,list) or len(stacklist)<2 or len(stacklist)>9:
        raise ValueError("stacklist")
    normalized=game.normalize_stacks(stacklist,len(stacklist))
    iterationsperseed=data.get("iterationsperseed",DEFAULTITERATIONSPERSEED)
    if isinstance(iterationsperseed,bool) or not isinstance(iterationsperseed,int):
        raise ValueError("iterationsperseed")
    if iterationsperseed<100 or iterationsperseed>MAXITERATIONSPERSEED:
        raise ValueError("iterationsperseed")
    abstraction=data.get("abstraction","exact")
    if abstraction not in ["exact","coarse"]:
        raise ValueError("abstraction")
    buttonindex=6 if len(normalized)==9 else 0
    matchup=data.get("matchup")
    if len(normalized)==2:
        if matchup is not None:
            game.matchup_details(matchup)
    elif matchup is not None:
        raise ValueError("matchup")
    return normalized,buttonindex,iterationsperseed,abstraction,matchup


def create_job_record(stacklist,buttonindex,iterationsperseed,abstraction,actiontree,clienthash,matchup=None):
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        now=time.time()
        jobfilelist=[]
        activeipcount=0
        recentipcount=0
        for filename in os.listdir(JOBPATH):
            if not filename.endswith(".json"):
                continue
            job=read_json(os.path.join(JOBPATH,filename))
            if not isinstance(job,dict):
                continue
            if job.get("clienthash")==clienthash and now-job.get("createdat",0)<RATELIMITWINDOW:
                recentipcount=recentipcount+1
            if job.get("clienthash")==clienthash and job.get("state") in ["queued","running"]:
                activeipcount=activeipcount+1
            if job.get("state") in ["queued","running"]:
                jobfilelist.append(job)
        if activeipcount>=MAXACTIVEJOBSPERIP or recentipcount>=MAXJOBSPERIPPERMINUTE:
            return None,"limited"
        if len(jobfilelist)>=MAXQUEUEDJOBCOUNT:
            return None,"queuefull"
        jobid=uuid.uuid4().hex
        cachekey=cache_key(stacklist,buttonindex,iterationsperseed,abstraction,actiontree,matchup)
        job={
            "jobid":jobid,
            "cachekey":cachekey,
            "stacklist":stacklist,
            "buttonindex":buttonindex,
            "matchup":matchup,
            "iterationsperseed":iterationsperseed,
            "seedlist":PILOTSEEDS.copy(),
            "evaluationcount":EVALUATIONCOUNT,
            "abstraction":abstraction,
            "actiontree":actiontree,
            "clienthash":clienthash,
            "state":"queued",
            "progresspercent":0,
            "currentseedindex":0,
            "currentiteration":0,
            "currentinfosetcount":0,
            "cachehit":False,
            "createdat":now,
            "updatedat":now,
        }
        cachedresult=load_cached_result(cachekey)
        if cachedresult is not None:
            resultdirectory=os.path.join(JOBPATH,jobid)
            os.makedirs(resultdirectory,exist_ok=True)
            write_job_results(resultdirectory,cachedresult)
            job["state"]="complete"
            job["progresspercent"]=100
            job["cachehit"]=True
        atomic_write_json(job_file_path(jobid),job)
        return job,None
    finally:
        release_file_lock(lockfile)


def resume_job_record(jobid,clienthash):
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        job=read_json(job_file_path(jobid))
        if not isinstance(job,dict) or job.get("clienthash")!=clienthash:
            return None,"notfound"
        if job.get("state") in ["queued","running"]:
            return job,None
        if job.get("state")!="failed" or not job.get("resourcelimited"):
            return None,"notresumable"
        checkpointavailable=job.get("currentseedindex",0)>0 or job.get("currentiteration",0)>0
        if not checkpointavailable:
            return None,"nocheckpoint"
        resumeattemptcount=job.get("resumeattemptcount",0)
        if isinstance(resumeattemptcount,bool) or not isinstance(resumeattemptcount,int) or resumeattemptcount<0:
            return None,"notresumable"
        if resumeattemptcount>=MAXRESUMEATTEMPTS:
            return None,"limited"
        activeipcount=0
        activejobcount=0
        for filename in os.listdir(JOBPATH):
            if filename.endswith(".json"):
                candidate=read_json(os.path.join(JOBPATH,filename))
                if isinstance(candidate,dict) and candidate.get("state") in ["queued","running"]:
                    activejobcount=activejobcount+1
                    if candidate.get("clienthash")==clienthash:
                        activeipcount=activeipcount+1
        if activeipcount>=MAXACTIVEJOBSPERIP or activejobcount>=MAXQUEUEDJOBCOUNT:
            return None,"limited"
        job["state"]="queued"
        job["resumeattemptcount"]=resumeattemptcount+1
        job["resourcelimited"]=False
        job.pop("workererror",None)
        job.pop("workerpid",None)
        job["updatedat"]=time.time()
        atomic_write_json(job_file_path(jobid),job)
        return job,None
    finally:
        release_file_lock(lockfile)


def worker_resources_available():
    availableed=False
    if psutil is not None:
        try:
            process=psutil.Process(os.getpid())
            residentbytes=process.memory_info().rss
            privatebytes=process_private_memory(process)
            availablebytes=psutil.virtual_memory().available
            availablecommitbytes=available_commit_memory()[0]
            availablediskbytes=shutil.disk_usage(JOBPATH).free
            if residentbytes<MAXSOLVERRSSBYTES and privatebytes is not None and privatebytes<MAXSOLVERPRIVATEBYTES and availablebytes>MINAVAILABLEMEMORYBYTES and availablecommitbytes>MINAVAILABLECOMMITBYTES and availablediskbytes>MINAVAILABLEDISKBYTES:
                availableed=True
        except Exception:
            availableed=False
    return availableed


def queued_job_exists():
    queueded=False
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        for filename in os.listdir(JOBPATH):
            if filename.endswith(".json"):
                job=read_json(os.path.join(JOBPATH,filename))
                if isinstance(job,dict) and job.get("state")=="queued":
                    queueded=True
                    break
        return queueded
    finally:
        release_file_lock(lockfile)


def claim_next_job():
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        jobfilelist=[]
        for filename in os.listdir(JOBPATH):
            if filename.endswith(".json"):
                job=read_json(os.path.join(JOBPATH,filename))
                if isinstance(job,dict) and job.get("state")=="queued":
                    jobfilelist.append(job)
        jobfilelist.sort(key=lambda item:item.get("createdat",0))
        if not jobfilelist:
            return None
        if not worker_resources_available():
            for waitingjob in jobfilelist:
                if not waitingjob.get("resourcewait"):
                    waitingjob["resourcewait"]=True
                    waitingjob["updatedat"]=time.time()
                    atomic_write_json(job_file_path(waitingjob["jobid"]),waitingjob)
            return None
        job=jobfilelist[0]
        for waitingjob in jobfilelist:
            if waitingjob.get("resourcewait"):
                waitingjob.pop("resourcewait",None)
                waitingjob["updatedat"]=time.time()
                atomic_write_json(job_file_path(waitingjob["jobid"]),waitingjob)
        job["state"]="running"
        job["workerpid"]=os.getpid()
        job["updatedat"]=time.time()
        atomic_write_json(job_file_path(job["jobid"]),job)
        return job
    finally:
        release_file_lock(lockfile)


def recover_running_jobs():
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        for filename in os.listdir(JOBPATH):
            if filename.endswith(".json"):
                path=os.path.join(JOBPATH,filename)
                job=read_json(path)
                if isinstance(job,dict) and job.get("state")=="running":
                    if job.get("cancelrequested") is True:
                        job["state"]="cancelled"
                        job["cancelledat"]=time.time()
                        job.pop("workerpid",None)
                    else:
                        job["state"]="queued"
                        job["recovereded"]=True
                    job["updatedat"]=time.time()
                    atomic_write_json(path,job)
    finally:
        release_file_lock(lockfile)


def update_progress(job,seedindex,solver):
    completediterations=seedindex*job["iterationsperseed"]+solver.iterationcount
    totaliterations=len(job["seedlist"])*job["iterationsperseed"]
    progresspercent=int(completediterations*100/totaliterations)
    update_job(job["jobid"],{
        "progresspercent":min(99,progresspercent),
        "currentseedindex":seedindex,
        "currentiteration":solver.iterationcount,
        "currentinfosetcount":len(solver.nodelist),
    })


def root_frequencies_equal_average(rootlist):
    frequencysetlist=[]
    for root in rootlist:
        frequencysetlist.append(set(root["frequencymap"]))
    commonhandset=set.intersection(*frequencysetlist) if frequencysetlist else set()
    output={}
    for handlabel in sorted(commonhandset):
        actionnamelist=[]
        for root in rootlist:
            actionnamelist.append(set(root["frequencymap"][handlabel]))
        commonactionset=set.intersection(*actionnamelist) if actionnamelist else set()
        if not commonactionset:
            continue
        output[handlabel]={}
        for actionname in sorted(commonactionset):
            output[handlabel][actionname]=sum(root["frequencymap"][handlabel][actionname] for root in rootlist)/len(rootlist)
    return output


def combine_root_frequencies(rootlist,playercount,resultseatlist=None):
    positionlist=[]
    if not rootlist:
        return positionlist
    for playerindex in range(playercount):
        if resultseatlist is not None:
            position=resultseatlist[playerindex]
        elif playercount==2:
            position=HEADSUPPOSITIONLIST[playerindex]
        else:
            position=POSITIONLIST[playerindex]
        seedrootlist=[]
        for root in rootlist:
            selected={"playerindexlist":[playerindex],"frequencymap":{}}
            prefix=str(playerindex)+"|"
            for contextlabel,frequencymap in root["frequencymap"].items():
                if contextlabel.startswith(prefix):
                    selected["frequencymap"][contextlabel[len(prefix):]]=frequencymap
            seedrootlist.append(selected)
        averaged=root_frequencies_equal_average(seedrootlist)
        combo_coverage={}
        for contextlabel in sorted(set.intersection(*[set(root["canonicalcombocoverage"]) for root in rootlist])):
            if contextlabel.startswith(str(playerindex)+"|"):
                combo_coverage[contextlabel[len(str(playerindex)+"|"):]]=min(root["canonicalcombocoverage"][contextlabel] for root in rootlist)
        contextmaplist=[]
        for root in rootlist:
            contextmap={}
            for context in root.get("decisioncontextlist",[]):
                if context["playerindex"]==playerindex:
                    contextmap[context["contextid"]]=context
            contextmaplist.append(contextmap)
        commoncontextset=set.intersection(*[set(contextmap) for contextmap in contextmaplist]) if contextmaplist else set()
        contextlist=[]
        for contextid in sorted(commoncontextset):
            contextrootlist=[]
            for contextmap in contextmaplist:
                contextrootlist.append(contextmap[contextid])
            averagedcontext=root_frequencies_equal_average([{"frequencymap":context["frequencymap"]} for context in contextrootlist])
            commonhandset=set.intersection(*[set(context["canonicalcombocoverage"]) for context in contextrootlist]) if contextrootlist else set()
            contextcoverage={}
            for handlabel in commonhandset:
                contextcoverage[handlabel]=min(context["canonicalcombocoverage"][handlabel] for context in contextrootlist)
            selectedcontext=contextrootlist[0]
            contextlist.append({
                "contextid":contextid,
                "publichistory":selectedcontext["publichistory"],
                "actions":selectedcontext["actions"],
                "frequencymap":averagedcontext,
                "canonicalcombocoverage":contextcoverage,
                "coveredhandclasscount":len(averagedcontext),
            })
        positionlist.append({
            "playerindex":playerindex,
            "position":position,
            "frequencymap":averaged,
            "canonicalcombocoverage":combo_coverage,
            "coveredhandclasscount":len(averaged),
            "contextlist":contextlist,
        })
    return positionlist


def frequency_gate_passed(comparison):
    return comparison["allrequiredhandcontextscovered"] and comparison["allrequiredrficovered"] and comparison["allshareddecisioncontextscovered"] and comparison["commonhandcontextcoverage"]==1.0 and comparison["maxcommonhandactiondiff"]<=MAXACTIONFREQDIFF


def build_quality_report(job,runlist,rootlist,comparison):
    evcoveragecompleteed=True
    evprecisioncompleteed=True
    maximumevhalfwidth=None
    minimumstratumsamplecount=None
    requiredstratumsamplecount=None
    for run in runlist:
        evaluation=run.get("averagepolicyevaluation")
        if not isinstance(evaluation,dict):
            evcoveragecompleteed=False
            evprecisioncompleteed=False
        else:
            coveredhandclasscount=evaluation.get("coveredhandclasscount")
            if isinstance(coveredhandclasscount,bool) or not isinstance(coveredhandclasscount,int) or coveredhandclasscount!=EXPECTEDEVALUATIONCLASSCOUNT or evaluation.get("evaluationmethod")!="169-class-stratified-v1":
                evprecisioncompleteed=False
            if evaluation.get("fullycovered") is not True or evaluation.get("strategycoverage")!=1.0 or evaluation.get("completedhandcount")!=evaluation.get("requestedhandcount"):
                evcoveragecompleteed=False
                evprecisioncompleteed=False
            runminimumsamplecount=evaluation.get("minimumstratumsamplecount")
            if isinstance(runminimumsamplecount,bool) or not isinstance(runminimumsamplecount,int) or runminimumsamplecount<0:
                evprecisioncompleteed=False
            elif minimumstratumsamplecount is None or runminimumsamplecount<minimumstratumsamplecount:
                minimumstratumsamplecount=runminimumsamplecount
            runrequiredsamplecount=evaluation.get("requiredstratumsamplecount")
            if isinstance(runrequiredsamplecount,bool) or not isinstance(runrequiredsamplecount,int) or runrequiredsamplecount<1:
                evprecisioncompleteed=False
            elif requiredstratumsamplecount is None:
                requiredstratumsamplecount=runrequiredsamplecount
            elif requiredstratumsamplecount!=runrequiredsamplecount:
                evprecisioncompleteed=False
            if isinstance(runminimumsamplecount,int) and isinstance(runrequiredsamplecount,int) and runminimumsamplecount<runrequiredsamplecount:
                evprecisioncompleteed=False
            if evaluation.get("precisioncomplete") is not True:
                evprecisioncompleteed=False
            halfwidthlist=evaluation.get("ev95halfwidthbb")
            if not isinstance(halfwidthlist,list) or len(halfwidthlist)!=len(job["stacklist"]):
                evprecisioncompleteed=False
            else:
                for halfwidth in halfwidthlist:
                    if isinstance(halfwidth,bool) or not isinstance(halfwidth,(int,float)) or not math.isfinite(halfwidth) or halfwidth<0.0:
                        evprecisioncompleteed=False
                    elif maximumevhalfwidth is None or halfwidth>maximumevhalfwidth:
                        maximumevhalfwidth=halfwidth
    if not evcoveragecompleteed or not evprecisioncompleteed:
        maximumevhalfwidth=None
    frequency_passed=frequency_gate_passed(comparison)
    ev_passed=evcoveragecompleteed and evprecisioncompleteed and maximumevhalfwidth is not None and maximumevhalfwidth<=MAXEV95HALFWIDTHBB
    return {
        "verified":False,
        "status":"not-verified",
        "reason":"The unilateral best-response EV gate is not yet computed, so this result cannot be certified or used as a verified range.",
        "frequencygate":{
            "passed":frequency_passed,
            "maxdifference":comparison["maxcommonhandactiondiff"],
            "threshold":MAXACTIONFREQDIFF,
            "completecoverage":comparison["allrequiredhandcontextscovered"],
            "rficompletecoverage":comparison["allrequiredrficovered"],
            "decisioncontextscomplete":comparison["allshareddecisioncontextscovered"],
            "decisioncontextcoverage":comparison["commonhandcontextcoverage"],
        },
        "unilateraldeviationgate":{
            "passed":False,
            "maximumbbperhand":None,
            "threshold":MAXUNILATERALDEVIATIONBB,
            "measured":False,
        },
        "evconfidencegate":{
            "passed":ev_passed,
            "maximum95halfwidthbb":maximumevhalfwidth,
            "threshold":MAXEV95HALFWIDTHBB,
            "fullycovered":evcoveragecompleteed,
            "precisioncomplete":evprecisioncompleteed,
            "minimumstratumsamplecount":minimumstratumsamplecount,
            "requiredstratumsamplecount":requiredstratumsamplecount,
        },
        "iterationsperseed":job["iterationsperseed"],
        "seedlist":job["seedlist"],
    }


def run_solver_job(job):
    game=get_game_core()
    solvercore=get_solver_core()
    from gtoprefloppilot import compare_seed_frequency,root_frequency
    jobid=job["jobid"]
    jobdirectory=os.path.join(JOBPATH,jobid)
    os.makedirs(jobdirectory,exist_ok=True)
    rootlist=[]
    runlist=[]
    cancellationchecker=JobCancellationChecker(jobid)
    for seedindex in range(len(job["seedlist"])):
        if cancellationchecker():
            update_job(jobid,{"state":"cancelled","cancelrequested":True,"cancelledat":time.time()})
            return
        seed=job["seedlist"][seedindex]
        checkpointpath=os.path.join(jobdirectory,"seed_%s.jsonl.gz"%seed)
        nodecachepath=os.path.join(jobdirectory,"seed_%s.sqlite3"%seed)
        legacycheckpointpath=os.path.join(jobdirectory,"seed_%s.json.gz"%seed)
        solver=None
        if os.path.isfile(nodecachepath):
            solver=solvercore.Solver.load_nodecache(nodecachepath)
            if solver is not None and (solver.stacklist!=job["stacklist"] or solver.buttonindex!=job["buttonindex"] or solver.matchup!=job.get("matchup") or solver.seed!=seed or solver.abstraction!=job["abstraction"] or solver.actiontree!=job["actiontree"]):
                solver.close()
                raise ValueError("disk-backed checkpoint does not match this job configuration")
        if solver is None and os.path.isfile(checkpointpath):
            solver=solvercore.Solver.load_checkpoint(checkpointpath,nodecachepath)
            if solver.stacklist!=job["stacklist"] or solver.buttonindex!=job["buttonindex"] or solver.matchup!=job.get("matchup") or solver.seed!=seed or solver.abstraction!=job["abstraction"] or solver.actiontree!=job["actiontree"]:
                raise ValueError("saved checkpoint does not match this job configuration")
        elif solver is None and os.path.isfile(legacycheckpointpath):
            solver=solvercore.Solver.load_checkpoint(legacycheckpointpath,nodecachepath)
            if solver.stacklist!=job["stacklist"] or solver.buttonindex!=job["buttonindex"] or solver.matchup!=job.get("matchup") or solver.seed!=seed or solver.abstraction!=job["abstraction"] or solver.actiontree!=job["actiontree"]:
                raise ValueError("saved checkpoint does not match this job configuration")
        elif solver is None:
            solver=solvercore.Solver(job["stacklist"],job["buttonindex"],seed,job["abstraction"],job["actiontree"],nodecachepath,matchup=job.get("matchup"))
        try:
            solver.check_process_resources()
            while solver.iterationcount<job["iterationsperseed"]:
                remaining=job["iterationsperseed"]-solver.iterationcount
                iterationchunk=min(CHECKPOINTCHUNK,remaining)
                for iterationindex in range(iterationchunk):
                    if iterationindex%32==0 and cancellationchecker():
                        raise solvercore.SolverCancelledError("preflop solve cancelled")
                    solver.run_iteration()
                solver.save_nodecache_checkpoint()
                update_progress(job,seedindex,solver)
            root=root_frequency(solver)
            regret=solver.counterfactual_regret_summary()
            if cancellationchecker():
                raise solvercore.SolverCancelledError("preflop solve cancelled")
            rootlist.append(root)
            runlist.append({
                "seed":seed,
                "iterationcount":solver.iterationcount,
                "infosetcount":len(solver.nodelist),
                "rootcontextcount":root["contextcount"],
                "expectedrootcontextcount":root["expectedcontextcount"],
                "rootcontextcoverage":root["contextcoverage"],
                "rootcoveredhandclasscount":len(root["frequencymap"]),
                "rootcoveredcanonicalcombocount":sum(root["canonicalcombocoverage"].values()),
                "counterfactualregret":regret,
                "averagepolicyevaluation":None,
            })
        except solvercore.SolverCancelledError:
            update_job(jobid,{
                "state":"cancelled",
                "cancelrequested":True,
                "cancelledat":time.time(),
                "currentseedindex":seedindex,
                "currentiteration":solver.iterationcount,
                "currentinfosetcount":len(solver.nodelist),
            })
            return
        finally:
            solver.close()
        update_job(jobid,{
            "currentseedindex":seedindex+1,
            "currentiteration":0,
            "currentinfosetcount":0,
            "progresspercent":int((seedindex+1)*100/len(job["seedlist"])) if seedindex+1<len(job["seedlist"]) else 99,
        })
    comparison=compare_seed_frequency(rootlist)
    if cancellationchecker():
        update_job(jobid,{"state":"cancelled","cancelrequested":True,"cancelledat":time.time()})
        return
    if frequency_gate_passed(comparison):
        for seedindex in range(len(job["seedlist"])):
            if cancellationchecker():
                update_job(jobid,{"state":"cancelled","cancelrequested":True,"cancelledat":time.time()})
                return
            seed=job["seedlist"][seedindex]
            nodecachepath=os.path.join(jobdirectory,"seed_%s.sqlite3"%seed)
            solver=solvercore.Solver.load_nodecache(nodecachepath)
            if solver is None:
                raise ValueError("completed solver checkpoint is unavailable for EV evaluation")
            try:
                solver.check_process_resources()
                runlist[seedindex]["averagepolicyevaluation"]=solver.evaluate_average_policy(job["evaluationcount"],seed+900000,cancellationchecker)
            except solvercore.SolverCancelledError:
                update_job(jobid,{
                    "state":"cancelled",
                    "cancelrequested":True,
                    "cancelledat":time.time(),
                    "currentseedindex":seedindex,
                    "currentiteration":solver.iterationcount,
                    "currentinfosetcount":len(solver.nodelist),
                })
                return
            finally:
                solver.close()
    quality=build_quality_report(job,runlist,rootlist,comparison)
    resultseatlist=POSITIONLIST[:len(job["stacklist"])]
    if len(job["stacklist"])==2:
        resultseatlist=HEADSUPPOSITIONLIST.copy()
        if job.get("matchup") is not None:
            resultseatlist=game.matchup_details(job["matchup"])["playerpositionlist"]
    result={
        "modelname":MODELNAME,
        "modelversion":MODELVERSION,
        "solvername":SOLVERNAME,
        "solverversion":SOLVERVERSION,
        "resultschemaversion":RESULTSCHEMAVERSION,
        "abstraction":job["abstraction"],
        "actiontree":job["actiontree"],
        "tabletype":"2MAX" if len(job["stacklist"])==2 else "9MAX",
        "matchup":job.get("matchup"),
        "seatstacklist":job["stacklist"],
        "buttonindex":job["buttonindex"],
        "seatlist":resultseatlist,
        "runlist":runlist,
        "seedcomparison":comparison,
        "positionlist":combine_root_frequencies(rootlist,len(job["stacklist"]),resultseatlist),
        "quality":quality,
    }
    write_job_results(jobdirectory,result)
    lockfile=acquire_file_lock(STATELOCKPATH,True)
    try:
        currentjob=read_json(job_file_path(jobid))
        if not isinstance(currentjob,dict):
            return
        if currentjob.get("cancelrequested") is True:
            currentjob["state"]="cancelled"
            currentjob["cancelledat"]=time.time()
        else:
            currentjob["state"]="complete"
            currentjob["progresspercent"]=100
            currentjob["currentseedindex"]=len(job["seedlist"])
            currentjob["currentiteration"]=0
            currentjob["currentinfosetcount"]=0
            currentjob["verified"]=False
        currentjob["updatedat"]=time.time()
        atomic_write_json(job_file_path(jobid),currentjob)
        completeded=currentjob["state"]=="complete"
    finally:
        release_file_lock(lockfile)
    if completeded:
        save_cached_result(job["cachekey"],result)


def run_claimed_job(job):
    try:
        run_solver_job(job)
    except SolverResourceLimitError as error:
        if JobCancellationChecker(job["jobid"])():
            update_job(job["jobid"],{"state":"cancelled","cancelrequested":True,"cancelledat":time.time()})
        else:
            update_job(job["jobid"],{
                "state":"failed",
                "resourcelimited":True,
                "workererror":str(error)[:500],
            })
            print("[preflopsolver] job %s stopped by resource limit: %s"%(job["jobid"],error),flush=True)
    except Exception as error:
        if JobCancellationChecker(job["jobid"])():
            update_job(job["jobid"],{"state":"cancelled","cancelrequested":True,"cancelledat":time.time()})
        else:
            update_job(job["jobid"],{
                "state":"failed",
                "errorcode":"ERROR_request_data_type_error",
                "workererror":str(error)[:500],
            })
            print("[preflopsolver] job %s failed: %s"%(job["jobid"],error),flush=True)


def worker_loop():
    workerlock=None
    while workerlock is None:
        workerlock=acquire_file_lock(WORKERLOCKPATH,False)
        if workerlock is None:
            time.sleep(5)
    try:
        recover_running_jobs()
        while True:
            job=claim_next_job()
            if job is None:
                if queued_job_exists():
                    time.sleep(10)
                else:
                    time.sleep(2)
            else:
                run_claimed_job(job)
    finally:
        release_file_lock(workerlock)


def start_preflop_worker():
    global WORKERTHREAD,WORKERSTARTED
    with WORKERSTARTLOCK:
        if not WORKERSTARTED:
            WORKERTHREAD=threading.Thread(target=worker_loop,name="PreflopSolverWorker",daemon=True)
            WORKERTHREAD.start()
            WORKERSTARTED=True


@api_view(["POST"])
def queuepreflopsolve(request):
    try:
        data=json.loads(request.body)
        stacklist,buttonindex,iterationsperseed,abstraction,matchup=validate_job_request(data)
    except Exception:
        return errorresponse("ERROR_request_data_type_error")
    job,errortype=create_job_record(stacklist,buttonindex,iterationsperseed,abstraction,ACTIONTREE,request_hash(request),matchup)
    if errortype=="limited":
        return Response({"success":False,"data":"ERROR_too_many_requests"},status.HTTP_429_TOO_MANY_REQUESTS)
    if errortype=="queuefull":
        return Response({"success":False,"data":"ERROR_too_many_requests"},status.HTTP_429_TOO_MANY_REQUESTS)
    start_preflop_worker()
    return Response({"success":True,"data":public_job(job)},status.HTTP_202_ACCEPTED)


@api_view(["POST"])
def resumepreflopsolve(request,jobid):
    job,errortype=resume_job_record(jobid,request_hash(request))
    if errortype=="notfound":
        return errorresponse("ERROR_request_data_not_found")
    if errortype=="notresumable":
        return errorresponse("ERROR_request_data_type_error")
    if errortype=="nocheckpoint":
        return errorresponse("ERROR_request_data_type_error")
    if errortype=="limited":
        return Response({"success":False,"data":"ERROR_too_many_requests"},status.HTTP_429_TOO_MANY_REQUESTS)
    start_preflop_worker()
    return Response({"success":True,"data":public_job(job)},status.HTTP_202_ACCEPTED)


@api_view(["POST"])
def cancelpreflopsolve(request,jobid):
    job,errortype=cancel_job_record(jobid,request_hash(request))
    if errortype=="notfound":
        return errorresponse("ERROR_request_data_not_found")
    if errortype=="notcancelable":
        return errorresponse("ERROR_request_data_type_error")
    return Response({"success":True,"data":public_job(job)},status.HTTP_202_ACCEPTED)


@api_view(["GET"])
def getpreflopsolve(request,jobid):
    job=read_job(jobid)
    if job is None:
        return errorresponse("ERROR_request_data_not_found")
    output=public_job(job)
    if job["state"]=="complete":
        summary=load_job_result_summary(job)
        if summary is None:
            return errorresponse("ERROR_request_data_not_found")
        output["result"]=summary
        playerindexvalue=request.GET.get("playerindex")
        contextindexvalue=request.GET.get("contextindex")
        if playerindexvalue is not None or contextindexvalue is not None:
            if playerindexvalue is None or contextindexvalue is None or not playerindexvalue.isdecimal() or not contextindexvalue.isdecimal():
                return errorresponse("ERROR_request_data_type_error")
            playerindex=int(playerindexvalue)
            contextindex=int(contextindexvalue)
            selectedposition=None
            for position in summary["positionlist"]:
                if position["playerindex"]==playerindex:
                    selectedposition=position
            if selectedposition is None:
                return errorresponse("ERROR_request_data_not_found")
            positionresultpath=os.path.join(JOBPATH,jobid,"position_%s.json.gz"%playerindex)
            positionresult=read_gzip_json(positionresultpath)
            if positionresult is None:
                fullresult=load_full_job_result(job)
                if fullresult is None:
                    return errorresponse("ERROR_request_data_not_found")
                for position in fullresult["positionlist"]:
                    if position["playerindex"]==playerindex:
                        positionresult=position
            if not isinstance(positionresult,dict) or not isinstance(positionresult.get("contextlist"),list) or contextindex>=len(positionresult["contextlist"]):
                return errorresponse("ERROR_request_data_not_found")
            selectedcontext=positionresult["contextlist"][contextindex].copy()
            selectedcontext["playerindex"]=playerindex
            selectedcontext["position"]=selectedposition["position"]
            selectedcontext["contextindex"]=contextindex
            del output["result"]
            output["selectedcontext"]=selectedcontext
    return Response({"success":True,"data":output})
