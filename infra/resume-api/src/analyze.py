import json
import os
import boto3
from datetime import datetime, timezone
from decimal import Decimal
import anthropic

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["KEYS_TABLE"])

PLAN_LIMITS = {
    "free": 50,
    "pro": 500,
    "business": -1,
}

_anthropic_client = None


def _client() -> anthropic.Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _anthropic_client


def handler(event, context):
    try:
        api_key = _extract_api_key(event)
        if not api_key:
            return _resp(401, {"error": "Missing API key. Include X-API-Key header."})

        key_item = _get_key(api_key)
        if not key_item:
            return _resp(401, {"error": "Invalid API key."})

        if key_item.get("status") != "active":
            return _resp(403, {"error": "API key inactive. Check your subscription at https://resumeapi.dev/#pricing"})

        plan = key_item.get("plan", "free")
        limit = PLAN_LIMITS.get(plan, 50)
        month_key = datetime.now(timezone.utc).strftime("%Y-%m")
        usage = key_item.get("usage", {})
        calls_used = int(usage.get(month_key, 0))

        if limit != -1 and calls_used >= limit:
            return _resp(429, {
                "error": "Monthly call limit reached.",
                "plan": plan,
                "limit": limit,
                "used": calls_used,
                "resets": f"{datetime.now(timezone.utc).strftime('%Y-%m')}-01T00:00:00Z",
                "upgrade_url": "https://resumeapi.dev/#pricing",
            })

        body = json.loads(event.get("body") or "{}")
        jd = (body.get("job_description") or "").strip()
        resume = (body.get("resume_text") or "").strip()

        if not jd or not resume:
            return _resp(400, {"error": "Both job_description and resume_text are required."})

        if len(jd) > 12000 or len(resume) > 12000:
            return _resp(400, {"error": "Text too long. Max 12,000 characters each."})

        result = _analyze(jd, resume)
        _increment_usage(api_key, month_key)

        result["meta"] = {
            "plan": plan,
            "calls_used": calls_used + 1,
            "calls_limit": limit if limit != -1 else "unlimited",
        }
        return _resp(200, result)

    except json.JSONDecodeError:
        return _resp(400, {"error": "Invalid JSON body."})
    except anthropic.APIError as e:
        print(f"Anthropic error: {e}")
        return _resp(502, {"error": "Analysis service temporarily unavailable."})
    except Exception as e:
        print(f"Unexpected error: {e}")
        return _resp(500, {"error": "Internal server error."})


def _analyze(job_description: str, resume_text: str) -> dict:
    prompt = f"""You are an expert ATS (Applicant Tracking System) and resume analyst.

Analyze the resume against the job description and return a JSON object with EXACTLY these fields:
- "match_score": integer 0-100 (overall match percentage)
- "ats_score": integer 0-100 (ATS compatibility — formatting, standard sections, keyword density)
- "matched_keywords": list of strings (important keywords/skills present in both)
- "missing_keywords": list of strings (important keywords from job description not found in resume)
- "strengths": list of 2-3 strings (what the resume does well for this role)
- "recommendations": list of 3-5 strings (specific, actionable improvements)
- "summary": string (2-3 sentence overall assessment)

JOB DESCRIPTION:
{job_description}

RESUME:
{resume_text}

Return only valid JSON. No markdown fences, no explanation."""

    message = _client().messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    return json.loads(raw)


def _extract_api_key(event: dict) -> str | None:
    headers = event.get("headers") or {}
    return (
        headers.get("x-api-key")
        or headers.get("X-API-Key")
        or (event.get("queryStringParameters") or {}).get("api_key")
    )


def _get_key(api_key: str) -> dict | None:
    resp = table.get_item(Key={"api_key": api_key})
    return resp.get("Item")


def _increment_usage(api_key: str, month_key: str):
    table.update_item(
        Key={"api_key": api_key},
        UpdateExpression=(
            "SET #u.#m = if_not_exists(#u.#m, :zero) + :one, "
            "updated_at = :now"
        ),
        ExpressionAttributeNames={"#u": "usage", "#m": month_key},
        ExpressionAttributeValues={
            ":one": Decimal("1"),
            ":zero": Decimal("0"),
            ":now": datetime.now(timezone.utc).isoformat(),
        },
    )


def _resp(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
