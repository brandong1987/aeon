# Resume API — Topic File

## What it is
A serverless ATS keyword analyzer API. Accepts a job description + resume, returns a match score, missing keywords, and recommendations. Deployed on AWS (Lambda + API Gateway + DynamoDB + S3/CloudFront). Monetized via Stripe.

## Status
- **Build:** Complete (2026-04-19)
- **Deploy:** Pending (needs SSM params + GitHub secrets)
- **Live URL:** TBD after first deploy

## Architecture
| Component | Service | Notes |
|-----------|---------|-------|
| Analyze endpoint | Lambda (Python 3.12) | Uses Claude Haiku |
| Register endpoint | Lambda (Python 3.12) | Creates free-tier API keys |
| Stripe webhook | Lambda (Python 3.12) | Provisions paid keys |
| API Gateway | HTTP API | No built-in auth (Lambda handles it) |
| Key storage | DynamoDB | `resume-api-keys` table |
| Landing page | S3 + CloudFront | Static HTML |

## Pricing tiers
| Plan | Price | Calls/mo |
|------|-------|----------|
| Free | $0 | 50 |
| Pro | $9.99 | 500 |
| Business | $29.99 | Unlimited |

## Pre-launch checklist
- [ ] Set 5 SSM parameters (see `infra/resume-api/deploy.sh` header)
- [ ] Add GitHub secrets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`
- [ ] Run `resume-api-deploy` via workflow_dispatch
- [ ] Create Stripe products + set price SSM params
- [ ] Update Stripe checkout links in `landing/index.html`
- [ ] Verify /register and /analyze endpoints work
- [ ] Submit to RapidAPI marketplace

## Weekly metrics (populated by resume-api-report)
<!-- appended weekly by Aeon -->
