# Planned Archival Research Deposit

- English (primary) / [日本語](#日本語)

**Status: staged, not yet public. No DOI has been assigned.**

The code remains in this repository. The paper and disclosure-reviewed
aggregate research artifacts are planned for a separate DOI-bearing archival
deposit. This page is a release manifest template, not evidence that a deposit
already exists.

## Planned contents

The deposit may contain only the following reviewed materials:

- English paper PDF and, if finalized, its Japanese companion PDF;
- aggregate tables in CSV or JSON form, without image-level rows or source
  identifiers;
- calibration thresholds and aggregate baseline metrics, with model revision
  and evaluation configuration;
- paper figures derived exclusively from approved aggregate values;
- a machine-readable SHA-256 manifest covering every deposited file;
- deposit README, authorship and affiliation metadata, license notes, and links
  to the exact public code release tag and full commit SHA; and
- a limitations statement distinguishing proxy-mask digital compositing from
  clothing, printability, or real-world effectiveness.

## Materials that must not be deposited

The archival package must exclude:

- COCO images, annotations, masks, captions, image identifiers, or filenames
  from which an identifier can be recovered;
- Flickr identifiers, URLs, attribution records, or other row-level source
  metadata;
- model weights or downloaded model artifacts;
- generated composites, optimized textures or tiles, pattern previews, or
  texture metadata that permits reconstruction of a finished tile;
- per-image detections, confidence values, reports, logs, run directories, or
  ledgers;
- credentials, private keys, internal URLs, absolute local paths, or private
  repository metadata; and
- files whose third-party redistribution rights have not been verified.

The short identifier in [`PROVENANCE.md`](PROVENANCE.md) may be retained as
opaque provenance metadata. It must not be presented as a public repository
link.

## Pre-deposit checklist

- [ ] Freeze the final English and Japanese manuscripts from the same reviewed
      source revision.
- [ ] Export aggregate-only data and verify that no row, key, filename, or
      embedded metadata exposes an image or person-level identifier.
- [ ] Recompute every paper table and figure from the staged aggregate files.
- [ ] Record model revisions, thresholds, evaluation settings, sample counts,
      and the distinction between planned and post-hoc analyses.
- [ ] Record the public code release tag and full 40-character commit SHA.
- [ ] Generate and independently verify SHA-256 values for every deposit file.
- [ ] Confirm authorship as Yoshihiro Kanno and research affiliation as
      U-Rec Inc.
- [ ] Map the license and attribution requirement for every file; do not imply
      rights over excluded third-party materials.
- [ ] Scan the staged package for secrets, internal references, local paths,
      source identifiers, and accidental binary payloads.
- [ ] Obtain the DOI, verify that it resolves publicly, and only then replace
      the pending status in this repository, the paper, and `CITATION.cff`.

The code-only release audit is intentionally unsuitable for this deposit
because it rejects PDFs and research artifacts. Audit the staged deposit in a
separate clean directory with a deposit-specific allowlist.

---

# 日本語

## 研究成果アーカイブDeposit計画

**状態: 準備中・未公開。DOIはまだ付与されていません。**

コードは本リポジトリに置き、論文と開示確認済みの集計研究成果物は、別の
DOI付きアーカイブへdepositする計画です。このページはrelease manifestの
templateであり、deposit済みであることを示すものではありません。

## 収録予定物

depositへ収録できるのは、次のレビュー済み素材だけです。

- 英語論文PDFと、確定している場合は対応する日本語論文PDF
- 画像単位の行やsource識別子を含まないCSV／JSON形式の集計表
- model revisionと評価設定を伴う校正閾値および集計baseline metrics
- 承認済み集計値だけから作成した論文図
- depositする全ファイルを対象とする機械可読SHA-256 manifest
- README、著者・所属metadata、ライセンス注記、公開コードの正確なrelease tagと
  完全なcommit SHAへのlink
- 代理maskによるデジタル合成を、衣服、印刷可能性、実環境効果と区別する制約説明

## 収録禁止物

次のものはアーカイブへdepositしません。

- COCO画像、annotation、mask、caption、画像識別子、または識別子を復元できる
  filename
- Flickr識別子、URL、attribution record、その他のsource単位metadata
- model weightまたはdownloadしたmodel artifact
- 生成composite、最適化済みtexture／tile、pattern preview、完成tileを復元できる
  texture metadata
- 画像単位の検出、confidence値、report、log、run directory、ledger
- credential、private key、内部URL、絶対local path、private repository metadata
- 第三者再配布権を確認していないファイル

[`PROVENANCE.md`](PROVENANCE.md) の短い識別子は、不透明な来歴metadataとして
保持できますが、公開リポジトリlinkとして表示してはいけません。

## Deposit前チェックリスト

- [ ] 最終英語原稿と日本語原稿を、同じレビュー済みsource revisionから確定する。
- [ ] 集計データだけをexportし、行、key、filename、埋め込みmetadataに画像または
      人物単位の識別子がないことを確認する。
- [ ] 準備した集計ファイルから論文の全表・全図を再計算する。
- [ ] model revision、閾値、評価設定、sample数、事前計画／post-hoc解析の区別を
      記録する。
- [ ] 公開コードのrelease tagと40文字の完全なcommit SHAを記録する。
- [ ] depositする全ファイルのSHA-256を生成し、独立に照合する。
- [ ] 著者Yoshihiro Kanno、研究所属U-Rec Inc.であることを確認する。
- [ ] 全ファイルのライセンスと出典要件を対応付け、除外した第三者素材への権利を
      示唆しない。
- [ ] secret、内部参照、local path、source識別子、意図しないbinary payloadを
      staged packageから検査する。
- [ ] DOIを取得して公開状態で解決できることを確認後、本リポジトリ、論文、
      `CITATION.cff` の未付与表示を置き換える。

コード専用release auditはPDFと研究成果物を拒否するため、このdepositには
適しません。別のclean directoryで、deposit専用allowlistにより検査してください。
