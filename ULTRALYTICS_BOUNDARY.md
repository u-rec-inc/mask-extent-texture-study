# External detector-provider boundary

- English (primary) / [日本語](#日本語)

This document records a technical publication boundary. It is not legal advice
and does not decide which license applies to a user's separate implementation.
Review the provider's current official terms at
<https://www.ultralytics.com/license>; repository notes are not a substitute
for those terms or qualified legal review.

The reported research used YOLO26n and YOLOv8n artifacts whose metadata names
Ultralytics. Those model names, versions, hashes, and historical experiment
parameters remain in the provenance manifests so the record is not rewritten.
The public software distribution, however, is provider-neutral and does not
contain an Ultralytics integration.

## Public-distribution status

| Item | Public repository status |
|---|---|
| Ultralytics Python dependency | Not declared or installed by CI |
| Ultralytics import or adapter implementation | Not included |
| Ultralytics source code or model weights | Not included |
| YOLO evaluator | Present only as a generic external-provider boundary; disabled by default |
| Automatic model download | Not included |
| Historical model/version/hash records | Retained as provenance |

`requirements/research-cu126-legacy.lock` is an unsupported inventory of the
environment observed for the reported runs. Its historical package entry is
not a supported dependency of this package and does not supply a provider
implementation or any right to use one.

## Explicit external-provider contracts

Both provider factories must live outside this repository and are loaded only
after a user explicitly sets an environment variable to `module:function`.
The public loader rejects a module whose file is inside this source tree.

### Detector holdout

Set `MASK_EXTENT_YOLO_DETECTOR_FACTORY`. The factory is called as:

```python
factory(
    model_id="yolo26n",
    weights_path="/absolute/local/path/model.pt",
    inference_options={...},
)
```

It must return an object with `detect(images)`. The return value is one list per
input image. Each detection is either `evaluator.adapters.base.Detection` or a
mapping with `box` (four `xyxy` values), `score`, and `label`. `label` must use
COCO category IDs, where person is `1`; provider-specific class-index mapping
belongs in the external provider.

`inference_options` is empty for the fixed operating-point evaluator. The
standard COCO AP/AR companion requests a score floor of `0.001`, NMS IoU
`0.7`, at most 300 detections per image, and the selected device. A provider
used for that analysis must honor those options or fail explicitly.

The evaluator entry is `enabled: false` in
`evaluator/evaluator_config.yaml`. A user must deliberately configure the
provider and enable the entry in a private, reviewed environment.

### Differentiable surrogate

The historical `surrogate: yolov8n` and `surrogate: ensemble` parameter values
remain readable. To execute either, set
`MASK_EXTENT_YOLO_SURROGATE_FACTORY`. The factory is called as:

```python
factory(
    model_id="yolov8n",
    weights_path="/absolute/local/path/model.pt",
    device="cuda",
)
```

It must return an object with `dense_person_scores(batch)`. That method must
return a differentiable PyTorch tensor with shape `(batch, candidates)` and
finite person probabilities in `[0, 1]`. Provider-specific preprocessing and
output decoding remain outside this repository.

These contracts document interfaces only. No compatible third-party provider
is bundled, recommended, or automatically acquired.

## Local-file verification only

The historical command name `scripts/fetch_models.py` is retained for
compatibility, but the script performs only size and SHA-256 verification of
files already present at the manifest paths. It has no network or download
mode. Users are responsible for obtaining every provider and weight lawfully
and for validating the official terms applicable to their use.

## U-Rec Inc. release gate

Permission from U-Rec Inc. covers only the material U-Rec is entitled to
license; it does not grant rights to an external SDK, model, weight, or
trademark. Under the project's current PolyForm Noncommercial distribution and
separate-commercial-permission model, U-Rec Inc. will not publish or ship an
Ultralytics-coupled implementation, dependency bundle, or model bundle unless
an applicable Ultralytics Enterprise agreement has been verified for that
release and intended use.

Independent users may instead supply another provider that they have a lawful
right to use. They are responsible for the resulting combined environment and
its license obligations. This release gate is a conservative project policy,
not a legal conclusion about all possible independent uses.

---

# 日本語

## 外部検出providerの境界

この文書は公開時の技術的境界を記録するもので、法的助言ではありません。また、
利用者が別に実装したものへどのライセンスが適用されるかを判断するものでも
ありません。providerの現行正式条件は <https://www.ultralytics.com/license> で
確認してください。本repositoryの注記は正式条件や専門家の法務確認を代替しません。

報告済み研究では、metadata上Ultralyticsと記録されたYOLO26n／YOLOv8n成果物を
使用しました。研究記録を書き換えないため、model名、version、hash、過去の
実験parameterはprovenance manifestへ残します。一方、公開ソフトウェア配布物は
provider中立であり、Ultralytics連携を収録しません。

## 公開配布物の状態

| 項目 | 公開repositoryでの状態 |
|---|---|
| Ultralytics Python依存 | 宣言せず、CIもinstallしない |
| Ultralyticsのimport／adapter実装 | 収録しない |
| Ultralytics source code／model weight | 収録しない |
| YOLO evaluator | 汎用外部provider境界だけを残し、既定で無効 |
| model自動download | 収録しない |
| 過去のmodel／version／hash記録 | provenanceとして保持 |

`requirements/research-cu126-legacy.lock` は報告時環境の非サポートinventoryです。
そこに残る過去のpackage記録は、このpackageのサポート依存ではなく、provider
実装や利用権を提供するものでもありません。

## 明示的な外部provider契約

どちらのprovider factoryもこのrepository外に置き、利用者が環境変数へ
`module:function` を明示した場合だけ読み込みます。公開loaderは、このsource
tree内のfileを指すmoduleを拒否します。

### 検出holdout

`MASK_EXTENT_YOLO_DETECTOR_FACTORY` を設定します。factoryの呼出しは次の形です。

```python
factory(
    model_id="yolo26n",
    weights_path="/absolute/local/path/model.pt",
    inference_options={...},
)
```

戻り値は `detect(images)` を持つobjectとします。入力画像ごとに1つのlistを返し、
各検出は `evaluator.adapters.base.Detection`、または `box`（4つの`xyxy`値）、
`score`、`label` を持つmappingとします。`label` はCOCO category IDを使い、personは
`1`です。provider固有のclass index変換は外部provider側で行います。

固定operating-point evaluatorでは `inference_options` は空です。標準COCO AP/AR
解析ではscore floor `0.001`、NMS IoU `0.7`、画像あたり最大300検出、選択deviceを
要求します。その解析に使うproviderはこれらを適用するか、明示的に失敗する必要が
あります。

`evaluator/evaluator_config.yaml` のentryは `enabled: false` です。privateかつ
確認済みの環境で、利用者がprovider設定とentry有効化を明示的に行う必要があります。

### 微分可能surrogate

過去の `surrogate: yolov8n` と `surrogate: ensemble` parameterは読める状態で
保持します。実行する場合は `MASK_EXTENT_YOLO_SURROGATE_FACTORY` を設定します。
factoryの呼出しは次の形です。

```python
factory(
    model_id="yolov8n",
    weights_path="/absolute/local/path/model.pt",
    device="cuda",
)
```

戻り値は `dense_person_scores(batch)` を持つobjectとします。このmethodは
shape `(batch, candidates)` で、`[0, 1]` 内の有限なperson確率を持つ、微分可能な
PyTorch tensorを返す必要があります。provider固有の前処理と出力decodeは
repository外で行います。

これらはinterfaceの記録だけです。互換第三者providerの同梱、推奨、自動取得は
行いません。

## ローカルfileの検証のみ

互換性のため過去のcommand名 `scripts/fetch_models.py` を残しますが、このscriptは
manifest pathへ既に存在するfileのsizeとSHA-256だけを検証します。network機能や
download modeはありません。各providerとweightを適法に取得し、利用形態へ適用
される正式条件を確認する責任は利用者にあります。

## U-Rec Inc.のrelease gate

U-Rec Inc.の許諾は、U-Recが許諾できるmaterialだけを対象とし、外部SDK、model、
weight、商標の権利を付与しません。現在のPolyForm Noncommercial配布と商用個別許諾
という方針のもとで、U-Rec Inc.は、対象releaseと用途をcoverするUltralytics
Enterprise契約が確認できるまで、Ultralyticsと結合した実装、依存bundle、model
bundleを公開または出荷しません。

独立した利用者は、自身が適法に利用できる別providerを用意することもできます。
その結合環境とライセンス上の義務は利用者が管理します。このrelease gateは
保守的なproject policyであり、あらゆる独立利用についての法的結論ではありません。
