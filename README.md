# mask-extent-texture-study

- **Author:** Yoshihiro Kanno
- **Research affiliation:** U-Rec Inc.

人物領域へデジタル合成したテクスチャが公開人物検出モデルへ与える影響を、
管理された条件で測定するための研究コードです。bbox相対矩形と人物
segmentationの交差を代理マスクとして使います。衣服セグメンテーション、
布レンダリング、物理印刷、実環境での有効性は扱いません。

本ソフトウェアは、Yoshihiro KannoがU-Rec Inc.における研究として開発しています。

このリポジトリは**コード専用**です。論文、研究結果、run記録、生成画像、
COCO実画像、モデル重み、最適化済みテクスチャ、compositeは収録しません。
実行時に作られるデータと成果物はGit管理外です。

## 実装範囲

- 決定論的heuristic plannerと任意のAmazon Bedrock planner
- JSON Schemaによる実験計画とPolicy Gate
- solid、camo、random、optimizedの各テクスチャ生成器
- Faster R-CNN、DETR、YOLO向け評価アダプター
- 評価器の整合性検査、停止判定、レポート生成
- データ構築、実験計画復元、統計解析のコマンド
- Docker／AWS Batchの参照構成

`optimized`生成器は、公開モデルに対するデジタルなperson-score抑制を実装します。
公開前提と利用境界は [`RESPONSIBLE_USE.md`](RESPONSIBLE_USE.md) を確認してください。

## セットアップと検証

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade 'pip==26.2.1' 'setuptools==83.0.0'
python -m pip install torch==2.13.0 torchvision==0.28.0 \
  --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e '.[dev,analysis,holdout]'
pip-audit --local --progress-spinner off
pip-audit --requirement requirements/security-baseline.txt \
  --no-deps --disable-pip --progress-spinner off
pytest -q
python scripts/release_audit.py
```

GPU実験には追加依存、外部モデル、利用者が取得したCOCOデータが必要です。
固定バージョンと取得手順は [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) にあります。
報告時のCUDA 12.6 lockは既知脆弱性を含むlegacy記録であり、通常利用向けでは
ありません。安全上の境界は [`SECURITY.md`](SECURITY.md) を確認してください。

開発中の変更は `develop` またはそこから作成した作業ブランチで検証します。
`main` へ直接commit／pushせず、`develop` からPull Requestを作成し、CIの
`test` jobが成功してからmergeしてください。詳細は
[`CONTRIBUTING.md`](CONTRIBUTING.md) を参照してください。

外部素材なしでデータローダー等を確認するための合成データは、次のコマンドで
ローカル生成できます。出力は `.gitignore` 対象です。

```bash
python -m datasets.tools.make_synthetic
```

## ディレクトリ

| パス | 内容 |
|---|---|
| `agent/` | planner、controller、scheduler、reporter |
| `experiments/` | テクスチャ生成とデジタル合成 |
| `evaluator/` | モデルアダプター、指標、固定評価器 |
| `datasets/` | loader、manifest、ローカルデータ生成ツール |
| `governance/` | Policy Gate、allowlist、整合性検査 |
| `sweep/` | ローカル実験結果を解析するコードのみ |
| `examples/plans/` | 保存済み実験計画の例 |
| `reproducibility/` | 外部入力、環境、実験設定のmanifest |
| `infra/` | Docker／AWSの参照構成 |
| `tests/` | CPU中心の単体・配管テスト |

`runs/`、`final_eval*/`、`paper/`、`sweep`の生成結果、データ本体、校正閾値、
baseline metricsは公開コードに含めません。解析コードを使う場合は、利用者自身が
生成した成果物を各コマンドで指定されるローカルパスへ配置してください。

## 境界と制約

- マスクは衣服領域そのものではなく、代理人物領域です。
- 合成器はRGBを直接置換し、照明、陰影、折り目、材質を再現しません。
- RGB範囲内であることは、印刷可能性や物理世界での効果を意味しません。
- Plannerはコード差分を生成・適用せず、主要実験は人間が開始します。
- hash照合はアプリケーション上の検査で、OSレベルの不可変性を意味しません。
- Ultralytics連携と外部重みには第三者条件が適用されます。

## ライセンスと出典

- ソフトウェア: PolyForm Noncommercial License 1.0.0
- オリジナル文書・例・手続き生成素材: CC BY-NC 4.0
- 商用利用: U-Rec Inc.による個別許諾（事前相談・契約）

非商用の利用・変更・再配布では `LICENSE` と `NOTICE` を保持してください。
公開物でコードや方法を利用した場合は [`CITATION.cff`](CITATION.cff) に従って
出典を明記してください。適用範囲は [`LICENSE_SCOPE.md`](LICENSE_SCOPE.md)、
第三者条件は [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)、商用相談は
[`COMMERCIAL_USE.md`](COMMERCIAL_USE.md) に記載しています。
