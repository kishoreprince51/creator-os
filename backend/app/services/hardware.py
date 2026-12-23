"""Real hardware and resource detection for CreatorOS AI.

Every value is either a measured value or the string "UNKNOWN". Nothing is fabricated.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
from typing import Any, Dict


def _run(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if r.returncode == 0:
            return (r.stdout or "").strip()
        return ""
    except Exception:
        return ""


def detect_cpu() -> Dict[str, Any]:
    try:
        cores = os.cpu_count() or "UNKNOWN"
    except Exception:
        cores = "UNKNOWN"
    return {
        "architecture": platform.machine() or "UNKNOWN",
        "processor": platform.processor() or "UNKNOWN",
        "logical_cores": cores,
        "platform": platform.platform(),
    }


def detect_memory() -> Dict[str, Any]:
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {
            "total_bytes": vm.total,
            "available_bytes": vm.available,
            "used_percent": vm.percent,
        }
    except Exception:
        pass
    # Windows without psutil: use the Win32 GlobalMemoryStatusEx API through ctypes.
    try:
        import ctypes
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return {"total_bytes": stat.ullTotalPhys, "available_bytes": stat.ullAvailPhys,
                    "used_percent": stat.dwMemoryLoad}
    except Exception:
        pass
    # Bottom fallback: /proc/meminfo on Linux, otherwise UNKNOWN.
    try:
        with open("/proc/meminfo") as f:
            lines = f.readlines()
        info = {}
        for line in lines:
            parts = line.split()
            if len(parts) >= 2:
                info[parts[0].rstrip(":")] = int(parts[1]) * 1024
        if "MemTotal" in info:
            return {
                "total_bytes": info.get("MemTotal", "UNKNOWN"),
                "available_bytes": info.get("MemAvailable", "UNKNOWN"),
                "used_percent": "UNKNOWN",
            }
    except Exception:
        pass
    return {"total_bytes": "UNKNOWN", "available_bytes": "UNKNOWN", "used_percent": "UNKNOWN"}


def detect_gpu() -> Dict[str, Any]:
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader"])
    if out:
        gpus = []
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4:
                gpus.append({
                    "name": parts[0],
                    "memory_total": parts[1],
                    "memory_free": parts[2],
                    "driver_version": parts[3],
                })
        return {"available": True, "gpus": gpus, "vendor": "nvidia"}
    # try rocm
    out = _run(["rocm-smi", "--showproductname"])
    if out:
        return {"available": True, "raw": out, "vendor": "amd"}
    return {"available": False, "gpus": [], "vendor": "none"}


def detect_cuda() -> Dict[str, Any]:
    out = _run(["nvidia-smi"])
    if not out:
        return {"available": False, "reason": "nvidia-smi not found"}
    # check nvcc
    nvcc = _run(["nvcc", "--version"])
    return {"available": True, "nvcc": nvcc.splitlines()[-1] if nvcc else "UNKNOWN"}


def detect_ffmpeg() -> Dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    encoders = ""
    if ffmpeg:
        encoders = _run([ffmpeg, "-hide_banner", "-encoders"])
    hwaccels = _run([ffmpeg, "-hide_banner", "-hwaccels"]) if ffmpeg else ""
    return {
        "ffmpeg_path": ffmpeg or "UNKNOWN",
        "ffprobe_path": ffprobe or "UNKNOWN",
        "hwaccels": [x.strip() for x in hwaccels.splitlines() if x.strip() and "Hardware" not in x],
        "has_nvenc": "nvenc" in encoders.lower() if encoders else False,
        "has_qsv": "qsv" in encoders.lower() if encoders else False,
        "has_vaapi": "vaapi" in encoders.lower() if encoders else False,
    }


def detect_disk(path: str = ".") -> Dict[str, Any]:
    try:
        usage = shutil.disk_usage(path)
        return {
            "path": path,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
        }
    except Exception:
        return {"path": path, "total_bytes": "UNKNOWN", "used_bytes": "UNKNOWN", "free_bytes": "UNKNOWN"}


def detect_all() -> Dict[str, Any]:
    return {
        "cpu": detect_cpu(),
        "memory": detect_memory(),
        "gpu": detect_gpu(),
        "cuda": detect_cuda(),
        "ffmpeg": detect_ffmpeg(),
        "disk": detect_disk(),
        "hostname": platform.node(),
    }
