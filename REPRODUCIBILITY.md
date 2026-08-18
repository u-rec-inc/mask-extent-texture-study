# 再現手順

この文書は、コード、設定、データ構築手順、実験計画を検証するための入口です。
このコード専用リポジトリは論文、報告済みmetrics、run記録、生成画像、モデル重み、
COCO実画像を配布しません。

## 1. CPU検証

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade 'pip==26.2.1' 'setuptools==83.0.0'
python -m pip install torch==2.13.0 torchvision==0.28.0 \
  --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e '.[dev,analysis,holdout]'
python -m pip check
pip-audit --local --progress-spinner off
pip-audit --requirement requirements/security-baseline.txt \
  --no-deps --disable-pip --progress-spinner off
pytest -q
python scripts/release_audit.py
```

外部モデルやCOCOデータがない場合、GPU／実データ依存テストは明示的にskipされます。

## 2. 手続き生成データ

実在人物を含まないローカルfixtureは、固定seedから再生成できます。

```bash
python -m datasets.tools.make_synthetic
```

生成先は `datasets/synthetic_dev_v1/data/` で、Git管理外です。生成条件は
`datasets/manifests/synthetic_dev_v1.yaml` に記録されています。

## 3. 報告時GPU環境（legacy・隔離実行のみ）

参照環境はCPython 3.12.3、Ubuntu 24.04、NVIDIA L4、CUDA 12.6、
PyTorch 2.7.1+cu126です。完全な版一覧は
`requirements/research-cu126-legacy.lock`、
ハードウェアとコンテナdigestは `reproducibility/environment.yaml` を参照してください。

> **Security warning:** このlegacy lockには既知脆弱性のあるPyTorch、
> Transformers、setuptoolsが含まれます。通常利用、公開サービス、共有サーバ、
> 未知のmodel/checkpointには使用しないでください。やむを得ず報告時環境を確認する
> 場合に限り、ネットワークを遮断し、資格情報を渡さず、記録済みrevisionとSHA-256が
> 一致する入力だけを使ってください。

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade 'pip==26.2.1' 'setuptools==78.1.0'
python -m pip install \
  --extra-index-url https://download.pytorch.org/whl/cu126 \
  -r requirements/research-cu126-legacy.lock
python -m pip install --no-deps -e .
```

このlockはLinux x86_64/CUDA 12.6用です。GPUやdriverが異なる環境では、
最適化出力のbit-for-bit一致を保証しません。

通常の検証には1節の安全版を使用してください。Transformers 5.5.0については、
固定revisionのDETR artifact 3ファイルのhash一致、model load、CPU推論まで確認済み
です。ただし報告時の4.49.0とはlogitsとboxが完全一致しないため、安全版で新しい
評価を行う場合は、校正閾値とbaseline metricsを再生成してください。

Legacy Dockerfileも既定ではbuildを停止します。隔離再現が必要な場合だけ、リスクを
確認したうえで `--build-arg ALLOW_LEGACY_RESEARCH_ENV=1` を明示してください。

## 4. 外部モデル

URL、revision、SHA-256は `reproducibility/models.yaml` に固定しています。
第三者条件を確認したうえで取得してください。

```bash
python scripts/fetch_models.py --allow-missing
python scripts/fetch_models.py --download --accept-third-party-licenses
```

すべての重みはGit追跡と公開アーカイブの対象外です。

## 5. COCO入力

COCOのTerms of Useと各画像のFlickrライセンスを確認してから実行してください。

```bash
python -m datasets.tools.fetch_coco --accept-terms
for manifest in datasets/manifests/coco_person_v{1,2,3,4,5,6}.yaml \
                datasets/manifests/coco_person_v1xl.yaml; do
  python -m datasets.tools.make_coco_person --manifest "$manifest"
done
```

入力archiveのhashと構築対象は `reproducibility/datasets.yaml` に記録しています。
COCO由来の画像、annotation、mask、compositeはGit管理外です。

## 6. 校正とbaseline

評価閾値とbaseline metricsも研究結果に当たるため、コードリポジトリには固定値を
収録しません。現在のcharterが指すデータを構築後、ローカルで生成してください。

```bash
python -m experiments.compositor.build_controls --splits calibration dev
python -m evaluator.calibration
mkdir -p .local/baseline
python -m evaluator.run_eval \
  --run .local/baseline \
  --composites datasets/coco_person_v2/composites \
  --split dev
cp .local/baseline/metrics.json evaluator/baseline_metrics.json
```

`evaluator/calibration_thresholds.json` と `evaluator/baseline_metrics.json` は
`.gitignore` 対象です。生成時のデータ、モデル、revisionを利用者側で記録してください。

## 7. 実験計画

再現用パラメータは `reproducibility/experiments.yaml` にあります。保存されていた
計画例は `examples/plans/` に置き、それ以外はmanifestからmaterializeします。

```bash
repro_dir=$(mktemp -d)
python scripts/materialize_plan.py R-0017 \
  --plan-out "$repro_dir/plan.json" \
  --charter-out "$repro_dir/charter.yaml"
UREC_CHARTER="$repro_dir/charter.yaml" \
  python experiments/runner.py \
  --plan "$repro_dir/plan.json" \
  --out "$repro_dir/R-0017"
UREC_CHARTER="$repro_dir/charter.yaml" \
  python evaluator/run_eval.py --run "$repro_dir/R-0017" --split dev
```

実行結果は利用者のローカル環境にのみ作られます。`runs/`、`final_eval*/`、
`sweep`生成物をこのリポジトリへコミットしないでください。

## 8. 解析コード

`sweep/`には解析プログラムだけを収録しています。これらはローカルで生成した
metrics、composite、annotationを入力としてCSV、JSON、PNG、TeXを生成します。
生成物と論文原稿はこのコードリポジトリの配布対象外です。

## 9. コードアーカイブ

cleanなコミットから次を実行します。

```bash
python scripts/make_release.py
```

スクリプトは `git archive` からアーカイブを作り、秘密情報、画像、PDF、モデル重み、
run結果、論文、ライセンス欠落がないか展開後に再検査してSHA-256を出力します。
