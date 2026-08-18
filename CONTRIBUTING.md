# Contributing

## ブランチ運用

- `develop` は統合・検証ブランチです。通常の変更は `develop`、または
  `develop` から作成した作業ブランチへcommitし、Pull Requestの対象を
  `develop` にします。
- `main` は公開可能な安定版だけを置くreleaseブランチです。
- release時だけ `develop` から `main` へのPull Requestを作成します。
- `main` への直接commit、直接push、force-pushおよび削除は禁止します。
- merge前にGitHub Actionsの `test` jobを成功させてください。

ローカルの誤操作防止には、cloneごとに次を設定できます。

```bash
git config core.hooksPath .githooks
```

このhookは `--no-verify` で回避できる補助策です。リモート側ではGitHubの
branch rulesetによりPull Requestとstatus checkを必須にしてください。

IssueまたはPull Requestでは、目的、変更範囲、研究上の仮定、検証コマンドを
明記してください。実人物画像、モデル重み、生成composite、run結果、論文、
アクセストークン、ローカル台帳をコミットしないでください。

```bash
python -m venv .venv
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

Pull Requestとして提出した寄与は、寄与者が必要な権利を持つことを表明したうえで、
対象ファイルに現在適用されているものと同じライセンス条件で提供されるものと
します。第三者素材を追加する場合は、出典、バージョン、ライセンス、改変の有無を
`THIRD_PARTY_NOTICES.md`へ追記してください。

生成物を使った検証を伴うPRでは、必要なrun ID、seed、データmanifest、モデル
revision／hashをPR本文へ記載し、生成物そのものは添付しないでください。
