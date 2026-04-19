---
name: Resume API Weekly Report
description: Weekly revenue and usage report for the Resume Keyword Analyzer API
var: ""
tags: [ops, resume-api, revenue]
---

Today is ${today}. Generate the weekly performance report for the Resume Keyword Analyzer API.

## Goal

Pull usage and subscription data, compute revenue, and send a concise weekly summary via Telegram.

## Required AWS environment

- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`

## Data collection

### 1 — Total registered users and breakdown by plan

Scan the `resume-api-keys` DynamoDB table and count by plan + status:

```bash
aws dynamodb scan \
  --table-name resume-api-keys \
  --select COUNT \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

For plan breakdown, scan with filters:
```bash
# Active free
aws dynamodb scan \
  --table-name resume-api-keys \
  --filter-expression "#s = :s AND plan = :p" \
  --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":s":{"S":"active"},":p":{"S":"free"}}' \
  --select COUNT \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"

# Active pro (repeat for business)
```

### 2 — API call volume (last 7 days)

```bash
END_TIME=$(date -u +%s)
START_TIME=$((END_TIME - 604800))
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Invocations \
  --dimensions Name=FunctionName,Value=resume-api-analyze \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 604800 \
  --statistics Sum \
  --region "${AWS_DEFAULT_REGION:-us-east-1}"
```

### 3 — Error rate this week

Same query as above but `--metric-name Errors`. Compute error rate = errors / invocations.

### 4 — AWS cost estimate

```bash
END_DATE=$(date -u +%Y-%m-%d)
START_DATE=$(date -u -d "7 days ago" +%Y-%m-%d 2>/dev/null || date -u -v-7d +%Y-%m-%d)
aws ce get-cost-and-usage \
  --time-period "Start=${START_DATE},End=${END_DATE}" \
  --granularity WEEKLY \
  --metrics "UnblendedCost" \
  --filter '{"Dimensions":{"Key":"SERVICE","Values":["AWS Lambda","Amazon DynamoDB","Amazon API Gateway","Amazon CloudFront"]}}' \
  --region us-east-1
```

### 5 — Revenue calculation

Calculate estimated MRR:
- Pro subscribers × $9.99
- Business subscribers × $29.99
- Total MRR
- Subtract estimated AWS weekly cost × 4
- Net margin

## Report format

Send via `./notify`:
```
📊 Resume API — Weekly Report (week of ${today})

Users: N total (X free, Y pro, Z business)
API calls: N this week (error rate: X%)
Est. MRR: $XX.XX
AWS cost (7d): ~$X.XX
Net margin: ~$XX.XX

Top stat: [one interesting data point]
```

Keep it under 200 words. No headers, just the numbers.

## Logging

Write full report to `memory/topics/resume-api.md` (create or append).

Format:
```markdown
## Week of ${today}
- Total users: N (free: X, pro: Y, business: Z)
- API calls: N
- Error rate: X%
- Est. MRR: $XX
- AWS cost: $X
- Net margin: $XX
```

Also append a one-line summary to `memory/logs/${today}.md`.
