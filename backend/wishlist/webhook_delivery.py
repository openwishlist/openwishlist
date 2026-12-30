import hashlib
import hmac
import json
import logging

import requests

logger = logging.getLogger(__name__)


def deliver_list_webhook(webhook, payload):
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    signature = hmac.new(webhook.secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    try:
        response = requests.post(
            webhook.url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "OpenWishlist-Webhooks/1.0",
                "X-OpenWishlist-Event": payload["event"],
                "X-OpenWishlist-Signature": f"sha256={signature}",
            },
            timeout=5,
            allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            logger.error(
                "Webhook %s for list %s returned HTTP %s",
                webhook.uuid,
                webhook.list_id,
                response.status_code,
            )
    except requests.exceptions.RequestException:
        logger.exception("Could not deliver webhook %s for list %s", webhook.uuid, webhook.list_id)

