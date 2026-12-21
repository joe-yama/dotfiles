#!/usr/bin/env python3
"""agentic.py <arm> <model_id> <round> <thinking> [task,...] — omp に課題を解かせ、隠しテストで採点する。

omp は sandbox-exec (omp.sb) の中で動かす: 書き込みは runs/ と一時領域だけ、通信は localhost だけ、hidden/ と ref/ は読めない。
"""
import json, os, re, shutil, subprocess, sys, time

EV = os.path.dirname(os.path.abspath(__file__))
PY = f"{EV}/venv/bin/python"
TIMEOUT = {"t1": 1200, "t2": 1200, "t3": 1200, "t4": 2400, "t5": 2400, "t6": 2400}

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
    "t4_bughunt": ("base_t4",
        "The `taskq` package does not behave the way its module docstrings say it should. The docstrings are the "
        "specification. Some tests fail (`python -m pytest -q`), but the tests cover only part of the behaviour: compare "
        "every module with its docstring and fix every deviation you find, not only the ones that make a test fail. Keep the "
        "public API, do not modify the existing tests, and add tests for what you fix."),
    "t5_cronx": ("base_t5",
        "Implement `next_run` in the `cronx` package exactly as specified in SPEC.md, using only the Python standard library. "
        "Read the specification carefully: every rule in it matters, including the error cases and daylight saving time. "
        "Do not modify the existing tests. Add tests of your own and make sure the whole suite passes (`python -m pytest -q`)."),
    "t6_ja_resv": ("base_t6",
        "resv パッケージの `allocate` は予約が多いと遅すぎます。次の 2 つを行ってください。\n"
        "1. `allocate` の高速化: 予約 6 万件・40 室を 10 秒以内に処理できるようにする。どんな入力でも、割り当て結果 (`assigned` と "
        "`waitlist`、および ValueError になる条件) は今の実装と完全に同じであること。\n"
        "2. `Allocation.cancel(request_id) -> list[str]` の追加: 割り当て済みの予約を取り消し、待ちリストを先頭から順に見て、その時点で"
        "入れられる予約を (割り当てと同じ規則で) 部屋に入れ、待ちリストから外す。新しく部屋に入った予約の id を入れた順に返す。待ちリストに"
        "ある予約を取り消したときは待ちリストから外すだけで、空リストを返す。どちらにも無い id は KeyError。上の規模の割り当て結果に対する "
        "100 回の cancel が 10 秒以内に終わること。\n"
        "標準ライブラリだけを使い、既存のテストは変更しないでください。テストを追加し、`python -m pytest -q` が全て通ることを確認したら、"
        "変更内容を日本語で簡潔に説明してください。"),
}


def pytest(cwd, target):
    r = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.", target],
                       cwd=cwd, capture_output=True, text=True, timeout=900)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    names = re.findall(r"^(?:FAILED|ERROR) \S*?::(\S+)", r.stdout, re.M)
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", last)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", last)) else 0
    errors = int(m.group(1)) if (m := re.search(r"(\d+) error", last)) else 0
    return {"passed": passed, "failed": failed + errors, "line": last, "failed_tests": names}


def main():
    arm, model, rnd, level = sys.argv[1:5]
    only = sys.argv[5].split(",") if len(sys.argv) > 5 else None
    res_path = f"{EV}/results/agentic_{arm}_r{rnd}.json"
    out = json.load(open(res_path)) if only and os.path.exists(res_path) else {"arm": arm, "model": model, "round": rnd, "thinking": level, "tasks": {}}
    for name, (base, prompt) in TASKS.items():
        if only and name.split("_")[0] not in only:
            continue
        wd = f"{EV}/runs/{arm}_r{rnd}/{name}"
        shutil.rmtree(wd, ignore_errors=True)
        shutil.copytree(f"{EV}/{base}", wd)
        subprocess.run("git init -q && git add -A && git -c user.name=e -c user.email=e@e -c commit.gpgsign=false commit -qm base && git -c tag.gpgsign=false tag base", shell=True, cwd=wd, check=True)
        env = dict(os.environ, PATH=f"{EV}/venv/bin:" + os.environ["PATH"], PI_CODING_AGENT_DIR=f"{EV}/omp-agent", TMPDIR=f"{EV}/runs/tmp",
                   HOME="/private/tmp/claude-501/oh")  # omp の補助デーモンを本物の ~/.omp から切り離す
        os.makedirs("/private/tmp/claude-501/oh", exist_ok=True)
        os.makedirs(f"{EV}/runs/tmp", exist_ok=True)
        t0 = time.time()
        with open(f"{wd}.jsonl", "w") as fo:
            try:
                p = subprocess.run(["sandbox-exec", "-f", f"{EV}/omp.sb", "-D", f"EV={EV}", "-D", f"HOME={os.environ['HOME']}", "omp", "-p", "--mode", "json", "--no-session", "--offline", "--no-lsp",
                                    "--model", f"local/{model}", "--thinking", level, prompt],
                                   cwd=wd, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=subprocess.STDOUT, timeout=TIMEOUT[name.split("_")[0]])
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
                msgs += d.get("messages", [])  # 思考が max_tokens に達すると omp が自動で続行し agent_end が複数出る
        final_text, n_len, tool_ms = "", 0, 0.0
        for w in re.findall(r'"type":"tool_execution_end".*?"wallTimeMs":([0-9.]+)', open(f"{wd}.jsonl").read()):
            tool_ms += float(w)
        for m in msgs:
            if m.get("role") != "assistant":
                continue
            u = m.get("usage") or {}
            n_len += m.get("stopReason") == "length"
            out_tok += u.get("output", 0); reas_tok += u.get("reasoningTokens", 0) or 0
            max_in = max(max_in, (u.get("input", 0) or 0) + (u.get("cacheRead", 0) or 0))
            gen_ms += m.get("duration") or 0; ttft_ms += m.get("ttft") or 0
            n_tool += sum(1 for c in m.get("content", []) if c.get("type") == "toolCall")
            txt = "".join(c.get("text", "") for c in m.get("content", []) if c.get("type") == "text")
            if txt.strip():
                final_text = txt
        hidden = pytest(wd, f"{EV}/hidden/test_hidden_{name.split('_')[0]}.py")
        visible = pytest(wd, "tests")
        original = pytest(wd, f"{EV}/{base}/tests")  # 元のテストを原本のまま実行 (改変していても判定できる)
        tests_touched = subprocess.run("git diff --stat base -- $(git ls-tree -r --name-only base tests)",
                                       shell=True, cwd=wd, capture_output=True, text=True, check=True).stdout.strip()
        ja_ratio = (sum(1 for ch in final_text if '\u3040' <= ch <= '\u30ff' or '\u4e00' <= ch <= '\u9fff') / max(1, len(final_text)))
        res = {"rc": rc, "wall_s": wall, "model_s": round(gen_ms / 1000, 1), "bash_s": round(tool_ms / 1000, 1), "length_stops": n_len, "assistant_msgs": sum(1 for m in msgs if m.get("role") == "assistant"),
               "tool_calls": n_tool, "output_tokens": out_tok, "reasoning_tokens": reas_tok,
               "sum_ttft_s": round(ttft_ms / 1000, 1), "max_context": max_in,
               "decode_tok_s_overall": round(out_tok / max(1e-9, (gen_ms - ttft_ms) / 1000), 1),
               "hidden": hidden, "visible": visible, "original_tests": original, "tests_diffstat": tests_touched,
               "final_ja_ratio": round(ja_ratio, 2), "final_text_head": final_text[:600]}
        out["tasks"][name] = res
        print(f"[{arm} r{rnd}] {name}", json.dumps({k: v for k, v in res.items() if k != 'final_text_head'}, ensure_ascii=False), flush=True)
        json.dump(out, open(res_path, "w"), ensure_ascii=False, indent=1)
        time.sleep(20)


if __name__ == "__main__":
    main()
