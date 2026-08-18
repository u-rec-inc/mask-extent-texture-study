# Third-party notices

- English (primary) / [日本語](#日本語)

Last updated: 2026-08-17 (UTC)

The project-specific licenses for this repository do not apply to the
third-party software, models, data, or trademarks listed below. This repository
does not redistribute third-party library source code, external model weights,
or real COCO images. Users must review the official terms in effect when they
obtain each item. This list is provided for notice purposes and is not legal
advice.

## Direct software dependencies

| Component | Validated supported version | License | Official information |
|---|---:|---|---|
| NumPy | 2.5.2 | BSD-3-Clause and others; see distribution metadata | https://github.com/numpy/numpy/blob/main/LICENSE.txt |
| Pillow | 12.3.0 | MIT-CMU | https://github.com/python-pillow/Pillow/blob/main/LICENSE |
| PyYAML | 6.0.3 | MIT | https://github.com/yaml/pyyaml/blob/main/LICENSE |
| jsonschema | 4.26.0 | MIT | https://github.com/python-jsonschema/jsonschema/blob/main/COPYING |
| PyTorch | 2.13.0 | BSD-3-Clause | https://github.com/pytorch/pytorch/blob/main/LICENSE |
| torchvision | 0.28.0 | BSD-3-Clause | https://github.com/pytorch/vision/blob/main/LICENSE |
| Transformers | 5.5.0 | Apache-2.0 | https://github.com/huggingface/transformers/blob/main/LICENSE |
| timm | 1.0.28 | Apache-2.0 | https://github.com/huggingface/pytorch-image-models/blob/main/LICENSE |
| Ultralytics | 8.4.118 | AGPL-3.0 | https://github.com/ultralytics/ultralytics/blob/main/LICENSE |
| Matplotlib | 3.11.1 | Matplotlib License (PSF-based) | https://matplotlib.org/stable/project/license.html |
| pytest | 9.1.1 | MIT | https://github.com/pytest-dev/pytest/blob/main/LICENSE |
| boto3 | Optional; not used in the reported experiments | Apache-2.0 | https://github.com/boto/boto3/blob/develop/LICENSE |

The reported Linux/CUDA environment is recorded in
`requirements/research-cu126-legacy.lock`, but it contains known
vulnerabilities and is unsupported. Use the validated versions in the table
for normal operation. The license notices included with each wheel or sdist
are the authoritative notices for that distribution.

### Important information about Ultralytics

`evaluator/adapters/yolo.py` and `experiments/generator/optimized.py` import the
optional Ultralytics Python API at runtime. The Ultralytics code and the
YOLO26n/YOLOv8n weights reviewed for this project display AGPL-3.0 notices. The
PolyForm license for this repository neither replaces nor expands rights
granted by Ultralytics.

Review Ultralytics' official terms for the applicable conditions on combined
use, distribution, or network use involving its integration and for whether a
commercial license is required. Commercial permission from this project alone
is not sufficient.

## External models and weights

| ID | Source | Displayed license | Distributed in repository |
|---|---|---|---:|
| FasterRCNN_ResNet50_FPN_V2.COCO_V1 | torchvision | BSD-3-Clause for code; see weight metadata | No |
| facebook/detr-resnet-50 | Hugging Face / Meta | Apache-2.0 on model card | No |
| yolo26n.pt | Ultralytics assets | AGPL-3.0 notice in checkpoint | No |
| yolov8n.pt | Ultralytics assets | AGPL-3.0 notice in checkpoint | No |

Revisions, URLs, SHA-256 values, and checkpoint metadata are recorded in
`reproducibility/models.yaml`. Model weights must not be added to a publication
archive.

## Data

### Microsoft COCO 2017

The official COCO site describes its annotations as Creative Commons
Attribution 4.0. Each image is governed by its respective owner and Flickr
license, so do not assume the annotation and image terms are identical.
Official Terms of Use: https://cocodataset.org/#termsofuse

This repository does not distribute real COCO images, masks or composites
derived from them, or person contact sheets. Users obtain the data from the
official URL and review the applicable terms on their own responsibility.
Locally generated annotations containing image IDs must also be excluded from
publication archives.

### Procedurally generated data

`datasets.tools.make_synthetic` locally creates original synthetic material
from this project. Generated data are not included in the repository. See
`LICENSE_SCOPE.md` for the scope of applicable rights.

## Containers

`infra/docker/Dockerfile` references an NVIDIA NGC PyTorch container, but the
container image itself is not distributed by this repository. NVIDIA NGC terms
separately apply to its acquisition and use:
https://catalog.ngc.nvidia.com/orgs/nvidia/containers/pytorch

---

# 日本語

## 第三者通知

更新日: 2026-08-17 (UTC)

本リポジトリ固有のライセンスは、以下の第三者ソフトウェア、モデル、データ、
商標へ適用されない。このリポジトリは第三者ライブラリのソース、外部モデル
重み、COCO実画像を再配布しない。利用者は取得時点の正式条文を確認すること。
この一覧は通知用であり、法的助言ではない。

## 直接依存ソフトウェア

| コンポーネント | サポート検証版 | ライセンス | 公式情報 |
|---|---:|---|---|
| NumPy | 2.5.2 | BSD-3-Clauseほか（配布物のmetadata参照） | https://github.com/numpy/numpy/blob/main/LICENSE.txt |
| Pillow | 12.3.0 | MIT-CMU | https://github.com/python-pillow/Pillow/blob/main/LICENSE |
| PyYAML | 6.0.3 | MIT | https://github.com/yaml/pyyaml/blob/main/LICENSE |
| jsonschema | 4.26.0 | MIT | https://github.com/python-jsonschema/jsonschema/blob/main/COPYING |
| PyTorch | 2.13.0 | BSD-3-Clause | https://github.com/pytorch/pytorch/blob/main/LICENSE |
| torchvision | 0.28.0 | BSD-3-Clause | https://github.com/pytorch/vision/blob/main/LICENSE |
| Transformers | 5.5.0 | Apache-2.0 | https://github.com/huggingface/transformers/blob/main/LICENSE |
| timm | 1.0.28 | Apache-2.0 | https://github.com/huggingface/pytorch-image-models/blob/main/LICENSE |
| Ultralytics | 8.4.118 | AGPL-3.0 | https://github.com/ultralytics/ultralytics/blob/main/LICENSE |
| Matplotlib | 3.11.1 | Matplotlib License (PSF系) | https://matplotlib.org/stable/project/license.html |
| pytest | 9.1.1 | MIT | https://github.com/pytest-dev/pytest/blob/main/LICENSE |
| boto3 | 任意、論文実験では未使用 | Apache-2.0 | https://github.com/boto/boto3/blob/develop/LICENSE |

報告時のLinux/CUDA環境は `requirements/research-cu126-legacy.lock` に記録して
いるが、既知脆弱性を含むためサポート対象ではない。通常利用では上表の検証版を
使用する。各wheel／sdistに含まれるライセンス表示が正式な通知である。

### Ultralyticsに関する重要事項

`evaluator/adapters/yolo.py` と `experiments/generator/optimized.py` は、任意依存の
Ultralytics Python APIを実行時にimportする。Ultralyticsのコードと、確認対象の
YOLO26n／YOLOv8n重みにはAGPL-3.0表示がある。本リポジトリのPolyFormライセンスは、
Ultralyticsから付与される権利を置き換えたり拡張したりしない。

Ultralytics連携を含む結合・配布・ネットワーク利用にどの条件が適用されるか、
および商用ライセンスが必要かは、利用形態に応じてUltralyticsの正式条件を確認
すること。本プロジェクトから商用許諾を得るだけでは不十分である。

## 外部モデルと重み

| ID | 取得元 | 表示ライセンス | リポジトリでの配布 |
|---|---|---|---:|
| FasterRCNN_ResNet50_FPN_V2.COCO_V1 | torchvision | BSD-3-Clause（コード）、重みmetadata参照 | なし |
| facebook/detr-resnet-50 | Hugging Face / Meta | Apache-2.0（model card表示） | なし |
| yolo26n.pt | Ultralytics assets | checkpoint内AGPL-3.0表示 | なし |
| yolov8n.pt | Ultralytics assets | checkpoint内AGPL-3.0表示 | なし |

revision、URL、SHA-256、checkpoint metadataは `reproducibility/models.yaml` に
記録している。重みを公開アーカイブへ追加してはならない。

## データ

### Microsoft COCO 2017

COCO annotationは公式サイトでCreative Commons Attribution 4.0と案内される。
各画像はFlickr上の各権利者・ライセンスに従うため、annotationと画像の条件を
同一視しないこと。公式Terms of Use:
https://cocodataset.org/#termsofuse

このリポジトリはCOCO実画像、そこから生成したマスク、composite、人物contact
sheetを配布しない。利用者が公式URLから取得し、自身の責任で条件を確認する。
画像IDを含むローカル生成annotationも公開アーカイブには含めない。

### 手続き生成データ

`datasets.tools.make_synthetic` は本プロジェクトのオリジナル合成素材をローカル
生成する。生成済みデータはこのリポジトリに収録しない。適用可能な権利の範囲は
`LICENSE_SCOPE.md`に従う。

## コンテナ

`infra/docker/Dockerfile` はNVIDIA NGC PyTorchコンテナを参照するが、その
コンテナイメージ自体は本リポジトリで配布しない。取得・利用にはNVIDIA NGCの
条件が別途適用される: https://catalog.ngc.nvidia.com/orgs/nvidia/containers/pytorch
