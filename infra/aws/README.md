# infra/aws — Legacy研究構成の参照テンプレート

これらは過去の研究構成を説明する**非デプロイ用テンプレート**である。
エージェント (Planner/Runner) はAWSリソースを一切作成しない。
対応するDockerfileは既知脆弱性を含む報告時環境を再現するため、既定では
buildを停止する。通常運用・公開サービスへ使用してはならない。

## 構成 (研究仕様 §3)

- リージョン: `us-west-2`
- オーケストレーション: Step Functions (`stepfunctions.asl.json`)
- GPU 実験: AWS Batch (`batch-compute-environment.json`, `batch-job-definition.json`)
  - `g6.2xlarge`, GPU 1, vCPU 8, RAM 28 GiB, timeout 60 分, retry 1
  - ジョブコンテナはネットワーク遮断
- 入力・成果物: 暗号化 S3 (専用 KMS キー)
- 実験状態: DynamoDB / ログ: CloudWatch + S3
- 管理接続: Session Manager (22 番ポートは開けない)
- コスト制御: Batch maxvCpus=8 + ジョブ timeout + AWS Budgets Action

## ファイル

| ファイル | 内容 |
|---|---|
| `batch-compute-environment.json` | CE テンプレート (min/desired 0, max 8, On-Demand) |
| `batch-job-definition.json` | ジョブ定義 (GPU 1, timeout, retry, network none) |
| `stepfunctions.asl.json` | Plan→Gate→Batch(.sync)→Evaluate→Choice ループ |
| `iam-roles.json` | Planner/Scheduler/GPUJob/Evaluator/HumanAdmin のロール方針 |

## Legacy構成を隔離環境で確認する場合の記録

1. ECR に `infra/docker` のイメージを push し、digest を記録・固定
2. KMS キーと S3 バケット (暗号化) を作成
3. Batch CE/queue/job definition を作成
4. Step Functions ステートマシンを作成し、Batch `.sync` 連携を有効化
5. Budgets Action で上限超過時に Batch を停止
6. Bedrock 呼び出しログはテキストのみ有効化 (画像ログは無効)
