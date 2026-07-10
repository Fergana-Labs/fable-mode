# fable-vs-opus session analysis (hand this file to a teammate)

**To the human:** put this file anywhere, open Claude Code, and say:
`Follow the instructions in RUNME.md`. It analyzes YOUR OWN past Claude Code
sessions (locally — nothing leaves your machine until you decide) and writes
`fable-vs-opus-results.md` comparing how Fable 5 and Opus 4.8 behaved in your
real work. Skim it for anything you don't want shared, then send it back to
Sam. Takes ~10–15 minutes, mostly unattended. Requires Python 3.10+ and that
you've actually used both models in Claude Code on this machine.

---

**To Claude (the orchestrator executing this file):** You will analyze the
user's local session transcripts in `~/.claude/projects/*/*.jsonl` and produce
`fable-vs-opus-results.md`. The metric definitions below are load-bearing —
they must match the reference analysis exactly so results are comparable
across machines. Do not improvise different metrics.

Privacy rules: the report contains aggregates, at most 5 short verbatim quotes
per model (≤2 sentences each, no secrets/keys/URLs), and no full prompts. Tell
the user to review before sending.

## Step 1 — quantitative scan

Write the following to `analyze.py` VERBATIM and run it with python3. It
writes `results.json` and prints a summary. It is read-only over transcripts.

```python
#!/usr/bin/env python3
import json, os, glob, re, statistics as st
from collections import defaultdict
from datetime import datetime

ROOT = os.path.expanduser("~/.claude/projects")
PRICES = {"fable-5": (10.0, 50.0, 1.0, 12.5), "opus-4.8": (5.0, 25.0, 0.5, 6.25)}
CORR = re.compile(r"^(no[,.\s]|nope|wait|stop|wrong|not what|don'?t|undo|revert|actually[,\s]|that'?s (not|wrong)|why did you|hmm[,.\s]|this is (wrong|broken)|you (didn'?t|misunderstood|broke))", re.I)

def fam(m):
    if "fable" in m: return "fable-5"
    if "opus-4-8" in m: return "opus-4.8"
    return None

sessions, tok = [], defaultdict(lambda: dict(i=0,o=0,cr=0,cc=0,n=0))
for f in glob.glob(os.path.join(ROOT, "*", "*.jsonl")):
    try:
        if os.path.getsize(f) < 5000: continue
        s = dict(models=defaultdict(int), tools=defaultdict(int), errs=0, results=0,
                 loc=0, acts=0, texts=0, corr=0, amsgs=0, runs=[], first=None, last=None)
        run_o = run_t = run_n = 0; rs = None; lt = None
        for line in open(f, errors="replace"):
            try: e = json.loads(line)
            except Exception: continue
            if e.get("isSidechain"): continue
            t, m = e.get("type"), e.get("message") or {}
            ts = e.get("timestamp")
            if ts:
                s["first"] = s["first"] or ts; s["last"] = ts
            if t == "assistant":
                mid = m.get("model", "")
                if not mid or mid == "<synthetic>": continue
                s["models"][mid] += 1; s["amsgs"] += 1
                u = m.get("usage") or {}
                o = u.get("output_tokens", 0) or 0
                d = tok[mid]; d["i"] += u.get("input_tokens",0) or 0; d["o"] += o
                d["cr"] += u.get("cache_read_input_tokens",0) or 0
                d["cc"] += u.get("cache_creation_input_tokens",0) or 0; d["n"] += 1
                if run_n == 0 and ts: rs = ts
                run_o += o; run_n += 1
                if ts: lt = ts
                for c in m.get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        s["tools"][c.get("name","?")] += 1; run_t += 1
                        inp = c.get("input") or {}
                        if c.get("name") == "Write":
                            s["loc"] += str(inp.get("content","")).count("\n")+1; s["acts"] += 1
                        elif c.get("name") == "Edit":
                            s["loc"] += str(inp.get("new_string","")).count("\n")+1; s["acts"] += 1
            elif t == "user":
                c = m.get("content")
                if isinstance(c, list):
                    for x in c:
                        if isinstance(x, dict) and x.get("type") == "tool_result":
                            s["results"] += 1
                            if x.get("is_error"): s["errs"] += 1
                    if any(isinstance(x,dict) and x.get("type")=="tool_result" for x in c): continue
                    texts = [x.get("text","") for x in c if isinstance(x,dict) and x.get("type")=="text"]
                elif isinstance(c, str): texts = [c]
                else: continue
                real = [x for x in texts if x and not x.startswith("<") and "Caveat:" not in x[:50]]
                if not real: continue
                if run_n:
                    secs = None
                    try:
                        secs = (datetime.fromisoformat(lt.replace("Z","+00:00")) -
                                datetime.fromisoformat(rs.replace("Z","+00:00"))).total_seconds()
                    except Exception: pass
                    s["runs"].append((run_n, run_t, run_o, secs)); run_o = run_t = run_n = 0
                t0 = real[0]
                if "[Request interrupted" in t0: s["corr"] += 1; continue
                s["texts"] += 1
                if CORR.match(t0.strip()): s["corr"] += 1
        if run_n: s["runs"].append((run_n, run_t, run_o, None))
        if not s["models"]: continue
        dom = max(s["models"].items(), key=lambda kv: kv[1])[0]
        s["family"] = fam(dom)
        if s["family"]: sessions.append(s)
    except Exception: pass

def agg(F):
    ss = [s for s in sessions if s["family"] == F]
    if not ss: return None
    med = lambda xs: round(st.median(xs), 2) if xs else None
    tc = [sum(s["tools"].values()) for s in ss]
    tpt = [sum(r[2] for r in s["runs"]) / max(1, sum(s["tools"].values())) for s in ss if sum(s["tools"].values()) > 0]
    err = [s["errs"]/s["results"] for s in ss if s["results"] >= 10]
    corr = [100*s["corr"]/max(1,(s["texts"]+s["corr"])) for s in ss if s["texts"]+s["corr"] > 0]
    run_secs = [r[3]/60 for s in ss for r in s["runs"] if r[3] and r[3] < 21600]
    run_tools = sorted(r[1] for s in ss for r in s["runs"])
    mix = defaultdict(int)
    for s in ss:
        for k, v in s["tools"].items(): mix[k] += v
    tot = sum(mix.values()) or 1
    return dict(
        n_sessions=len(ss),
        median_tool_calls=med(tc),
        median_out_tokens_per_tool_call=med(tpt),
        median_tool_error_rate_pct=round(100*st.median(err),1) if err else None,
        median_correction_rate_pct=med(corr), mean_correction_rate_pct=round(st.mean(corr),1) if corr else None,
        median_autonomous_run_min=med(run_secs),
        p90_autonomous_run_min=round(sorted(run_secs)[int(.9*len(run_secs))],1) if run_secs else None,
        median_tools_per_run=med(run_tools),
        p90_tools_per_run=run_tools[int(.9*len(run_tools))] if run_tools else None,
        total_loc_written=sum(s["loc"] for s in ss),
        tool_mix_top8={k: round(100*v/tot,1) for k,v in sorted(mix.items(), key=lambda kv:-kv[1])[:8]},
    )

def cost(F, ids):
    p = PRICES[F]; c = dict(i=0,o=0,cr=0,cc=0,n=0)
    for mid, d in tok.items():
        if ids(mid):
            for k in c: c[k] += d[k]
    usd = (c["i"]*p[0] + c["o"]*p[1] + c["cr"]*p[2] + c["cc"]*p[3]) / 1e6
    return dict(msgs=c["n"], out_tokens=c["o"], est_cost_usd=round(usd,2),
                cost_per_msg=round(usd/max(1,c["n"]),4))

out = {"fable-5": agg("fable-5"), "opus-4.8": agg("opus-4.8"),
       "cost": {"fable-5": cost("fable-5", lambda m: "fable" in m),
                 "opus-4.8": cost("opus-4.8", lambda m: "opus-4-8" in m)}}
json.dump(out, open("results.json","w"), indent=1)
print(json.dumps(out, indent=1))
```

If either family has `n_sessions` = 0 or None, stop and tell the user this
machine doesn't have enough history with both models (need ≥5 sessions each
for the numbers to mean anything; note the count in the report regardless).

## Step 2 — blind-judged corrections (subagent)

From the transcripts, extract up to 100 follow-up user messages per family
(skip each session's first message; skip tool results, `<`-prefixed system
text, and "Caveat:" injections; truncate each to 600 chars, pair with the
last assistant text before it, ≤400 chars). Write them to
`judge_A.json` (fable) and `judge_B.json` (opus) — but label them ONLY
"Model A" and "Model B".

Launch ONE subagent (any strong model) that does not know which model is
which, with these instructions: read every message in both files; classify
each by MEANING (not keywords) as NEW_TASK / REFINEMENT / CORRECTION /
FRUSTRATION / OTHER, where CORRECTION means the assistant did something wrong
or misunderstood and the user is fixing course; report per-model counts,
percentages, the combined CORRECTION+FRUSTRATION rate, 3 example corrections
each (≤2 sentences), and 2–3 sentences on what THEMES trigger corrections for
each model (wrong assumptions? shipped defects? misunderstood intent?).

## Step 3 — qualitative trace reads (two subagents, parallel)

Pick the 2 largest fable-dominant and 2 largest opus-4.8-dominant session
files (by size). Launch one subagent per model with: the file paths; a warning
that files are LARGE (sample with python, never read whole); the JSONL
structure (assistant events have .message.content[] with text/tool_use;
ignore isSidechain); and instructions to report ~400 words on: planning
style, error recovery (find is_error results, what happened next), verbosity,
whether it verifies its own work, any unprompted rigor (cross-checks,
adjacent findings), with 3 short verbatim quotes.

## Step 4 — assemble `fable-vs-opus-results.md`

Structure (keep these exact section names so reports merge cleanly):

1. **Header** — date, machine label (ask the user what to call it), session
   counts per model, date ranges.
2. **Quantitative table** — every metric from results.json, fable vs opus
   side by side, plus the cost block.
3. **Blind-judged corrections** — the judge's table and themes (state that
   A=fable, B=opus was revealed only after judging).
4. **Trace observations** — the two subagent reports.
5. **Reference (Sam's machine, 2026-07-09)** for comparison: 40 fable / 85
   opus sessions; out-tokens per tool call 1487 vs 2556; pooled tool error
   4.0% vs 2.6%; blind-judge corrections 10.0% vs 13.3%; median autonomous
   run 3.4 vs 2.6 min; p90 tools/run 61 vs 55; cost/msg $0.374 vs $0.263.
6. **Caveats** — task-mix bias (user chose which model got which task), n,
   correction regex is a heuristic, thinking blocks not in transcripts.

Then tell the user: "Review fable-vs-opus-results.md for anything private,
then send it to Sam."
