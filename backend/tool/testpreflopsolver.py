"""驗證翻前 worker 在三種子頻率 gate 前後的 EV 工作排程。"""
import json
import os
import sys
import tempfile
import types

from pathlib import Path

from django.conf import settings


if not settings.configured:
    settings.configure(SECRET_KEY="isolated-preflop-test",REST_FRAMEWORK={})


ROOT=Path(__file__).resolve().parents[2]
BACKENDROOT=ROOT/"backend"
if str(BACKENDROOT) not in sys.path:
    sys.path.insert(0,str(BACKENDROOT))

from api import preflopsolver as worker


class FakeCancelledError(Exception):
    pass


class FakeSolver(object):
    evaluationcount=0
    loadcount=0

    def __init__(self,*args,**kwargs):
        self.iterationcount=0
        self.nodelist={}

    @classmethod
    def load_nodecache(cls,path):
        cls.loadcount=cls.loadcount+1
        return cls()

    def check_process_resources(self):
        return None

    def run_iteration(self):
        self.iterationcount=self.iterationcount+1

    def save_nodecache_checkpoint(self):
        return None

    def counterfactual_regret_summary(self):
        return {}

    def evaluate_average_policy(self,*args):
        type(self).evaluationcount=type(self).evaluationcount+1
        return {
            "evaluationmethod":"169-class-stratified-v1",
            "coveredhandclasscount":169,
            "fullycovered":True,
            "strategycoverage":1.0,
            "completedhandcount":5070,
            "requestedhandcount":5070,
            "minimumstratumsamplecount":30,
            "requiredstratumsamplecount":30,
            "precisioncomplete":True,
            "ev95halfwidthbb":[0.01,0.01],
        }

    def close(self):
        return None


class FakeCore(object):
    Solver=FakeSolver
    SolverCancelledError=FakeCancelledError


class FakeGame(object):
    pass


def makepilotmodule(comparison):
    pilotmodule=types.ModuleType("gtoprefloppilot")

    def compare_seed_frequency(rootlist):
        return comparison

    def root_frequency(solver):
        return {
            "contextcount":0,
            "expectedcontextcount":0,
            "contextcoverage":[],
            "frequencymap":{},
            "decisionfrequencymap":{},
            "decisioncontextlist":[],
            "canonicalcombocoverage":{},
        }

    pilotmodule.compare_seed_frequency=compare_seed_frequency
    pilotmodule.root_frequency=root_frequency
    return pilotmodule


def run_case(jobid,comparison,capturedresultmap):
    job={
        "jobid":jobid,
        "stacklist":[100.0,100.0],
        "buttonindex":0,
        "matchup":None,
        "seedlist":[1,2,3],
        "iterationsperseed":1,
        "abstraction":"coarse",
        "actiontree":"initial",
        "evaluationcount":5070,
        "cachekey":"smoke",
        "state":"running",
        "cancelrequested":False,
        "progresspercent":0,
    }
    worker.atomic_write_json(worker.job_file_path(jobid),job)
    sys.modules["gtoprefloppilot"]=makepilotmodule(comparison)
    worker.run_solver_job(job)
    result=capturedresultmap.get(jobid)
    if not isinstance(result,dict):
        raise AssertionError("the fake worker did not produce a result")
    finaljob=worker.read_job(jobid)
    if not isinstance(finaljob,dict) or finaljob.get("state")!="complete":
        raise AssertionError("the fake worker did not complete its job")
    return result


def resource_gate_selftest():
    originalmap={
        "JOBPATH":worker.JOBPATH,
        "STATELOCKPATH":worker.STATELOCKPATH,
        "psutil":worker.psutil,
        "available_commit_memory":worker.available_commit_memory,
        "process_private_memory":worker.process_private_memory,
        "disk_usage":worker.shutil.disk_usage,
    }
    class FakeResourceProcess(object):
        def memory_info(self):
            return types.SimpleNamespace(rss=1024)

    class FakeResourcePsutil(object):
        def Process(self,processid):
            return FakeResourceProcess()

        def virtual_memory(self):
            return types.SimpleNamespace(available=worker.MINAVAILABLEMEMORYBYTES+1)

    def resource_private_memory(process):
        return 1024

    def resource_disk_usage(path):
        return types.SimpleNamespace(free=worker.MINAVAILABLEDISKBYTES+1)

    def low_available_commit_memory():
        return worker.MINAVAILABLECOMMITBYTES-1,worker.MINAVAILABLECOMMITBYTES*2

    def sufficient_available_commit_memory():
        return worker.MINAVAILABLECOMMITBYTES+1,worker.MINAVAILABLECOMMITBYTES*2

    try:
        with tempfile.TemporaryDirectory() as directory:
            worker.JOBPATH=os.path.join(directory,"job")
            worker.STATELOCKPATH=os.path.join(directory,"state.lock")
            os.makedirs(worker.JOBPATH,exist_ok=True)
            worker.psutil=FakeResourcePsutil()
            worker.process_private_memory=resource_private_memory
            worker.shutil.disk_usage=resource_disk_usage
            worker.available_commit_memory=low_available_commit_memory
            if worker.worker_resources_available():
                raise AssertionError("low available commit memory must block solver work")
            worker.available_commit_memory=sufficient_available_commit_memory
            if not worker.worker_resources_available():
                raise AssertionError("solver resource gate rejected a fully available test host")
            worker.available_commit_memory=low_available_commit_memory
            jobid="c"*32
            queuedjob={"jobid":jobid,"state":"queued","createdat":1.0}
            worker.atomic_write_json(worker.job_file_path(jobid),queuedjob)
            claimedjob=worker.claim_next_job()
            waitingjob=worker.read_job(jobid)
            if claimedjob is not None or waitingjob.get("state")!="queued" or waitingjob.get("resourcewait") is not True or "workerpid" in waitingjob:
                raise AssertionError("resource-limited work must remain queued without a worker process")
    finally:
        worker.JOBPATH=originalmap["JOBPATH"]
        worker.STATELOCKPATH=originalmap["STATELOCKPATH"]
        worker.psutil=originalmap["psutil"]
        worker.available_commit_memory=originalmap["available_commit_memory"]
        worker.process_private_memory=originalmap["process_private_memory"]
        worker.shutil.disk_usage=originalmap["disk_usage"]


def run_test():
    originalmap={
        "STOREPATH":worker.STOREPATH,
        "JOBPATH":worker.JOBPATH,
        "CACHEPATH":worker.CACHEPATH,
        "STATELOCKPATH":worker.STATELOCKPATH,
        "get_game_core":worker.get_game_core,
        "get_solver_core":worker.get_solver_core,
        "combine_root_frequencies":worker.combine_root_frequencies,
        "write_job_results":worker.write_job_results,
        "save_cached_result":worker.save_cached_result,
    }
    previouspilotmodule=sys.modules.get("gtoprefloppilot")
    try:
        resource_gate_selftest()
        with tempfile.TemporaryDirectory() as directory:
            worker.STOREPATH=os.path.join(directory,"store")
            worker.JOBPATH=os.path.join(worker.STOREPATH,"job")
            worker.CACHEPATH=os.path.join(worker.STOREPATH,"cache")
            worker.STATELOCKPATH=os.path.join(worker.STOREPATH,"state.lock")
            os.makedirs(worker.JOBPATH,exist_ok=True)
            capturedresultmap={}

            def get_game_core():
                return FakeGame()

            def get_solver_core():
                return FakeCore

            def combine_root_frequencies(rootlist,playercount,resultseatlist):
                return []

            def write_job_results(jobdirectory,result):
                capturedresultmap[os.path.basename(jobdirectory)]=result

            def save_cached_result(cachekey,result):
                return None

            worker.get_game_core=get_game_core
            worker.get_solver_core=get_solver_core
            worker.combine_root_frequencies=combine_root_frequencies
            worker.write_job_results=write_job_results
            worker.save_cached_result=save_cached_result

            failedcomparison={
                "allrequiredhandcontextscovered":False,
                "allrequiredrficovered":False,
                "allshareddecisioncontextscovered":False,
                "commonhandcontextcoverage":0.0,
                "maxcommonhandactiondiff":1.0,
            }
            FakeSolver.evaluationcount=0
            FakeSolver.loadcount=0
            failedresult=run_case("a"*32,failedcomparison,capturedresultmap)
            if FakeSolver.evaluationcount!=0 or FakeSolver.loadcount!=0:
                raise AssertionError("an unstable frequency gate must skip all EV work")
            if any(run["averagepolicyevaluation"] is not None for run in failedresult["runlist"]):
                raise AssertionError("a skipped EV evaluation must stay empty in every seed result")
            if failedresult["quality"]["frequencygate"]["passed"] is not False:
                raise AssertionError("an unstable frequency gate must remain failed")

            passedcomparison={
                "allrequiredhandcontextscovered":True,
                "allrequiredrficovered":True,
                "allshareddecisioncontextscovered":True,
                "commonhandcontextcoverage":1.0,
                "maxcommonhandactiondiff":0.0,
            }
            FakeSolver.evaluationcount=0
            FakeSolver.loadcount=0
            passedresult=run_case("b"*32,passedcomparison,capturedresultmap)
            if FakeSolver.evaluationcount!=3 or FakeSolver.loadcount!=3:
                raise AssertionError("a passed frequency gate must evaluate all three seeds")
            if any(run["averagepolicyevaluation"].get("fullycovered") is not True for run in passedresult["runlist"]):
                raise AssertionError("the passed frequency gate lost a seed EV result")
    finally:
        for name,value in originalmap.items():
            setattr(worker,name,value)
        if previouspilotmodule is None:
            sys.modules.pop("gtoprefloppilot",None)
        else:
            sys.modules["gtoprefloppilot"]=previouspilotmodule


if __name__=="__main__":
    run_test()
    print("preflop worker frequency-first EV selftest passed")
