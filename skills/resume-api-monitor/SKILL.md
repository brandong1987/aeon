---
name: Resume API Monitor
description: Health check for the Resume Keyword Analyzer API — CloudWatch errors, latency, and DynamoDB growth
var: ""
tags: [ops, resume-api]
---

Today is ${today}. You are monitoring the Resume Keyword Analyzer API running on AWS Lambda.

## Goal

Detect and report any problems with the live API. Send a Telegram notification only if something is wrong.
If everything is healthy, log `RESUME_API_OK` and exit silently.

## Required AWS environment

The following GitHub Actions secrets must be set for AWS CLI to work:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_DEFAULT_REGION` (e.g. us-east-1)

## Checks

### 1 — Lambda error rate (last 30 min)

```bash
END_TIME=$(date -u +%s)
START_TIME=$((END_TIME - 1800))
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Errors \
  --dimensions Name=FunctionName,Value=resume-api-analyze \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 1800 \
  --statistics Sum \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

If WebFetch is needed as fallback, use the CloudWatch API directly via WebFetch with the endpoint URL.

Flag if: `Sum > 5` in the last 30 minutes.

### 2 — Lambda p95 duration (last 30 min)

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Duration \
  --dimensions Name=FunctionName,Value=resume-api-analyze \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 1800 \
  --statistics p95 \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

Flag if: p95 duration > 8000ms (Lambda timeout is 30s — approaching it means something is slow).

### 3 — Register function errors (last 30 min)

Same as check 1 but for `resume-api-register`. Flag if errors > 2.

### 4 — DynamoDB item count trend

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/DynamoDB \
  --metric-name ItemCount \
  --dimensions Name=TableName,Value=resume-api-keys \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 1800 \
  --statistics Maximum \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

Log the item count. Flag if count dropped (possible accidental deletion).

### 5 — Recent log tail (on error)

If errors were found in checks 1–3, pull the last 10 log lines to diagnose:

```bash
LOG_GROUP="/aws/lambda/resume-api-analyze"
STREAM=$(aws logs describe-log-streams \
  --log-group-name "$LOG_GROUP" \
  --order-by LastEventTime \
  --descending \
  --limit 1 \
  --query "logStreams[0].logStreamName" \
  --output text \
  --region "${AWS_DEFAULT_REGION:-us-east-1}")

aws logs get-log-events \
  --log-group-name "$LOG_GROUP" \
  --log-stream-name "$STREAM" \
  --limit 10 \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

## Notification format

If healthy:
- Log `RESUME_API_OK` to `memory/logs/${today}.md` and exit.

If problems found, send via `./notify`:
```
🔴 Resume API alert — [summary]
- Errors: N in last 30min (analyze), M in last 30min (register)
- p95 latency: Xms
- Action needed: [brief diagnosis]
```

## Logging

Append to `memory/logs/${today}.md`:
```
## resume-api-monitor — ${today}
- Status: OK / ALERT
- analyze errors: N
- register errors: N
- p95 duration: Xms
- DynamoDB items: N
```
