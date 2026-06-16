#!/usr/bin/env python3
"""Merge leads_crm.csv and leads_website.csv into data.json's potentials list."""

import csv, json, os

DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(DIR, "data.json")

with open(DATA_FILE) as f:
    data = json.load(f)
if isinstance(data, list):
    data = {"leads": data, "potentials": []}
data.setdefault("leads", [])
data.setdefault("potentials", [])

existing = {(p.get("business", ""), p.get("phone", "")) for p in data["potentials"]}

added = 0
for csv_name in ("leads_crm.csv", "leads_website.csv"):
    path = os.path.join(DIR, csv_name)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["business"], row["phone"])
            if key in existing:
                continue
            existing.add(key)
            data["potentials"].append({
                "business": row["business"],
                "contact": "",
                "phone": row["phone"],
                "niche": row["niche"],
                "pitch": row["offer"],
                "source": f"Google Maps – {row['town']}",
                "notes": f"{row['address']} — {row['notes']}".strip(" —"),
            })
            added += 1

with open(DATA_FILE, "w") as f:
    json.dump(data, f, indent=2)

print(f"Added {added} new potentials. Total potentials now: {len(data['potentials'])}")
