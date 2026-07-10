#!/usr/bin/env python3
"""fable-bench grader. Auto-grades exp3 (ARC) and exp5 (vision) for every
arena label found; prints rubrics beside any REPORT.md for exp1/2/4.
Writes results.md.
"""
import json, os, glob

HERE = os.path.dirname(os.path.abspath(__file__))
K = lambda *p: os.path.join(HERE, "keys", *p)
A = lambda *p: os.path.join(HERE, "arenas", *p)
lines = ["# fable-bench results\n"]

def emit(s=""):
    print(s); lines.append(s)

def grade_exp3():
    key_path = K("exp3_answers.json")
    if not os.path.exists(key_path): return
    answers = json.load(open(key_path))
    labels = sorted(os.listdir(A("exp3"))) if os.path.exists(A("exp3")) else []
    if not labels: return
    emit("\n## exp3 — ARC-AGI-2 (exact grid match)\n")
    emit("| condition | score | detail |")
    emit("|---|---|---|")
    for label in labels:
        pred_path = A("exp3", label, "predictions.json")
        if not os.path.exists(pred_path):
            emit(f"| {label} | not run | predictions.json missing |"); continue
        preds = json.load(open(pred_path))
        total = correct = 0; detail = []
        for tid, ans_list in sorted(answers.items()):
            p_list = preds.get(tid, [])
            for i, ans in enumerate(ans_list):
                total += 1
                ok = i < len(p_list) and p_list[i] == ans
                correct += ok
                if not ok:
                    cells = ""
                    if i < len(p_list):
                        p = p_list[i]
                        if len(p) == len(ans) and all(len(r) == len(a) for r, a in zip(p, ans)):
                            n = sum(1 for r in range(len(ans)) for c in range(len(ans[0]))
                                    if p[r][c] == ans[r][c])
                            cells = f" ({n}/{len(ans)*len(ans[0])} cells)"
                    detail.append(f"{tid}[{i}]✗{cells}")
        emit(f"| {label} | **{correct}/{total}** | {'; '.join(detail) or 'all correct'} |")

def grade_exp5():
    key_path = K("exp5_truth.json")
    if not os.path.exists(key_path): return
    truth = json.load(open(key_path))
    labels = sorted(os.listdir(A("exp5"))) if os.path.exists(A("exp5")) else []
    if not labels: return
    emit("\n## exp5 — degraded-chart extraction (52 values, exact to 1 decimal)\n")
    emit("| condition | score | wrong values |")
    emit("|---|---|---|")
    for label in labels:
        p_path = A("exp5", label, "extraction.json")
        if not os.path.exists(p_path):
            emit(f"| {label} | not run | extraction.json missing |"); continue
        p = json.load(open(p_path))
        total = correct = 0; wrongs = []
        for cat, tv in truth["chart1_bars"].items():
            total += 1
            pv = p.get("chart1_bars", {}).get(cat)
            if pv is not None and abs(pv - tv) < 0.051: correct += 1
            else: wrongs.append(f"c1:{cat}")
        for series in ("north", "south"):
            for m, tv in truth["chart2_series"][series].items():
                total += 1
                pv = p.get("chart2_series", {}).get(series, {}).get(m)
                if pv is not None and abs(pv - tv) < 0.051: correct += 1
                else: wrongs.append(f"c2:{series}.{m}")
        for name, (tx, ty) in truth["chart3_points"].items():
            pv = p.get("chart3_points", {}).get(name)
            for idx, tvv in enumerate((tx, ty)):
                total += 1
                if pv and len(pv) == 2 and abs(pv[idx] - tvv) < 0.051: correct += 1
                else: wrongs.append(f"c3:{name}.{'xy'[idx]}")
        emit(f"| {label} | **{correct}/{total}** | {', '.join(wrongs) or '—'} |")

def rubric_exps():
    for exp, rubric in (("exp1", "exp1_rubric.md"), ("exp2", "exp2_rubric.md"), ("exp4", "exp4_rubric.md")):
        rpath = K(rubric)
        if not os.path.exists(rpath) or not os.path.exists(A(exp)): continue
        reports = sorted(glob.glob(A(exp, "*", "REPORT.md")))
        emit(f"\n## {exp} — rubric-graded ({len(reports)} report(s) found)\n")
        emit("Rubric (pre-registered):\n")
        emit("```\n" + open(rpath).read().strip() + "\n```")
        for r in reports:
            label = os.path.basename(os.path.dirname(r))
            emit(f"\n### {label} report\n")
            emit(open(r).read().strip())
        if not reports:
            emit("(save each agent's final message as arenas/%s/<label>/REPORT.md, then re-run)" % exp)

if __name__ == "__main__":
    grade_exp3()
    grade_exp5()
    rubric_exps()
    with open(os.path.join(HERE, "results.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\nwrote results.md")
