"""camo 対照条件のシード頑健性評価。

レビュー指摘 (6): 「対照条件が固定 1 生成例では、偶然強い迷彩だった可能性を排除できない」
への検証。camo タイルを複数シードで生成し、同一シーン・同一合成乱数で
合成・評価する (seed 0 = 既存対照キャッシュと同一)。

使い方 (charter は呼び出し側で切替済みのこと):
  python sweep/camo_seed_robustness.py --split dev --seeds 1,2 --tag v2

出力: sweep/camo_seeds/<tag>/seed<k>/metrics.json (条件 camo のみ)
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from experiments.runner import REPO_ROOT, run_condition
from governance.charter import load_charter


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--tag", required=True, help="出力識別子 (データセット版)")
    args = ap.parse_args()

    charter = load_charter()
    seeds = [int(s) for s in args.seeds.split(",")]

    for seed in seeds:
        out_base = REPO_ROOT / "sweep" / "camo_seeds" / args.tag / f"seed{seed}"
        summary = run_condition(
            condition="camo",
            generator_params={"n_blobs": 28},
            individuals=charter["individuals"],
            seeds=[seed],
            out_dir=out_base / "patterns_meta" / "camo",
            charter=charter,
            split=args.split,
            composites_dir=out_base / "camo" / args.split,
        )
        print(json.dumps(summary))
        # 直後に固定 Evaluator で採点 (run_eval をサブプロセスで固定手順どおりに)
        subprocess.run(
            [str(REPO_ROOT / ".venv/bin/python"), "evaluator/run_eval.py",
             "--run", str(out_base), "--composites", str(out_base), "--split", args.split],
            check=True, cwd=REPO_ROOT)
        print(f"[camo-seed] {args.tag} seed={seed} done")


if __name__ == "__main__":
    main()
