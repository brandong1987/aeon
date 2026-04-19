---
name: Resume API Deploy
description: Deploy or update the Resume Keyword Analyzer API stack on AWS
var: ""
tags: [ops, resume-api, deploy]
---

> **${var}** — What to do. Options: `deploy` (full deploy), `update-lambda` (code only), `upload-landing` (landing page only), `status` (show stack status). Defaults to `deploy` if empty.

Today is ${today}. You are deploying the Resume Keyword Analyzer API.

## Required environment

GitHub Actions secrets needed:
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`
- SSM parameters must exist (see comments in `infra/resume-api/deploy.sh`)

## Tasks by var value

### `deploy` or empty — full stack deploy

```bash
cd infra/resume-api
chmod +x deploy.sh
DEPLOY_LANDING=true ./deploy.sh --landing
```

Watch for errors. If `sam build` fails, check `src/requirements.txt` and Lambda handler syntax.

After deploy, capture the `ApiEndpoint` output and save it to `memory/topics/resume-api.md`.

### `update-lambda` — hot-update Lambda code only (faster, no CFN changeset)

```bash
cd infra/resume-api
sam build --template template.yaml --build-dir .aws-sam/build

# Update analyze function
aws lambda update-function-code \
  --function-name resume-api-analyze \
  --zip-file fileb://.aws-sam/build/AnalyzeFunction/AnalyzeFunction.zip \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"

# Update register function
aws lambda update-function-code \
  --function-name resume-api-register \
  --zip-file fileb://.aws-sam/build/RegisterFunction/RegisterFunction.zip \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"

# Update webhook function
aws lambda update-function-code \
  --function-name resume-api-webhook \
  --zip-file fileb://.aws-sam/build/WebhookFunction/WebhookFunction.zip \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

### `upload-landing` — push landing page to S3

```bash
LANDING_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name resume-api \
  --query "Stacks[0].Outputs[?OutputKey=='LandingBucketName'].OutputValue" \
  --output text \
  --region "${AWS_DEFAULT_REGION:-us-east-1}")

aws s3 cp infra/resume-api/landing/index.html \
  "s3://${LANDING_BUCKET}/index.html" \
  --content-type "text/html" \
  --cache-control "public, max-age=300"

echo "Landing page uploaded to s3://${LANDING_BUCKET}"
```

### `status` — show current stack state

```bash
aws cloudformation describe-stacks \
  --stack-name resume-api \
  --query "Stacks[0].{Status:StackStatus,Updated:LastUpdatedTime,Outputs:Outputs}" \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

## After deploy

1. Test the API endpoint:
   ```bash
   API_URL=$(aws cloudformation describe-stacks \
     --stack-name resume-api \
     --query "Stacks[0].Outputs[?OutputKey=='ApiEndpoint'].OutputValue" \
     --output text)
   
   # Register a test user
   curl -s -X POST "${API_URL}/register" \
     -H "Content-Type: application/json" \
     -d '{"email":"test@example.com"}'
   ```

2. Save outputs to memory:
   - Write `ApiEndpoint` and `CloudFrontUrl` to `memory/topics/resume-api.md`

3. Notify:
   ```
   ./notify "Resume API deployed ✓ — endpoint: ${API_URL}"
   ```

4. Log to `memory/logs/${today}.md`.

## On failure

- If SAM deploy fails with `ROLLBACK_COMPLETE`, delete the failed stack first:
  `aws cloudformation delete-stack --stack-name resume-api`
- If SSM parameters are missing, list what's needed from the `deploy.sh` header comments.
- Report the error and remediation steps via `./notify`.
