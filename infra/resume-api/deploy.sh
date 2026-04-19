#!/usr/bin/env bash
# deploy.sh — Build and deploy the Resume API stack to AWS
#
# Prerequisites (run once before first deploy):
#   aws ssm put-parameter --name /resume-api/anthropic-api-key  --value "sk-ant-..." --type SecureString
#   aws ssm put-parameter --name /resume-api/stripe-secret-key  --value "sk_live_..." --type SecureString
#   aws ssm put-parameter --name /resume-api/stripe-webhook-secret --value "whsec_..." --type SecureString
#   aws ssm put-parameter --name /resume-api/stripe-price-pro     --value "price_..." --type SecureString
#   aws ssm put-parameter --name /resume-api/stripe-price-business --value "price_..." --type SecureString
#
# Usage:
#   ./deploy.sh              # deploy stack
#   ./deploy.sh --landing    # also upload landing page to S3

set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_NAME="resume-api"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"
S3_BUCKET="${DEPLOY_BUCKET:-resume-api-sam-artifacts-$(aws sts get-caller-identity --query Account --output text)}"

log() { echo "[deploy] $*"; }
die() { echo "[error] $*" >&2; exit 1; }

command -v sam  >/dev/null || die "AWS SAM CLI not found. Install: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
command -v aws  >/dev/null || die "AWS CLI not found."

# ── Create SAM artifact bucket if needed ───────────────────────────────────────
if ! aws s3 ls "s3://${S3_BUCKET}" 2>/dev/null; then
  log "Creating SAM artifact bucket: ${S3_BUCKET}"
  if [ "$REGION" = "us-east-1" ]; then
    aws s3 mb "s3://${S3_BUCKET}"
  else
    aws s3 mb "s3://${S3_BUCKET}" --region "$REGION"
  fi
fi

# ── Build ──────────────────────────────────────────────────────────────────────
log "Building Lambda packages..."
cd "$DIR"
sam build --template template.yaml --build-dir .aws-sam/build

# ── Deploy ─────────────────────────────────────────────────────────────────────
log "Deploying stack: ${STACK_NAME} → ${REGION}"
sam deploy \
  --template-file .aws-sam/build/template.yaml \
  --stack-name "$STACK_NAME" \
  --s3-bucket "$S3_BUCKET" \
  --capabilities CAPABILITY_IAM \
  --region "$REGION" \
  --no-fail-on-empty-changeset

# ── Capture outputs ────────────────────────────────────────────────────────────
log "Stack outputs:"
aws cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --region "$REGION" \
  --query "Stacks[0].Outputs[*].[OutputKey,OutputValue]" \
  --output table

LANDING_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --region "$REGION" \
  --query "Stacks[0].Outputs[?OutputKey=='LandingBucketName'].OutputValue" \
  --output text)

# ── Upload landing page ────────────────────────────────────────────────────────
if [[ "${1:-}" == "--landing" ]] || [[ "${DEPLOY_LANDING:-}" == "true" ]]; then
  log "Uploading landing page to s3://${LANDING_BUCKET}/"
  aws s3 cp "$DIR/landing/index.html" "s3://${LANDING_BUCKET}/index.html" \
    --content-type "text/html" \
    --cache-control "public, max-age=300"
  log "Landing page live."
fi

log "Deploy complete."
