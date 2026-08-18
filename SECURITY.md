# Security Policy

## Reporting

脆弱性、秘密情報、個人情報または公開物への不適切なファイル混入を発見した
場合は、公開Issueへ詳細を書かず、GitHubのPrivate vulnerability reporting
（有効な場合）から報告してください。利用できない場合は、機密情報を含めずに
Issueで非公開連絡方法を依頼してください。

## Supported version

セキュリティ修正は原則として最新の `main` と最新リリースだけを対象とします。
モデル重み、COCO画像、生成composite、run結果、論文、ローカル台帳は公式リリースに含めません。
公開アーカイブは `scripts/make_release.py` で作成してください。

## 依存関係の基準

通常利用とCIでサポートする検証基準は、Python 3.12、setuptools 83.0.0、
PyTorch 2.13.0、torchvision 0.28.0、Transformers 5.5.0です。固定したDETR
artifactのSHA-256照合、モデルload、CPU推論およびテストスイートを確認しています。
CIではインストール環境に加え、`requirements/security-baseline.txt`のsuffixなし
バージョンも監査し、CPU/CUDA固有suffixによるadvisory検査のskipを防ぎます。

`requirements/research-cu126-legacy.lock` は報告時環境の記録であり、サポート
対象のruntimeではありません。ここに固定された古いPyTorch、Transformers、
setuptoolsには既知のsecurity advisoryがあります。使用する場合は、ネットワークを
遮断した一時環境で、manifestとhashが一致する入力だけを扱い、資格情報を渡さないで
ください。公開サービス、共有サーバ、未知のcheckpointやmodel repositoryには
使用しないでください。

安全版でも、外部のモデル設定やcheckpointは実行可能コンテンツとして扱い、取得元、
revision、hashを検証してください。報告時環境と安全版では数値出力が完全一致しないため、
安全版で新たに評価する場合は閾値とbaselineを再生成してください。
