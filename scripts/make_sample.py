"""Local-only helper. Writes clearly labeled SAMPLE rows. Do not use for the live site."""
import json, datetime as dt
print("This writes SAMPLE data only. Do not publish it as real filings.")
cities = ["Miami", "Orlando", "Tampa", "Jacksonville", "Naples"]
types = ["LLC", "Corporation", "Nonprofit"]
zips = {"Miami": "33101", "Orlando": "32801", "Tampa": "33602", "Jacksonville": "32202", "Naples": "34102"}
with open("data/records.jsonl", "w") as f:
    for i in range(20):
        city = cities[i % len(cities)]
        f.write(json.dumps({
            "id": f"SAMPLE{i:07d}",
            "name": f"SAMPLE DATA ONLY {i} LLC",
            "type": types[i % 3],
            "status": "Active",
            "filed": (dt.date.today() - dt.timedelta(days=i)).isoformat(),
            "listed": dt.date.today().isoformat(),
            "city": city,
            "zip": zips[city],
            "state": "FL",
        }) + "\n")
print("wrote 20 SAMPLE rows to data/records.jsonl")
