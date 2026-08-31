# License Scope

- English (primary) / [日本語](#日本語)

This repository applies two licenses according to the type of material. This
document explains the intended scope and is not legal advice.

## Software

Python code, scripts, Dockerfiles, CI configuration, JSON Schemas, runtime
configuration, and manifests are provided under the **PolyForm Noncommercial
License 1.0.0** included in the root `LICENSE` file.

You may use, modify, and redistribute them for noncommercial purposes in
accordance with that license. When redistributing them, retain `LICENSE` and
`NOTICE`. If you use this software's code or methods in a public work, provide
attribution as specified in `CITATION.cff`.

## Documentation, examples, and procedurally generated materials

Markdown documentation and configuration examples created by this project,
along with original synthetic material that can be generated using
`datasets.tools.make_synthetic`, are licensed under **Creative Commons
Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)** to the extent
applicable copyright and database rights exist. The official license text is
included in `LICENSES/CC-BY-NC-4.0.txt`.

This code repository does not distribute a paper, research figures, reported
metrics, run records, or generated synthetic datasets. If output produced by
this software contains third-party material, this license does not grant rights
to that material.

Suggested attribution:

> Based on “mask-extent-texture-study” by Yoshihiro Kanno (U-Rec Inc. research),
> https://github.com/u-rec-inc/mask-extent-texture-study, CC BY-NC 4.0; modified.

## Commercial use

Commercial use is outside the public licenses. **U-Rec Inc.** handles
commercial-permission inquiries and acts as the contracting party, but may
license only material for which it owns or is authorized to license the
relevant rights. Contact U-Rec Inc. before use to determine availability and,
if available, enter into a separate agreement. Use the repository issue
tracker without including confidential information.

A commercial permission from this project does not include third-party rights
to Ultralytics, model weights, COCO images, or similar materials.
The public package contains no Ultralytics integration; see
`ULTRALYTICS_BOUNDARY.md`.

## Exclusions

The project licenses do not apply to third-party libraries, model weights,
real COCO images, cited works, or third-party trademarks that this repository
does not redistribute. See `THIRD_PARTY_NOTICES.md` for details.

---

# 日本語

## ライセンス範囲

このリポジトリは、対象物の種類に応じて2つのライセンスを適用します。
これは利用条件の説明であり、法的助言ではありません。

## ソフトウェア

Pythonコード、スクリプト、Dockerfile、CI設定、JSON Schema、実行用設定、
manifestは、ルートの `LICENSE` に収録した **PolyForm Noncommercial License
1.0.0** で提供します。

非商用目的では、同ライセンスに従って利用、変更、再配布できます。再配布時は
`LICENSE` と `NOTICE` を保持してください。公開物で本ソフトウェアのコードや
方法を利用した場合は、`CITATION.cff` に従って出典を表示してください。

## 文書、例、手続き生成素材

本プロジェクトが作成したMarkdown文書、設定例、および
`datasets.tools.make_synthetic`で生成できるオリジナル合成素材には、適用可能な
著作権およびデータベース権の範囲で **Creative Commons Attribution-
NonCommercial 4.0 International (CC BY-NC 4.0)** を適用します。正式条文は
`LICENSES/CC-BY-NC-4.0.txt` に収録しています。

このコードリポジトリは論文、研究図表、報告済みmetrics、run記録、生成済み
合成データを配布しません。利用者が本ソフトウェアで生成した出力に第三者素材が
含まれる場合、その権利はこのライセンスでは付与されません。

推奨表示例:

> Based on “mask-extent-texture-study” by Yoshihiro Kanno (U-Rec Inc. research),
> https://github.com/u-rec-inc/mask-extent-texture-study, CC BY-NC 4.0; modified.

## 商用利用

商用利用は公開ライセンスの対象外です。本projectの商用許諾相談と契約の主体は
**U-Rec Inc.** ですが、U-Recが権利を保有するか許諾権限を持つmaterialだけを
許諾できます。利用開始前に許諾可能性を相談し、可能な場合は別途契約してください。
機密情報を含めず、repositoryのIssueから連絡してください。

本プロジェクトから商用許諾を得ても、Ultralytics、モデル重み、COCO画像等の
第三者権利は含まれません。
公開packageにはUltralytics連携を収録していません。詳細は
`ULTRALYTICS_BOUNDARY.md`を参照してください。

## 適用除外

本リポジトリが再配布していない第三者ライブラリ、モデル重み、COCO実画像、
引用文献、第三者商標には本プロジェクトのライセンスを適用しません。詳細は
`THIRD_PARTY_NOTICES.md` を参照してください。
