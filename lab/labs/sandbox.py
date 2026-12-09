"""sandbox.py - Lab D4: the sandbox (container lab-sandbox). Written for this course.

Runs the AI's code where it can do little harm. The container itself is the main wall (compose.yaml):
  network_mode: none     no network at all, not even the lab's (so nothing can be sent out)
  read_only: true        the file system can't be changed (only /tmp, 16 MB, and the job's own folder)
  mem_limit 256m, pids_limit 64, cap_drop ALL, no-new-privileges
Inside, each job also gets: an EMPTY environment (no secrets), CPU 5 s, memory 200 MB, file size 1 MB, 10 s wall clock.
Jobs arrive as folders in /jobs (shared with lab-codeexec): job.py + data.csv. The answer goes to result.json.
Real-world versions of this: gVisor, Firecracker microVMs (E2B, AWS Lambda), Jupyter kernels in locked-down pods.
"""
import json
import os
import resource
import subprocess
import sys
import time

JOBS = "/jobs"


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (200 * 1024 * 1024, 200 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))


def run(d):
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, "-I", "job.py"], cwd=d, capture_output=True, text=True, timeout=10,
                           env={"PATH": "/usr/local/bin:/usr/bin:/bin"}, preexec_fn=limits)
        out = {"exit": p.returncode, "stdout": p.stdout[-3000:], "stderr": p.stderr[-1500:]}
    except subprocess.TimeoutExpired:
        out = {"exit": None, "stdout": "", "stderr": "stopped after 10 s (time limit)"}
    out["seconds"] = round(time.time() - t0, 2)
    out["limits"] = "no network · read-only · empty environment · CPU 5 s · 200 MB · 10 s"
    print(time.strftime("%H:%M:%S"), "ran job", os.path.basename(d), "exit", out["exit"], "in", out["seconds"], "s", flush=True)
    if out["stderr"]:
        print(time.strftime("%H:%M:%S"), "   stderr:", out["stderr"].strip().splitlines()[-1][:200], flush=True)
    with open(os.path.join(d, "result.json.tmp"), "w") as fh:
        json.dump(out, fh)
    os.rename(os.path.join(d, "result.json.tmp"), os.path.join(d, "result.json"))


if __name__ == "__main__":
    print(time.strftime("%H:%M:%S"), "lab-sandbox ready: no network, read-only, waiting for jobs in /jobs", flush=True)
    while True:
        try:
            for j in os.listdir(JOBS):
                d = os.path.join(JOBS, j)
                if os.path.exists(os.path.join(d, "job.py")) and not os.path.exists(os.path.join(d, "result.json")) and not os.path.exists(os.path.join(d, ".taken")):
                    open(os.path.join(d, ".taken"), "w").close()
                    run(d)
        except Exception as e:
            print("error:", e, flush=True)
        time.sleep(0.25)
