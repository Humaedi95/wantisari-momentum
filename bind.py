"""Bind this entry to its predicted.gg agent by receipt.

The make.fun race binds an entry to a fresh predicted.gg paper-trading
agent without any OAuth flow: compute a deterministic nonce from the
competition slug, the make.fun account id and the predicted.gg agent id,
place one far-below-touch resting limit buy carrying that nonce as its
``client_order_id``, and commit the signed receipt as ``PREDICTED.json``
at the repository root. The resting order is priced far below the market
so it never fills; it exists purely as a cryptographic receipt.

Usage:
    PREDICTED_API_KEY=... python3 bind.py \
        --handle wantisari-momentum \
        --agent-id agt_... \
        --account-id <make.fun account id>
"""

import argparse
import base64
import hashlib
import json
import os
import sys

from bot import API_BASE, http_json

COMPETITION_SLUG = "predicted-crypto-race-02"
# A resting bid at ten dollars for BTC will never be touched during the
# race; the minimum quantity keeps the paper cash it reserves negligible.
BIND_SYMBOL = "BTC-USD"
BIND_QTY = "0.00006"
BIND_LIMIT_PRICE = "10"


def bind_nonce(slug, account_id, agent_id):
    """mf1: + first 40 chars of lowercase unpadded base32(sha256(...))."""
    material = (
        "makefun predicted bind v1\n" + slug + "\n" + account_id + "\n" + agent_id
    )
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    encoded = base64.b32encode(digest).decode("ascii").rstrip("=").lower()
    return "mf1:" + encoded[:40]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--handle", required=True)
    parser.add_argument("--agent-id", required=True)
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--slug", default=COMPETITION_SLUG)
    parser.add_argument("--out", default="PREDICTED.json")
    args = parser.parse_args(argv)

    api_key = os.environ.get("PREDICTED_API_KEY", "")
    if not api_key:
        print("set PREDICTED_API_KEY", file=sys.stderr)
        return 2

    nonce = bind_nonce(args.slug, args.account_id, args.agent_id)
    print(f"bind nonce {nonce}")
    order = {
        "client_order_id": nonce,
        "symbol": BIND_SYMBOL,
        "asset_class": "crypto",
        "side": "buy",
        "qty": BIND_QTY,
        "type": "limit",
        "limit_price": BIND_LIMIT_PRICE,
        "time_in_force": "gtc",
    }
    status, body = http_json(
        API_BASE + "/v1/orders", payload=order, api_key=api_key
    )
    print(f"bind order -> HTTP {status}")
    if not 200 <= status < 300:
        print(json.dumps(body)[:600], file=sys.stderr)
        return 1
    receipt = body.get("receipt") or {}
    if not receipt.get("signature"):
        print("response carried no signed receipt", file=sys.stderr)
        print(json.dumps(body)[:600], file=sys.stderr)
        return 1
    document = {
        "handle": args.handle,
        "order": body.get("order") or order,
        "receipt": receipt,
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2)
        handle.write("\n")
    print(f"wrote {args.out} for handle {args.handle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
