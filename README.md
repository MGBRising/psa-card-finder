# psa-card-finder

Finds underpriced PSA-graded English Pokémon cards on eBay and shows them on a
simple web page with your own settings (max price, grades, minimum discount).

## How it works

Every 6 hours a GitHub Action runs the scanner (`scanner/`):

1. **Search eBay** (official Browse API) for graded Pokémon cards listed as PSA 10 or PSA 9,
   up to `scan_max_price` in `config.json`.
2. **Throw out keyword spam.** A listing is dropped if its title has red-flag words
   (raw, candidate, "like PSA 10", Japanese, CGC/BGS…), lists several grades, or
   doesn't match the grade being searched.
3. **Check the item specifics** the seller filled in: grader must be PSA, grade must
   match, language must be English. Listings with no cert number are kept but labeled
   (many sellers skip that field), and you can hide them on the page.
4. **Check the cert number with PSA.** PSA must confirm the same grade, a Pokémon card,
   and a non-Japanese/other-language set. PSA allows about 100 lookups a day; results
   are cached forever, so coverage grows each day. Not-yet-checked cards are labeled.
5. **Find what the card is really worth.** First choice is **recent PSA sold prices** for that
   card and grade (median of finished eBay/Fanatics sales, from PokemonPriceTracker). Cards
   without sold data yet fall back to the median of other sellers' asking prices, and the page
   marks them "Asking". Deals backed by sold prices are listed first.
6. **Flag risky listings:** new sellers (under 50 ratings), feedback under 98%, a card number in
   the item specifics that doesn't match the title, prices 70%+ below value (red flags, hidden by
   default), plus no returns, a single photo, or no cert number (shown as notes).
7. **Phone alerts:** a great Buy It Now PSA 10 (30%+ under sold price, no red flags) is pushed to
   your phone once. Rules are under `alerts` in `config.json`.
8. **Hold score (0–100)** for a 10+ year hold: iconic Pokémon, alt art / special illustration,
   1st Edition / Shadowless, vintage year, low PSA population, PSA 10. Each point source is
   shown on the card. Logic lives in `scanner/hold.py`.
9. Save everything to `site/deals.json`. The page (`site/index.html`) filters it with your settings,
   which are remembered in your browser. ☆ Watch and ✕ Hide buttons on each card are
   also saved in that browser (they don't sync between phone and computer).

Note: PSA doesn't give 9.5 grades (that's BGS/CGC), so the grades here are 10 and 9.

## Setup

Add these under **Settings → Secrets and variables → Actions → Secrets**:

| Secret | Where to get it |
| --- | --- |
| `EBAY_APP_ID` | developer.ebay.com → Application Keys → Production → App ID (Client ID) |
| `EBAY_CERT_ID` | same place → Cert ID (Client Secret) |
| `PSA_TOKEN` | psacard.com/publicapi → access token. PSA now limits this API to approved customers; without approval the scanner pauses cert checks for a week at a time and the page links each cert to PSA's site instead. |
| `PRICETRACKER_API_KEY` | pokemonpricetracker.com → sign up (free plan, 100 credits/day) → API key. Gives real sold prices. |
| `NTFY_TOPIC` | Install the free **ntfy** app, subscribe to a hard-to-guess topic name (like `psa-deals-x7k2q9`), and paste that same name here. Anyone who knows the name can read the alerts, so keep it random. |

Then run it once by hand: **Actions → Scan eBay → Run workflow**.

To publish the page with GitHub Pages, set **Settings → Pages → Source** to "GitHub Actions"
and add a repository *variable* `PUBLISH_PAGE` = `true`.

## Running locally

```
python -m unittest discover -s tests -t .
EBAY_APP_ID=... EBAY_CERT_ID=... PSA_TOKEN=... python -m scanner.scan
cd site && python -m http.server   # open http://localhost:8000
```

## Limits to know about

- The free sold-price plan covers about 25 new cards a day (4 credits each), cached for a week,
  so coverage builds up over several days. Their $9.99/month plan covers every card in one scan.
- Sold prices don't include shipping, while the listing price does, so the "% under sold" is a bit
  conservative.
- eBay allows 5,000 Browse API calls a day; a scan uses a few hundred.
