"""Recent PSA sold prices from PokemonPriceTracker (pokemonpricetracker.com).

Their API pulls finished eBay (and Fanatics Collect) sales and groups them by
grade, so we can compare a listing to what PSA 10s and 9s actually sold for,
not to what other sellers are asking.

Free plan: 100 credits a day. A lookup costs 1 credit per card returned
(billed on `limit`) plus 1 per card for the eBay sales data, so a limit-2
lookup costs 4 credits. Results are cached for a week, so the number of
cards with sold prices grows every day. Daily credits reset at 00:00 UTC.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.pokemonpricetracker.com/api/v2/cards"


class SoldLimitReached(Exception):
    pass


class SoldAuthError(Exception):
    pass


def _num(v):
    if isinstance(v, dict):
        v = v.get("price", v.get("value"))
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _norm_number(n):
    n = re.sub(r"[^a-z0-9/]", "", str(n or "").lower()).split("/")[0]
    m = re.match(r"([a-z]*)0*(\d+)$", n)
    return (m.group(1) + m.group(2)) if m else n


def grade_stats(card, grade):
    """Sold stats for one PSA grade from a PokemonPriceTracker card, or None.

    Returns {"price", "count"}: price is the median sale price (no shipping).
    """
    ebay = card.get("ebay") or {}
    key = f"psa{grade}"
    g = (ebay.get("salesByGrade") or {}).get(key) or ebay.get(key) or {}
    if not isinstance(g, dict):
        return None
    price = (_num(g.get("medianPrice")) or _num(g.get("smartMarketPrice"))
             or _num(g.get("averagePrice")) or _num(g.get("avg")))
    try:
        count = int(g.get("count") or 0)
    except (TypeError, ValueError):
        count = 0
    if not price:
        return None
    return {"price": round(price, 2), "count": count}


def matches(card, number, title):
    """True if an API card is the same card as the listing: same number, and its name is in the title."""
    num = card.get("cardNumber") or card.get("number") or card.get("card_number")
    if not num or _norm_number(num) != number:
        return False
    name = re.sub(r"[^a-z0-9 ]", " ", (card.get("name") or "").lower()).split()
    t = re.sub(r"[^a-z0-9 ]", " ", (title or "").lower())
    words = [w for w in name if w not in {"ex", "gx", "v", "vmax", "vstar"}] or name
    return bool(words) and all(re.search(rf"\b{re.escape(w)}\b", t) for w in words[:2])


class SoldClient:
    def __init__(self, api_key, limit=2):
        self.api_key = api_key.strip()
        self.limit = limit
        self.calls = 0
        self.credits_left = None  # from the X-RateLimit-Daily-Remaining header

    def cost(self):
        return self.limit * 2

    def search(self, query):
        params = {"search": query, "limit": self.limit, "includeEbay": "true", "language": "english"}
        req = urllib.request.Request(
            API + "?" + urllib.parse.urlencode(params),
            headers={"Authorization": f"Bearer {self.api_key}", "Accept": "application/json",
                     "User-Agent": "psa-card-finder/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                self.calls += 1
                left = resp.headers.get("X-RateLimit-Daily-Remaining")
                if left is not None and left.strip().lstrip("-").isdigit():
                    self.credits_left = int(left)
                body = json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise SoldLimitReached() from e
            if e.code in (401, 403):
                raise SoldAuthError(f"PokemonPriceTracker returned {e.code}: "
                                    f"{e.read().decode(errors='replace')[:200]}") from e
            if e.code in (400, 404):
                return []
            raise
        data = body.get("data") if isinstance(body, dict) else body
        if isinstance(data, dict):
            data = [data]
        return data or []

    def lookup(self, query, number, title, grade):
        """Sold stats for the listing's card and grade, or None if no confident match."""
        for card in self.search(query):
            if matches(card, number, title):
                return grade_stats(card, grade)
        return None
