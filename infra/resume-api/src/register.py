import json
import os
import re
import secrets
import boto3
from datetime import datetime, timezone

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["KEYS_TABLE"])

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
FREE_LIMIT = 50


def handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
        email = (body.get("email") or "").strip().lower()

        if not email or not EMAIL_RE.match(email):
            return _resp(400, {"error": "Valid email address required."})

        existing = _find_by_email(email)
        if existing:
            return _resp(409, {
                "error": "An API key already exists for this email.",
                "hint": "Check your inbox for your original key.",
            })

        api_key = f"rka_free_{secrets.token_urlsafe(24)}"
        now = datetime.now(timezone.utc).isoformat()

        table.put_item(Item={
            "api_key": api_key,
            "email": email,
            "plan": "free",
            "status": "active",
            "usage": {},
            "created_at": now,
            "updated_at": now,
        })

        return _resp(201, {
            "api_key": api_key,
            "plan": "free",
            "monthly_limit": FREE_LIMIT,
            "message": f"API key created. You have {FREE_LIMIT} calls/month on the free plan.",
            "docs": "https://resumeapi.dev/docs",
        })

    except json.JSONDecodeError:
        return _resp(400, {"error": "Invalid JSON body."})
    except Exception as e:
        print(f"Register error: {e}")
        return _resp(500, {"error": "Internal server error."})


def _find_by_email(email: str) -> dict | None:
    resp = table.scan(
        FilterExpression="email = :e",
        ExpressionAttributeValues={":e": email},
        Limit=1,
    )
    items = resp.get("Items", [])
    return items[0] if items else None


def _resp(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
