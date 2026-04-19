"""
Stripe webhook handler — provisions/deprovisions API keys based on subscription events.

Handled events:
  checkout.session.completed    → create active API key for new subscriber
  customer.subscription.updated → sync plan tier on upgrade/downgrade
  customer.subscription.deleted → deactivate API key on cancellation
"""
import json
import os
import secrets
import boto3
from boto3.dynamodb.conditions import Attr
from datetime import datetime, timezone
import stripe

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["KEYS_TABLE"])

stripe.api_key = os.environ["STRIPE_SECRET_KEY"]


def handler(event, context):
    payload = event.get("body") or ""
    sig = (event.get("headers") or {}).get("stripe-signature", "")

    try:
        stripe_event = stripe.Webhook.construct_event(
            payload.encode("utf-8") if isinstance(payload, str) else payload,
            sig,
            os.environ["STRIPE_WEBHOOK_SECRET"],
        )
    except stripe.error.SignatureVerificationError:
        print("Invalid Stripe signature")
        return {"statusCode": 400, "body": "Invalid signature"}

    etype = stripe_event["type"]
    obj = stripe_event["data"]["object"]

    if etype == "checkout.session.completed":
        _on_checkout_complete(obj)
    elif etype == "customer.subscription.updated":
        _on_subscription_updated(obj)
    elif etype == "customer.subscription.deleted":
        _on_subscription_deleted(obj)
    else:
        print(f"Unhandled event: {etype}")

    return {"statusCode": 200, "body": "OK"}


def _price_to_plan(price_id: str) -> str:
    if price_id == os.environ.get("STRIPE_PRICE_BUSINESS"):
        return "business"
    if price_id == os.environ.get("STRIPE_PRICE_PRO"):
        return "pro"
    return "pro"


def _on_checkout_complete(session: dict):
    customer_id = session.get("customer")
    subscription_id = session.get("subscription")
    email = (session.get("customer_details") or {}).get("email", "")

    sub = stripe.Subscription.retrieve(subscription_id)
    price_id = sub["items"]["data"][0]["price"]["id"]
    plan = _price_to_plan(price_id)

    api_key = f"rka_{secrets.token_urlsafe(32)}"
    now = datetime.now(timezone.utc).isoformat()

    table.put_item(Item={
        "api_key": api_key,
        "email": email,
        "customer_id": customer_id,
        "subscription_id": subscription_id,
        "plan": plan,
        "status": "active",
        "usage": {},
        "created_at": now,
        "updated_at": now,
    })
    print(f"Created API key for {email}: plan={plan}")


def _on_subscription_updated(subscription: dict):
    customer_id = subscription["customer"]
    price_id = subscription["items"]["data"][0]["price"]["id"]
    plan = _price_to_plan(price_id)
    status = "active" if subscription["status"] == "active" else "inactive"
    _update_keys_by_customer(customer_id, plan=plan, status=status)


def _on_subscription_deleted(subscription: dict):
    _update_keys_by_customer(subscription["customer"], status="inactive")


def _update_keys_by_customer(customer_id: str, plan: str | None = None, status: str = "inactive"):
    resp = table.scan(FilterExpression=Attr("customer_id").eq(customer_id))
    now = datetime.now(timezone.utc).isoformat()

    for item in resp.get("Items", []):
        expr = "SET #s = :s, updated_at = :now"
        names = {"#s": "status"}
        vals = {":s": status, ":now": now}

        if plan:
            expr += ", plan = :p"
            vals[":p"] = plan

        table.update_item(
            Key={"api_key": item["api_key"]},
            UpdateExpression=expr,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=vals,
        )
    print(f"Updated {len(resp.get('Items', []))} keys for customer {customer_id}: status={status}")
