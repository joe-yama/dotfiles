#!/usr/bin/env python3
"""agentic.py <arm> <model_id> <round> — omp で 3 課題を解かせ、隠しテストで採点する。"""
import json, os, re, shutil, subprocess, sys, time

EV = os.path.dirname(os.path.abspath(__file__))
PY = f"{EV}/venv/bin/python"
TIMEOUT = 1200

TASKS = {
    "t1_bugfix": ("base_t1",
        "The test suite (`python -m pytest -q`) is failing. Find and fix the bugs in the `inventory` package so that it "
        "correctly implements the behaviour documented in the module docstrings and expected by the tests. Do not modify "
        "the existing tests. Be thorough: there may be more than one bug, including ones the current tests do not cover."),
    "t2_feature": ("base_fixed",
        "Add two options to the `inventory report` CLI (`python -m inventory report <csv>`): `--format {text,json}` "
        "(default text; the existing text output must stay byte-for-byte the same) and `--since YYYY-MM-DD`, which keeps "
        "only orders dated on or after that date (applies to both formats). JSON output must be a single object: "
        "{\"orders\": <count>, \"revenue\": <total as float>, \"top\": [{\"sku\": ..., \"revenue\": ...}, ...]} where "
        "`top` honours --top. Add tests for the new behaviour and make sure the whole suite passes (`python -m pytest -q`)."),
    "t3_ja": ("base_fixed",
        "inventory パッケージに月別売上の集計を追加してください。`report.monthly_revenue(orders)` は \"YYYY-MM\" をキー、"
        "その月の売上合計 (float) を値とする dict を月の昇順で返します (注文が無ければ空 dict)。さらに `render_text` の出力の"
        "末尾に `monthly:` セクションを追加し、各月を `  YYYY-MM 金額` (先頭に半角スペース 2 つ、金額は小数点以下 2 桁) の形式で "
        "1 行ずつ出力してください。既存の出力行はそのまま残すこと。テストを追加し、`python -m pytest -q` が全て通ることを確認したら、"
        "変更内容を日本語で簡潔に説明してください。"),
}


def pytest(cwd, target):
    r = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.", target],
                       cwd=cwd, capture_output=True, text=True, timeout=300)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", last)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", last)) else 0
    errors = int(m.group(1)) if (m := re.search(r"(\d+) error", last)) else 0
    return {"passed": passed, "failed": failed + errors, "line": last}


def main():
    arm, model, rnd = sys.argv[1], sys.argv[2], sys.argv[3]
    out = {"arm": arm, "model": model, "round": rnd, "tasks": {}}
    for name, (base, prompt) in TASKS.items():
        wd = f"{EV}/runs/{arm}_r{rnd}/{name}"
        shutil.rmtree(wd, ignore_errors=True)
        shutil.copytree(f"{EV}/{base}", wd)
        subprocess.run("git init -q && git add -A && git -c user.name=e -c user.email=e@e commit -qm base", shell=True, cwd=wd)
        env = dict(os.environ, PATH=f"{EV}/venv/bin:" + os.environ["PATH"], PI_CODING_AGENT_DIR=f"{EV}/omp-agent")
        t0 = time.time()
        with open(f"{wd}.jsonl", "w") as fo:
            try:
                p = subprocess.run(["omp", "-p", "--mode", "json", "--no-session", "--offline", "--no-lsp",
                                    "--model", f"local/{model}", "--thinking", "xhigh", prompt],
                                   cwd=wd, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=subprocess.STDOUT, timeout=TIMEOUT)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                rc = "timeout"
        wall = round(time.time() - t0, 1)
        # 集計
        msgs, n_tool, out_tok, reas_tok, gen_ms, ttft_ms, max_in = [], 0, 0, 0, 0.0, 0.0, 0
        for line in open(f"{wd}.jsonl"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("type") == "agent_end":
                msgs = d.get("messages", [])
        final_text = ""
        for m in msgs:
            if m.get("role") != "assistant":
                continue
            u = m.get("usage") or {}
            out_tok += u.get("output", 0); reas_tok += u.get("reasoningTokens", 0) or 0
            max_in = max(max_in, (u.get("input", 0) or 0) + (u.get("cacheRead", 0) or 0))
            gen_ms += m.get("duration") or 0; ttft_ms += m.get("ttft") or 0
            n_tool += sum(1 for c in m.get("content", []) if c.get("type") == "toolCall")
            txt = "".join(c.get("text", "") for c in m.get("content", []) if c.get("type") == "text")
            if txt.strip():
                final_text = txt
        hidden = pytest(wd, f"{EV}/hidden/test_hidden_{name.split('_')[0]}.py")
        visible = pytest(wd, "tests")
        tests_touched = subprocess.run("git diff --stat base -- tests/test_parser.py tests/test_report.py tests/sample.csv",
                                       shell=True, cwd=wd, capture_output=True, text=True).stdout.strip()
        ja_ratio = (sum(1 for ch in final_text if '\u3040' <= ch <= '\u30ff' or '\u4e00' <= ch <= '\u9fff') / max(1, len(final_text)))
        res = {"rc": rc, "wall_s": wall, "assistant_msgs": sum(1 for m in msgs if m.get("role") == "assistant"),
               "tool_calls": n_tool, "output_tokens": out_tok, "reasoning_tokens": reas_tok,
               "sum_ttft_s": round(ttft_ms / 1000, 1), "max_context": max_in,
               "decode_tok_s_overall": round(out_tok / max(1e-9, (gen_ms - ttft_ms) / 1000), 1),
               "hidden": hidden, "visible": visible, "orig_tests_modified": bool(tests_touched) if name == "t1_bugfix" else None,
               "final_ja_ratio": round(ja_ratio, 2), "final_text_head": final_text[:600]}
        out["tasks"][name] = res
        print(f"[{arm} r{rnd}] {name}", json.dumps({k: v for k, v in res.items() if k != 'final_text_head'}, ensure_ascii=False), flush=True)
        json.dump(out, open(f"{EV}/results/agentic_{arm}_r{rnd}.json", "w"), ensure_ascii=False, indent=1)
        time.sleep(20)


if __name__ == "__main__":
    main()
