import csv, sqlite3

def export_csv():
    con = sqlite3.connect("data/price.db")
    cur = con.execute(
        """
            select snapshot_date, provider_slug, model_slug, price_type, condition,
            tier_min, tier_max, amount, currency, unit, source_url, fetched_at
            from price_snapshot
            order by provider_slug, model_slug, condition, price_type
        """,
    )
    with open("data/price.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([d[0] for d in cur.description])
        w.writerows(cur)
    con.close()