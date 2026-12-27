"""Does Ollama keep a saved prompt when the Mac runs short of memory? macOS and Ollama's MLX runner only.

    python3 scripts/ollama_memory_test.py                # safe: normal memory only
    python3 scripts/ollama_memory_test.py --fill-memory  # also takes memory for a few seconds at a time

Each trial starts a chat of about 960 tokens, optionally takes memory, continues the chat, and reads how many prompt tokens
Ollama reused. --fill-memory puts real pressure on the whole Mac: save your work and stop Docker first. It takes at most
2 GB, leaves at least 1.3 GB available, and stops if swap grows, memory pressure is critical, or disk space is low.
"""
import argparse
import csv
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid

URL = "http://127.0.0.1:11434"
LOG = os.path.expanduser("~/.ollama/logs/server.log")
FLOOR_MB, MOST_MB, SWAP_MB, DISK_GB = 1300, 2000, 1000, 15
HOLD = "import os,sys,time; b=[os.urandom(50<<20) for _ in range(int(sys.argv[1])//50)]; print('ready',flush=True); time.sleep(12)"


def output(*command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def available_mb(text=None):
    """Free, purgeable and file-backed memory: what macOS can hand out without swapping."""
    text = text or output("vm_stat")
    page = int(re.search(r"page size of (\d+)", text)[1])
    return sum(int(re.search(rf"{name}:\s+(\d+)", text)[1]) for name in ("Pages free", "Pages purgeable", "File-backed pages")) * page // 2**20


def swap_mb(text=None):
    return float(re.search(r"used = ([\d.]+)M", text or output("sysctl", "-n", "vm.swapusage"))[1])


def unsafe(swap, start_swap, level, disk_gb):
    """Why it is not safe to take memory now, or an empty string."""
    if level >= 4:
        return "memory pressure is critical"
    if swap > SWAP_MB:
        return f"{swap:.0f} MB of swap is already in use"
    if swap - start_swap > 300:
        return "swap is growing"
    return f"only {disk_gb:.0f} GB of disk is free" if disk_gb < DISK_GB else ""


def amount(available):
    """How much memory to take, in MB."""
    return max(0, min(MOST_MB, available - FLOOR_MB))


def chat(model, messages):
    body = {"model": model, "messages": messages, "stream": False, "think": False, "options": {"num_predict": 8}}
    start = time.time()
    request = urllib.request.Request(URL + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=60))["message"], time.time() - start


def reused():
    time.sleep(0.2)
    with open(LOG, errors="replace") as f:
        lines = re.findall(r'"cache (?:hit|miss)" total=(\d+) matched=\d+ cached=(\d+)', f.read())
    if not lines:
        sys.exit("Ollama's log has no cache lines. This test needs a model that runs on MLX.")
    return map(int, lines[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fill-memory", action="store_true")
    parser.add_argument("--trials", type=int, default=10, help="low-memory trials (default 10)")
    parser.add_argument("--normal", type=int, default=4, help="normal trials (default 4)")
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument("--save", help="write the results to this CSV file")
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("This test only runs on macOS.")
    version = json.load(urllib.request.urlopen(URL + "/api/version", timeout=5))["version"]
    order = ["normal"] * args.normal + ["low"] * (args.trials if args.fill_memory else 0)
    random.Random(21).shuffle(order)
    start_swap, rows = swap_mb(), []
    chat(args.model, [{"role": "user", "content": "hi"}])
    for number, condition in enumerate(order, 1):
        reason = unsafe(swap_mb(), start_swap, int(output("sysctl", "-n", "kern.memorystatus_vm_pressure_level")), shutil.disk_usage("/").free / 1e9)
        if reason and condition == "low":
            print(f"Stopped: {reason}.")
            break
        messages = [{"role": "system", "content": f"{uuid.uuid4()} " + "The quick brown fox jumps over the lazy dog. " * 90}, {"role": "user", "content": "Say ok"}]
        reply, _ = chat(args.model, messages)
        taken, holder = amount(available_mb()) if condition == "low" else 0, None
        try:
            if taken:
                holder = subprocess.Popen([sys.executable, "-c", HOLD, str(taken)], stdout=subprocess.PIPE, text=True)
                holder.stdout.readline()
            else:
                time.sleep(1.5)
            left = available_mb()
            _, seconds = chat(args.model, [*messages, reply, {"role": "user", "content": "Say yes"}])
        finally:
            if holder:
                holder.kill()
                holder.wait()
        total, kept = reused()
        lost = kept < total / 2
        rows.append([version, number, condition, taken, left, total, kept, round(seconds, 1), int(lost)])
        print(f"{condition:7} took {taken:>5} MB, {left:>5} MB available -> reused {kept:>4} of {total} tokens in {seconds:.1f} s{'  LOST' if lost else ''}", flush=True)
    for condition in ("normal", "low"):
        mine = [r[-1] for r in rows if r[2] == condition]
        if mine:
            print(f"Ollama {version}, {condition} memory: prompt lost {sum(mine)} of {len(mine)}")
    if args.save:
        with open(args.save, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow("ollama,order,condition,memory_taken_mb,available_mb,prompt_tokens,reused_tokens,seconds,lost".split(","))
            w.writerows(rows)


if __name__ == "__main__":
    main()
