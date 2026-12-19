# -*- coding: utf-8 -*-
"""翻前 solver 的輕量版本與資源設定，供 API worker 延後載入求解核心。"""
import ctypes
import os

try:
    import psutil
except ImportError:
    psutil=None


SOLVERNAME="external-sampling-mccfr-plus-action-baseline-importance-corrected-rfi-conditioned-average-cyclic-combo-stratified-perfect-recall"
SOLVERVERSION=31
MODELNAME="preflop-multistreet-cfr"
MODELVERSION=10
PILOTSEEDS=[20261010,20261011,20261012]
MAXACTIONFREQDIFF=0.02
MAXUNILATERALDEVIATIONBB=0.05
MAXEV95HALFWIDTHBB=0.02
MAXTREEEVDIFFBB=0.02
MAXSOLVERRSSBYTES=512*1024*1024
MAXSOLVERPRIVATEBYTES=768*1024*1024
MINAVAILABLEMEMORYBYTES=12*1024*1024*1024
MINAVAILABLECOMMITBYTES=16*1024*1024*1024
MINAVAILABLEDISKBYTES=10*1024*1024*1024
MAXSOLVERCPUFRACTION=0.02


class SolverResourceLimitError(RuntimeError):
    pass


def available_commit_memory():
    if os.name=="nt":
        class memorystatusex(ctypes.Structure):
            _fields_=[
                ("dwlength",ctypes.c_ulong),
                ("dwmemoryload",ctypes.c_ulong),
                ("ulltotalphys",ctypes.c_ulonglong),
                ("ullavailphys",ctypes.c_ulonglong),
                ("ulltotalpagefile",ctypes.c_ulonglong),
                ("ullavailpagefile",ctypes.c_ulonglong),
                ("ulltotalvirtual",ctypes.c_ulonglong),
                ("ullavailvirtual",ctypes.c_ulonglong),
                ("ullavailextendedvirtual",ctypes.c_ulonglong),
            ]

        status=memorystatusex()
        status.dwlength=ctypes.sizeof(status)
        succeeded=ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        if succeeded==0:
            raise SolverResourceLimitError("Windows could not report available commit memory")
        return status.ullavailpagefile,status.ulltotalpagefile
    if psutil is None:
        raise SolverResourceLimitError("psutil is required to report available commit memory")
    memory=psutil.virtual_memory()
    swap=psutil.swap_memory()
    return memory.available+swap.free,memory.total+swap.total


def process_private_memory(process):
    privatebytes=None
    try:
        memoryinfo=process.memory_info()
        privatebytes=getattr(memoryinfo,"private",None)
        if privatebytes is None:
            privatebytes=getattr(process.memory_full_info(),"uss",None)
    except Exception:
        privatebytes=None
    if isinstance(privatebytes,bool) or not isinstance(privatebytes,int) or privatebytes<0:
        privatebytes=None
    return privatebytes
