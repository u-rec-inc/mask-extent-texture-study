# Source and Result Provenance

- English (primary) / [日本語](#日本語)

This document distinguishes the source snapshot used for the reported
experiments from the publication-hardened source in this code-only repository.
It does not make unpublished results part of this repository.

## Provenance map

| Layer | Identifier | Availability | Meaning |
|---|---|---|---|
| Reported-run source snapshot | `122db01` | Restricted research record; no public URL | Source state recorded when the reported experiments were run. This identifier is provenance metadata, not a public Git revision. |
| Public source under review | `develop` | Public but mutable | Disclosure-hardened code, manifests, and documentation prepared from the same research line. It is not an archival citation target. |
| Public source release | Pending | Public after the release pull request is merged | An annotated release tag and the full commit SHA will identify the exact code release. |
| Aggregate research package | DOI pending; not yet public | Separate archival deposit | The paper and disclosure-reviewed aggregate artifacts described in [`ARCHIVAL_DEPOSIT.md`](ARCHIVAL_DEPOSIT.md). |

The public tree is not a byte-for-byte export of the reported-run snapshot.
Research results and restricted inputs were removed; safety language,
governance checks, supported dependency pins, and documentation were revised
for publication. A file-level review during release preparation found that the
optimizer and proxy-mask compositor retain the reported algorithmic mechanics;
their comments and disclosure language differ. The configurable charter loader
also differs from the fixed-path runner while retaining the same default path.

These relationships do **not** mean that the current supported environment will
reproduce every reported number bit for bit. The reported CUDA environment is
preserved only as an isolated legacy lock, and the supported DETR stack differs
from the reported one. See [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md).

## Release finalization

Before citing the public code from a paper or archival deposit, the release
maintainer must:

1. merge the reviewed release pull request into `main` after CI succeeds;
2. create an annotated release tag;
3. record the tag and full 40-character commit SHA in the paper, deposit
   metadata, and artifact hash manifest;
4. use a permanent source link of the form
   `https://github.com/u-rec-inc/mask-extent-texture-study/tree/<full-SHA>`;
5. replace the pending deposit status only after the DOI resolves publicly.

Until those steps are complete, cite the mutable repository only as software
under development and include the exact commit SHA used. Do not cite
`122db01` as though it were a public GitHub commit.

---

# 日本語

## ソースと結果の来歴

この文書は、報告済み実験で使用したソースsnapshotと、このコード専用
リポジトリで公開準備したソースを区別します。未公開の研究結果を本リポジトリの
配布対象にするものではありません。

## 来歴対応表

| 層 | 識別子 | 公開状態 | 意味 |
|---|---|---|---|
| 報告時ソースsnapshot | `122db01` | 制限付き研究記録。公開URLなし | 報告済み実験の実行時に記録したソース状態です。公開Git revisionではなく、来歴メタデータです。 |
| レビュー中の公開ソース | `develop` | 公開だが可変 | 同じ研究系統から、公開用にコード、manifest、文書を整備したものです。永続的な引用対象ではありません。 |
| 公開ソースrelease | 準備中 | release PRのmerge後に公開 | annotated tagと完全なcommit SHAで、正確なコードreleaseを特定します。 |
| 集計研究パッケージ | DOI未付与・未公開 | 別のアーカイブdeposit | [`ARCHIVAL_DEPOSIT.md`](ARCHIVAL_DEPOSIT.md) に定めた論文と開示確認済み集計成果物です。 |

公開treeは報告時snapshotの完全な複製ではありません。研究結果と制限付き入力を
除外し、安全説明、governance検査、安全版依存pin、公開文書を修正しています。
release準備時のファイル単位確認では、optimizerと代理mask compositorの
アルゴリズム上の動作を維持しつつ、commentと開示表現を変更しています。また、
charter loaderは固定path版と異なりますが、既定pathは維持しています。

この対応関係は、安全版環境で報告値をbit-for-bit再現できるという意味では
ありません。報告時CUDA環境は隔離用legacy lockとしてのみ記録し、安全版DETR
stackは報告時と異なります。詳細は
[`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) を参照してください。

## Release確定手順

論文またはdepositから公開コードを引用する前に、release管理者は次を行います。

1. CI成功後、レビュー済みrelease PRを `main` へmergeする。
2. annotated release tagを作成する。
3. tagと40文字の完全なcommit SHAを、論文、deposit metadata、artifact hash
   manifestへ記録する。
4. `https://github.com/u-rec-inc/mask-extent-texture-study/tree/<full-SHA>`
   形式の固定source linkを使う。
5. DOIが公開状態で解決できた後にだけ、未付与表示を置き換える。

完了までは、可変なリポジトリを開発中softwareとして扱い、利用した正確なcommit
SHAを併記してください。`122db01`を公開GitHub commitとして引用しないでください。
