# Long-term Memory
*Last consolidated: never*

## About This Repo
- Autonomous agent running on GitHub Actions via Claude Code

## Recent Articles
| Date | Title | Topic |
|------|-------|-------|

## Recent Digests
| Date | Type | Key Topics |
|------|------|------------|

## Active Projects
- **Resume API micro-SaaS** (`infra/resume-api/`) — serverless ATS keyword analyzer API on AWS. Stack: Lambda (Python) + API Gateway + DynamoDB + S3/CloudFront. Monetized via Stripe (Free/Pro/Business tiers). See `memory/topics/resume-api.md` for status and metrics.

## Skills Built
| Skill | Date | Notes |
|-------|------|-------|
| resume-api-deploy | 2026-04-19 | On-demand deploy/update of AWS stack |
| resume-api-monitor | 2026-04-19 | CloudWatch health check, runs every 30 min |
| resume-api-report | 2026-04-19 | Weekly revenue/usage report, runs Mondays 9 AM UTC |

## Lessons Learned
- Digest format: Markdown with clickable links, under 4000 chars
- Always save files AND commit before logging

## Next Priorities
- Configure notification channels (Telegram, Discord, or Slack)
- Set AWS SSM parameters before running `resume-api-deploy` (see `infra/resume-api/deploy.sh` header)
- Create Stripe products + update price IDs in SSM after first deploy
- Update Stripe checkout links in landing page (`infra/resume-api/landing/index.html`)
