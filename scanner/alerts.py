"""Phone alerts through ntfy (ntfy.sh): free, no account needed.

Install the ntfy app, subscribe to your private topic name, and put the
same name in the NTFY_TOPIC secret. Each great Buy It Now deal is sent once.
"""

import json
import time
import urllib.request

NTFY = "https://ntfy.sh/"
FORGET_AFTER = 14 * 86400


def worth_alerting(deal, rules):
    if deal["buying"] != "buy_now":
        return False
    if deal["grade"] not in rules.get("grades", ["10"]):
        return False
    if deal["total"] > rules.get("max_price", 150):
        return False
    if rules.get("need_sold_price", True) and deal.get("value_source") != "sold":
        return False
    if (deal.get("discount") or 0) < rules.get("min_discount", 0.3):
        return False
    if any(r["level"] == "high" for r in deal.get("risks") or []):
        return False
    return True


def message(deal):
    pct = round(deal["discount"] * 100)
    name = deal.get("card") or deal["title"]
    basis = "sold" if deal.get("value_source") == "sold" else "asking"
    return {
        "title": f"PSA {deal['grade']} deal: ${deal['total']:.2f} ({pct}% under {basis})",
        "message": f"{name}\nTypical {basis} price ${deal['market']:.2f}. Tap to open on eBay.",
        "click": deal["url"],
        "tags": ["moneybag"],
        "priority": 4 if pct >= 40 else 3,
    }


def send_alerts(deals, cache, topic, rules, post=None):
    """Send new alerts and remember them. Returns how many were sent."""
    post = post or _post
    sent_log = cache.setdefault("alerted", {})
    now = time.time()
    for k in [k for k, t in sent_log.items() if now - t > FORGET_AFTER]:
        del sent_log[k]
    sent = 0
    for d in deals:
        if sent >= rules.get("max_per_scan", 5):
            break
        if d["id"] in sent_log or not worth_alerting(d, rules):
            continue
        try:
            post({"topic": topic, **message(d)})
        except Exception as e:  # an alert hiccup should never break the scan
            print(f"  Couldn't send phone alert: {e}")
            break
        sent_log[d["id"]] = now
        sent += 1
    return sent


def _post(payload):
    req = urllib.request.Request(NTFY, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()
