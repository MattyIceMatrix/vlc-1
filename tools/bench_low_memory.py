#!/usr/bin/env python3
"""--low-memory benchmark (1.4.20-draft, flood-audit finding C-1): checker peak memory, default reader vs --low-memory (and, from 1.4.21-draft, --bounded-memory).
Builds a valid N-record L4 log with vlc-1's own examples/make_examples.py, grades
it once per reader (each in its own process) and prints wall time and peak RSS.

    python3 tools/bench_low_memory.py [N]      # default N = 200000

Blast radius: a self-created temp dir, removed on exit."""
import os, resource, shutil, subprocess, sys, tempfile, time, json
repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
n = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
sys.path.insert(0, os.path.join(repo, "examples"))
import make_examples as m
tmp = tempfile.mkdtemp(prefix="c1-mem-")
try:
    g = m.Log(root=m.sha(m.POLICY))
    g.add({"class": "EPOCH_START", "producer": "c1-bench", "policy_digest": m.POLICY}, first=True)
    for c in m.calls(n, seed=14):
        g.add(c)
    g.add({"class": "END", "records": n, "lost_total": 0}, head_field="head")
    log = os.path.join(tmp, "log.jsonl")
    open(log, "w").write("\n".join(g.lines) + "\n")
    print(f"log: {n + 2} records, {os.path.getsize(log)} bytes; checker {subprocess.run(['git','-C',repo,'rev-parse','--short','HEAD'],capture_output=True,text=True).stdout.strip()}")
    for extra in ([], ["--low-memory"], ["--bounded-memory"]):
        code = ("import resource,subprocess,sys,time;t=time.time();"
                "r=subprocess.run(sys.argv[1:],capture_output=True,text=True);"
                "print(r.returncode,round(time.time()-t,1),resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss//1024,r.stdout)")
        out = subprocess.run([sys.executable, "-c", code, sys.executable, "-I", os.path.join(repo, "conformance.py"),
                              "--log", log, "--adapter", os.path.join(repo, "adapters", "generic-appjsonl-policy.json"),
                              "--json", *extra], capture_output=True, text=True).stdout
        rc, secs, mb, rest = out.split(" ", 3)
        rep = json.loads(rest)
        print(f"{' '.join(extra) or 'default':<16} exit {rc}  {secs} s  {mb} MB peak RSS  "
              f"structural L{rep['structural_level']} attested L{rep['attested_level']}  {int(mb) * 1024 * 1024 // (n + 2)} B/record")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
