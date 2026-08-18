# infra/aws — Reference Templates for the Legacy Research Configuration

- English (primary) / [日本語](#日本語)

These are **non-deployable templates** that document a historical research
configuration. The agent (Planner/Runner) does not create any AWS resources.
The corresponding Dockerfile reproduces a reported environment with known
vulnerabilities and therefore stops builds by default. Do not use it for normal
operations or public services.

## Architecture (research specification §3)

- Region: `us-west-2`
- Orchestration: Step Functions (`stepfunctions.asl.json`)
- GPU experiments: AWS Batch (`batch-compute-environment.json`,
  `batch-job-definition.json`)
  - `g6.2xlarge`, 1 GPU, 8 vCPUs, 28 GiB RAM, 60-minute timeout, 1 retry
  - The job container has no network access
- Inputs and artifacts: encrypted S3 with a dedicated KMS key
- Experiment state: DynamoDB; logs: CloudWatch and S3
- Administrative access: Session Manager; do not open port 22
- Cost controls: Batch `maxvCpus=8`, job timeout, and AWS Budgets Action

## Files

| File | Purpose |
|---|---|
| `batch-compute-environment.json` | Compute-environment template (min/desired 0, max 8, On-Demand) |
| `batch-job-definition.json` | Job definition (1 GPU, timeout, retry, no network) |
| `stepfunctions.asl.json` | Plan → Gate → Batch (`.sync`) → Evaluate → Choice loop |
| `iam-roles.json` | Role policies for Planner, Scheduler, GPUJob, Evaluator, and HumanAdmin |

## Records required when reviewing the legacy configuration in isolation

1. Push the `infra/docker` image to ECR and record and pin its digest.
2. Create a KMS key and an encrypted S3 bucket.
3. Create the Batch compute environment, queue, and job definition.
4. Create the Step Functions state machine and enable Batch `.sync`
   integration.
5. Configure a Budgets Action to stop Batch when the limit is exceeded.
6. Enable text-only Bedrock invocation logs; keep image logging disabled.

---

# 日本語

## Legacy研究構成の参照テンプレート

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
