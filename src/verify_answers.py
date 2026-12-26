"""Verify every Music Store SQL question against the dataset (SQLite)."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
DATA = ROOT / "data/music store data"


def load():
    con = sqlite3.connect(":memory:")
    tables = {}
    for f in DATA.glob("*.csv"):
        if f.stem == "album2":
            continue
        df = pd.read_csv(f)
        df.columns = [c.strip().lower() for c in df.columns]
        tables[f.stem] = df
        df.to_sql(f.stem, con, index=False)
    return con, tables


QUERIES = {
    "senior_most_employee":
        "SELECT title, first_name, last_name, levels FROM employee "
        "ORDER BY levels DESC LIMIT 1",
    "invoices_by_country":
        "SELECT billing_country AS country, COUNT(*) AS invoices, "
        "ROUND(SUM(total),2) AS revenue FROM invoice "
        "GROUP BY billing_country ORDER BY invoices DESC",
    "top3_invoice_totals":
        "SELECT total FROM invoice ORDER BY total DESC LIMIT 3",
    "best_city":
        "SELECT billing_city AS city, billing_country AS country, "
        "ROUND(SUM(total),2) AS revenue FROM invoice "
        "GROUP BY billing_city, billing_country ORDER BY revenue DESC LIMIT 5",
    "best_customer":
        "SELECT c.first_name, c.last_name, c.country, "
        "ROUND(SUM(i.total),2) AS spent FROM customer c "
        "JOIN invoice i ON i.customer_id=c.customer_id "
        "GROUP BY c.customer_id ORDER BY spent DESC LIMIT 5",
    "top_rock_artists":
        "SELECT ar.name AS artist, COUNT(*) AS rock_tracks FROM track t "
        "JOIN album al ON al.album_id=t.album_id "
        "JOIN artist ar ON ar.artist_id=al.artist_id "
        "JOIN genre g ON g.genre_id=t.genre_id WHERE g.name='Rock' "
        "GROUP BY ar.name ORDER BY rock_tracks DESC LIMIT 10",
    "revenue_by_genre":
        "SELECT g.name AS genre, COUNT(*) AS purchases, "
        "ROUND(SUM(il.unit_price*il.quantity),2) AS revenue "
        "FROM invoice_line il JOIN track t ON t.track_id=il.track_id "
        "JOIN genre g ON g.genre_id=t.genre_id "
        "GROUP BY g.name ORDER BY revenue DESC",
    "top_customer_per_country":
        "WITH spend AS (SELECT c.country, c.first_name, c.last_name, "
        "ROUND(SUM(i.total),2) AS spent, RANK() OVER "
        "(PARTITION BY c.country ORDER BY SUM(i.total) DESC) AS rnk "
        "FROM customer c JOIN invoice i ON i.customer_id=c.customer_id "
        "GROUP BY c.country, c.customer_id) "
        "SELECT country, first_name, last_name, spent FROM spend "
        "WHERE rnk=1 ORDER BY spent DESC",
    "top_genre_per_country":
        "WITH purchases AS (SELECT i.billing_country AS country, g.name AS genre, "
        "COUNT(*) AS purchases, RANK() OVER (PARTITION BY i.billing_country "
        "ORDER BY COUNT(*) DESC) AS rnk FROM invoice_line il "
        "JOIN invoice i ON i.invoice_id=il.invoice_id "
        "JOIN track t ON t.track_id=il.track_id "
        "JOIN genre g ON g.genre_id=t.genre_id "
        "GROUP BY i.billing_country, g.name) "
        "SELECT country, genre, purchases FROM purchases WHERE rnk=1 "
        "ORDER BY purchases DESC",
    "longest_tracks":
        "SELECT name, ROUND(milliseconds/60000.0,1) AS minutes FROM track "
        "WHERE milliseconds > (SELECT AVG(milliseconds) FROM track) "
        "ORDER BY milliseconds DESC LIMIT 10",
    "customer_artist_spend_top":
        "SELECT c.first_name, c.last_name, ar.name AS artist, "
        "ROUND(SUM(il.unit_price*il.quantity),2) AS spent "
        "FROM invoice_line il JOIN invoice i ON i.invoice_id=il.invoice_id "
        "JOIN customer c ON c.customer_id=i.customer_id "
        "JOIN track t ON t.track_id=il.track_id "
        "JOIN album al ON al.album_id=t.album_id "
        "JOIN artist ar ON ar.artist_id=al.artist_id "
        "GROUP BY c.customer_id, ar.name ORDER BY spent DESC LIMIT 10",
}


def main():
    con, tables = load()
    kpi = {"tables": {n: int(len(d)) for n, d in tables.items()},
           "revenue": float(tables["invoice"].total.sum()),
           "invoices": int(len(tables["invoice"])),
           "customers": int(len(tables["customer"])),
           "tracks": int(len(tables["track"])),
           "rock_listeners": int(pd.read_sql(
               "SELECT COUNT(DISTINCT c.customer_id) n FROM customer c "
               "JOIN invoice i ON i.customer_id=c.customer_id "
               "JOIN invoice_line il ON il.invoice_id=i.invoice_id "
               "JOIN track t ON t.track_id=il.track_id "
               "JOIN genre g ON g.genre_id=t.genre_id WHERE g.name='Rock'",
               con).n[0])}
    answers = {}
    for name, q in QUERIES.items():
        df = pd.read_sql(q, con)
        answers[name] = df.round(2).to_dict("records")
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n{name}\n", df.head(10).to_string(index=False))
    (OUT / "metrics.json").write_text(json.dumps(
        {"kpi": kpi, "answers": answers}, indent=2))
    print("\nKPI", json.dumps(kpi, indent=2))

    plt.rcParams.update({"figure.figsize": (10, 4.6),
                         "axes.spines.top": False, "axes.spines.right": False})
    for name, x, y, title in [
            ("invoices_by_country", "country", "revenue", "Revenue by country"),
            ("revenue_by_genre", "genre", "revenue", "Revenue by genre"),
            ("top_rock_artists", "artist", "rock_tracks", "Top rock artists by tracks")]:
        df = pd.DataFrame(answers[name]).head(10).iloc[::-1]
        fig, ax = plt.subplots()
        ax.barh(df[x], df[y]); ax.set_title(title)
        fig.tight_layout(); fig.savefig(OUT / f"{name}.svg"); plt.close(fig)
    print("Saved", OUT)


if __name__ == "__main__":
    main()
