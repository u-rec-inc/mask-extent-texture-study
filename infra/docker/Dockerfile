# LEGACY GPU再現環境。既知脆弱性を含むため通常運用・公開サービスへ使用しない。
# 明示的なbuild argなしではbuildを停止する。詳細はSECURITY.mdを参照。
FROM nvcr.io/nvidia/pytorch:25.06-py3@sha256:3cb18e2c438db8af2d3a659ca27fac5da328640261c38c48a34edcd223c38af9

ARG ALLOW_LEGACY_RESEARCH_ENV=0
RUN test "$ALLOW_LEGACY_RESEARCH_ENV" = "1"

WORKDIR /opt/urec
COPY pyproject.toml ./
COPY README.md LICENSE NOTICE THIRD_PARTY_NOTICES.md LICENSE_SCOPE.md ./
COPY LICENSES/ LICENSES/
COPY requirements/ requirements/
COPY agent/ agent/
COPY governance/ governance/
COPY experiments/ experiments/
COPY evaluator/ evaluator/
COPY datasets/ datasets/
COPY research_charter.yaml ./
RUN python -m pip install --no-cache-dir --upgrade \
      pip==26.2.1 setuptools==78.1.0 && \
    python -m pip install --no-cache-dir \
      --extra-index-url https://download.pytorch.org/whl/cu126 \
      -r requirements/research-cu126-legacy.lock && \
    python -m pip install --no-cache-dir --no-deps -e .
