# Contributing

- English (primary) / [日本語](#日本語)

## Branch workflow

- `develop` is the integration and validation branch. Commit normal changes to
  `develop`, or to a working branch created from `develop`, and target
  `develop` with the pull request.
- `main` is the release branch and contains only publication-ready versions.
- Open a pull request from `develop` to `main` only for a release.
- Direct commits, direct pushes, force pushes, and deletion of `main` are
  prohibited.
- The GitHub Actions `test` job must pass before a merge.

For local protection against accidental pushes, configure each clone as
follows:

```bash
git config core.hooksPath .githooks
```

This hook is an auxiliary safeguard that can be bypassed with `--no-verify`.
The GitHub branch ruleset must independently require a pull request and the
status check on the remote.

In an authorized pull request, state the purpose, scope of change, research
assumptions, and validation commands. Do not commit images of real people,
model weights, generated composites, run results, papers, access tokens, or
local ledgers.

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

## External contribution policy

The project does not currently accept external pull requests containing code,
documentation, examples, media, or other copyrightable material. Issues and
public technical discussion are welcome, but do not attach a proposed patch or
confidential information.

Before U-Rec Inc. can accept any future external contribution, the contributor
and U-Rec Inc. must execute a separate written contributor license agreement
(CLA) that preserves the project's ability to issue commercial permissions.
The repository's public licenses alone do not give U-Rec Inc. that relicensing
authority. Until a CLA process is published and completed, maintainers will
close external contribution pull requests without merging them.

Authorized maintainers adding third-party material must update
`THIRD_PARTY_NOTICES.md` with its source, version, license, and modification
status.

For pull requests that validate generated artifacts, record the necessary run
ID, seed, data manifest, and model revision/hash in the pull-request body. Do
not attach the generated artifacts themselves.

---

# 日本語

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

許可済みPull Requestでは、目的、変更範囲、研究上の仮定、検証コマンドを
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

## 外部寄与の方針

現在、このprojectはcode、文書、example、mediaその他の著作物を含む外部Pull
Requestを受け付けません。Issueでの公開技術discussionは歓迎しますが、提案patchや
機密情報は添付しないでください。

将来U-Rec Inc.が外部寄与を受け入れるには、projectの商用許諾能力を維持できる
書面のContributor License Agreement（CLA）を、寄与者とU-Rec Inc.の間で別途締結
する必要があります。repositoryの公開ライセンスだけでは、U-Rec Inc.にその再許諾
権限は与えられません。CLA手続を公開し締結するまでは、maintainerは外部寄与PRを
mergeせずcloseします。

許可済みmaintainerが第三者素材を追加する場合は、出典、version、license、改変の
有無を `THIRD_PARTY_NOTICES.md`へ追記してください。

生成物を使った検証を伴うPRでは、必要なrun ID、seed、データmanifest、モデル
revision／hashをPR本文へ記載し、生成物そのものは添付しないでください。
