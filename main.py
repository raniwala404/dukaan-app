import os, json, requests, gspread
from datetime import datetime, timezone, timedelta
from collections import defaultdict

SHEET_ID = "1xOeccgl7M3JgASg_EF7CbUz4cQXXyC76dXbG5-YBZHM"

# ---------- 1. Sheet se data lo ----------
creds = json.loads(os.environ["GOOGLE_KEY"])
gc = gspread.service_account_from_dict(creds)
sheet = gc.open_by_key(SHEET_ID)
rows = sheet.worksheet("Sales").get_all_records()

# ---------- 2. API se dollar rate lo ----------
api = requests.get("https://open.er-api.com/v6/latest/USD", timeout=60).json()
usd_rate = api["rates"]["INR"]

# ---------- 3. Logic: product-wise total ----------
summary = defaultdict(lambda: {"qty": 0, "sales": 0})
by_date = defaultdict(float)
entries = []
for r in rows:
    if not r.get("Product"):
        continue
    amount = int(r["Qty"]) * float(r["Price"])
    summary[r["Product"]]["qty"] += int(r["Qty"])
    summary[r["Product"]]["sales"] += amount
    by_date[str(r["Date"])] += amount
    entries.append({"date": str(r["Date"]), "product": r["Product"],
                    "qty": int(r["Qty"]), "price": float(r["Price"]),
                    "amount": round(amount, 2)})

products = []
for name, v in summary.items():
    products.append({
        "product": name,
        "qty": v["qty"],
        "sales_inr": round(v["sales"], 2),
        "sales_usd": round(v["sales"] / usd_rate, 2),
    })
products.sort(key=lambda x: x["sales_inr"], reverse=True)
total = sum(p["sales_inr"] for p in products)

# ---------- 4. Result Sheet ke "Summary" tab me likho ----------
table = [["Product", "Qty", "Sales (₹)", "Sales ($)"]]
for p in products:
    table.append([p["product"], p["qty"], p["sales_inr"], p["sales_usd"]])
table.append(["TOTAL", "", total, round(total / usd_rate, 2)])

out = sheet.worksheet("Summary")
out.clear()
out.update(range_name="A1", values=table)

# ---------- 5. Website ke liye data.json ----------
ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
result = {
    "updated": ist.strftime("%d-%m-%Y %I:%M %p"),
    "usd_rate": usd_rate,
    "total_inr": total,
    "total_usd": round(total / usd_rate, 2),
    "products": products,
    "by_date": [{"date": d, "sales_inr": round(v, 2)} for d, v in by_date.items()],
    "entries": entries,
}
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("Done! Total:", total)
