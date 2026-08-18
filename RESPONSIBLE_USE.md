# Responsible Use

- English (primary) / [日本語](#日本語)

This repository contains research code that generates and evaluates digital
textures intended to reduce person-detector responses. The purpose of
publication is to measure model weaknesses in controlled environments and
support defenses, evaluation, and reproducible research.

## Intended uses

- Research and evaluation using models and data with the owner's or
  administrator's authorization
- Testing detector robustness, threshold sensitivity, and transferability
- Developing defenses, audit procedures, and reproducible evaluation systems
- Educational experiments with synthetic data

## Out-of-scope uses

- Evading or disrupting deployed monitoring or safety systems
- Targeting people, facilities, or services without consent or authorization
- Uses that harm people, property, or public safety
- Misrepresenting experimental results as evidence of real-world effectiveness

The code is limited to digital compositing. It does not establish printability,
implementation as clothing, or effectiveness in physical environments. Model
weights, images of real people, and completed textures are not distributed.

## Review before publication or provision

Before a new release, distribution accessible from outside Japan, or direct
provision to an external party, a responsible person at U-Rec Inc. must review
and record the following:

- Perform an export-control review of the source, dependencies, destination,
  and intended use
- Exclude images of real people, model weights, completed textures, and
  target-specific evasion procedures
- Confirm that no new physical-evasion capability or deployed-environment scope
  has been added
- Return changes that broaden capabilities or use boundaries to legal and
  safety review before publication

Do not assume that an export-control exception applies solely because the
source is publicly available.

This document is not an additional license condition. Legal terms are defined
by `LICENSE` and `LICENSE_SCOPE.md`; third-party terms are described in
`THIRD_PARTY_NOTICES.md`. Report vulnerabilities or safety concerns according
to `SECURITY.md`.

---

# 日本語

このリポジトリには、人物検出モデルの応答を低下させるデジタルテクスチャを
生成・評価する研究コードが含まれます。公開の目的は、モデルの弱点を管理された
環境で測定し、防御、評価、再現研究へ役立てることです。

## 想定用途

- 所有者または管理者から許可を得たモデルとデータでの研究・評価
- 検出器のロバスト性、閾値感度、転移性の検証
- 防御手法、監査手順、再現可能な評価基盤の開発
- 教育目的の合成データ実験

## 想定しない用途

- 実運用の監視・安全システムを回避または妨害すること
- 同意や権限のない人物、施設、サービスを対象にすること
- 人身、財産、公共安全へ危害を与える用途
- 実験結果を物理世界での有効性として誤表示すること

コードはデジタル合成を対象とし、印刷可能性、衣服としての実装、物理環境での
効果を立証しません。モデル重み、実人物画像、完成済みテクスチャは配布しません。

## 公開・提供時の確認

新しいrelease、国外から取得可能な配布、または外部への個別提供を行う前に、
U-Rec Inc.の責任者が次を確認し、その判断を記録してください。

- ソース、依存関係および提供先・用途について安全保障貿易管理上の確認を行う
- 実人物画像、モデル重み、完成済みテクスチャ、target固有の回避手順を含めない
- 物理的な回避能力や実運用環境への適用範囲を新たに追加していない
- 能力または利用境界が広がる変更は、公開前に法務・安全性レビューへ戻す

公開ソースであることだけを理由に輸出管理上の例外を当然には適用しません。

この文書は追加のライセンス条項ではありません。法的な利用条件は `LICENSE`、
`LICENSE_SCOPE.md`、第三者条件は `THIRD_PARTY_NOTICES.md` が定めます。
脆弱性や安全上の懸念は `SECURITY.md` に従って報告してください。
