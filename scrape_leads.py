#!/usr/bin/env python3
"""
Z Tracker — zone lead scrape (Bradford / Tottenham / Angus / Barrie / Newmarket, ON)
Two passes:
  A) "CRM Automation" pitch  — dental/medical, contractors, law, accounting, real estate
  B) "Website Build" pitch   — restaurants, auto repair, vet, fitness, retail, cleaning/landscaping
     (excludes salons/hairstylists/barbers)

Usage: python3 scrape_leads.py
Writes: leads_crm.csv, leads_website.csv
"""

import json, os, time, urllib.request, urllib.error, csv

APIFY_TOKEN = os.getenv("APIFY_TOKEN")
ACTOR_ID = "compass~crawler-google-places"

TOWNS = ["Bradford, Ontario", "Tottenham, Ontario", "Angus, Ontario", "Barrie, Ontario", "Newmarket, Ontario"]

CRM_NICHES = [
    "dental clinic",
    "medical clinic",
    "renovation contractor",
    "roofing contractor",
    "HVAC contractor",
    "electrical contractor",
    "law firm",
    "accounting firm",
    "real estate agency",
]

WEBSITE_NICHES = [
    "restaurant",
    "cafe",
    "auto repair shop",
    "veterinary clinic",
    "fitness gym",
    "retail store",
    "cleaning service",
    "landscaping company",
]

EXCLUDE_KEYWORDS = ["salon", "hair", "barber", "nail"]


def api(method, path, body=None):
    url = f"https://api.apify.com/v2{path}?token={APIFY_TOKEN}"
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def run_search(search_strings, max_per_search):
    print(f"\n=== Launching run with {len(search_strings)} search strings, "
          f"max {max_per_search} per search (~{len(search_strings)*max_per_search} cap) ===")
    run = api("POST", f"/acts/{ACTOR_ID}/runs", {
        "searchStringsArray": search_strings,
        "maxCrawledPlacesPerSearch": max_per_search,
        "language": "en",
        "countryCode": "ca",
    })
    run_id = run["data"]["id"]
    print(f"Run ID: {run_id} — waiting...")

    status = None
    for _ in range(120):
        time.sleep(10)
        status = api("GET", f"/actor-runs/{run_id}")
        s = status["data"]["status"]
        print(f"  {s}")
        if s in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break

    if status["data"]["status"] != "SUCCEEDED":
        raise RuntimeError(f"Run did not succeed: {status['data']['status']}")

    dataset_id = status["data"]["defaultDatasetId"]
    raw = api("GET", f"/datasets/{dataset_id}/items?limit=1000")
    places = raw if isinstance(raw, list) else raw.get("items", [])
    print(f"Fetched {len(places)} raw places.")
    return places


def dedupe(places):
    seen, unique = set(), []
    for p in places:
        key = p.get("placeId") or p.get("title", "")
        if key and key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def is_excluded(p):
    cats = " ".join(p.get("categories") or []).lower()
    title = (p.get("title") or "").lower()
    return any(k in cats or k in title for k in EXCLUDE_KEYWORDS)


def town_for(p, default=""):
    addr = (p.get("address") or "").lower()
    for t in TOWNS:
        name = t.split(",")[0].lower()
        if name in addr:
            return t.split(",")[0]
    return default


def score_crm(p):
    pts = 0
    reviews = p.get("reviewsCount") or 0
    rating = p.get("totalScore") or 0
    if p.get("website"):
        pts += 20  # already has a site -> CRM/automation pitch fits, not website pitch
    if reviews >= 50:
        pts += 30
    elif reviews >= 20:
        pts += 15
    if 4.0 <= rating <= 5.0:
        pts += 15
    if p.get("phone"):
        pts += 10
    return pts


def score_website(p):
    pts = 0
    reviews = p.get("reviewsCount") or 0
    rating = p.get("totalScore") or 0
    if not p.get("website"):
        pts += 50  # core qualifier for this pitch
    if 4.0 <= rating <= 5.0:
        pts += 25
    elif 3.5 <= rating < 4.0:
        pts += 10
    if reviews >= 10:
        pts += 15
    if p.get("phone"):
        pts += 10
    if p.get("address"):
        pts += 5  # real storefront
    return pts


def write_csv(path, ranked, score_fn, offer_label):
    fields = ["business", "contact", "phone", "niche", "town", "address", "source",
              "rating", "reviews", "website", "offer", "score", "notes"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for p in ranked:
            niche = (p.get("categories") or [""])[0]
            has_web = p.get("website")
            notes_bits = []
            if not has_web:
                notes_bits.append("No website")
            rating = p.get("totalScore") or ""
            reviews = p.get("reviewsCount") or 0
            if rating:
                notes_bits.append(f"{rating}★ ({reviews} reviews)")
            w.writerow({
                "business": p.get("title") or "",
                "contact": "",
                "phone": p.get("phone") or "",
                "niche": niche,
                "town": town_for(p),
                "address": p.get("address") or "",
                "source": "Google Maps",
                "rating": rating,
                "reviews": reviews,
                "website": has_web or "none",
                "offer": offer_label,
                "score": score_fn(p),
                "notes": " — ".join(notes_bits),
            })
    print(f"Saved {len(ranked)} leads -> {path}")


def main():
    if not APIFY_TOKEN:
        raise SystemExit("APIFY_TOKEN not set (check z-tracker/.env)")

    out_dir = os.path.dirname(os.path.abspath(__file__))

    # --- Category A: CRM Automation pitch ---
    crm_queries = [f"{niche} {town}" for town in TOWNS for niche in CRM_NICHES]
    crm_places = dedupe(run_search(crm_queries, max_per_search=5))
    crm_ranked = sorted(crm_places, key=score_crm, reverse=True)[:200]
    write_csv(os.path.join(out_dir, "leads_crm.csv"), crm_ranked, score_crm, "CRM Automation")

    # --- Category B: Website Build pitch ---
    web_queries = [f"{niche} {town}" for town in TOWNS for niche in WEBSITE_NICHES]
    web_places_raw = dedupe(run_search(web_queries, max_per_search=6))
    web_places = [p for p in web_places_raw if not is_excluded(p)]
    web_ranked = sorted(web_places, key=score_website, reverse=True)[:200]
    write_csv(os.path.join(out_dir, "leads_website.csv"), web_ranked, score_website, "Website Build")

    print("\nDone.")
    print(f"CRM leads: {len(crm_ranked)} | Website leads: {len(web_ranked)}")


if __name__ == "__main__":
    main()
