import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "raw" / "SaaS-Sales.csv"
OUT = HERE / "out"

BANDS = [(0, 250), (250, 1000), (1000, 5000), (5000, None)]
CAPS = {"SMB": [20, 20, 25, 30], "Strategic": [20, 25, 30, 35], "Enterprise": [20, 30, 35, 40]}
APPROVERS = ["Account Executive", "Sales Manager", "Regional VP", "Deal Desk + CFO"]


def load_sales() -> pd.DataFrame:
    if not RAW.exists():
        raise SystemExit(f"missing {RAW}: download the Kaggle 'AWS SaaS Sales' CSV there first")
    df = pd.read_csv(RAW, encoding="utf-8-sig")
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    df["order_date"] = pd.to_datetime(df["order_date"], format="%m/%d/%Y").dt.date
    d = pd.to_datetime(df["order_date"])
    df["fiscal_year"] = d.dt.year.astype("int32")
    df["quarter"] = d.dt.quarter.astype("int32")
    for c in df.select_dtypes(include=["object", "string"]).columns.drop("order_date", errors="ignore"):
        df[c] = df[c].astype(str).str.strip()
    assert df["row_id"].is_unique and not df.isna().any().any()
    return df


def product_pricing(s: pd.DataFrame) -> pd.DataFrame:
    unit = s["sales"] / (1 - s["discount"]) / s["quantity"]
    p = (s.assign(unit=unit).groupby(["product", "segment"])
         .agg(median_list_unit_price_usd=("unit", "median"), sample_lines=("unit", "size"))
         .reset_index())
    p["median_list_unit_price_usd"] = p["median_list_unit_price_usd"].round(2)
    p["derived"] = True
    return p


def discount_tiers() -> pd.DataFrame:
    rows = []
    for seg, caps in CAPS.items():
        for (lo, hi), cap, appr in zip(BANDS, caps, APPROVERS):
            rows.append({"rule_id": f"DT-{len(rows) + 1:02d}", "segment": seg,
                         "min_deal_usd": float(lo), "max_deal_usd": None if hi is None else float(hi),
                         "max_discount_pct": float(cap), "approver": appr})
    t = pd.DataFrame(rows)
    t["max_deal_usd"] = t["max_deal_usd"].astype("float64")
    return t


def check_tiers(s: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    o = (s.assign(gross=s["sales"] / (1 - s["discount"]))
         .groupby("order_id").agg(segment=("segment", "first"), gross=("gross", "sum"),
                                  max_disc=("discount", "max")))
    out = []
    for r in t.itertuples():
        hi = r.max_deal_usd if pd.notna(r.max_deal_usd) else float("inf")
        m = o[(o.segment == r.segment) & (o.gross >= r.min_deal_usd) & (o.gross < hi)]
        ok = int((m.max_disc * 100 <= r.max_discount_pct + 1e-9).sum())
        out.append({"rule_id": r.rule_id, "segment": r.segment,
                    "band_usd": f"{r.min_deal_usd:,.0f}-" + ("" if hi == float("inf") else f"{hi:,.0f}"),
                    "cap_pct": r.max_discount_pct, "orders": len(m), "within_cap": ok,
                    "pct_within": round(100 * ok / len(m), 1) if len(m) else None,
                    "observed_max_pct": round(100 * m.max_disc.max()) if len(m) else None})
    return pd.DataFrame(out)


def r2(x) -> float:
    return round(float(x), 2)


def expected_answers(s: pd.DataFrame, p: pd.DataFrame) -> dict:
    y = int(s.fiscal_year.max())
    sy = s[s.fiscal_year == y]
    emea = s[s.region == "EMEA"]
    qa = []

    def add(id_, q, answer, sql, kind="scalar"):
        qa.append({"id": id_, "question": q, "kind": kind, "answer": answer, "reference_sql": sql})

    add("sql-01", f"What was total Q2 revenue for the EMEA region? (latest year in data = {y})",
        {"fiscal_year": y, "quarter": 2, "region": "EMEA",
         "total_net_revenue_usd": r2(emea[(emea.fiscal_year == y) & (emea.quarter == 2)].sales.sum())},
        f"SELECT SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales WHERE region='EMEA' AND fiscal_year={y} AND quarter=2")
    add("sql-02", f"What was total revenue across all regions in {y}?",
        {"total_net_revenue_usd": r2(sy.sales.sum())},
        f"SELECT SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales WHERE fiscal_year={y}")
    add("sql-03", f"Break down {y} revenue by region.",
        [{"region": k, "total_net_revenue_usd": r2(v)} for k, v in sy.groupby("region").sales.sum().sort_values(ascending=False).items()],
        f"SELECT region, SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales WHERE fiscal_year={y} GROUP BY region ORDER BY 2 DESC", "rows")
    add("sql-04", f"What were the top 5 products by revenue in {y}?",
        [{"product": k, "total_net_revenue_usd": r2(v)} for k, v in sy.groupby("product").sales.sum().nlargest(5).items()],
        f"SELECT product, SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales WHERE fiscal_year={y} GROUP BY product ORDER BY 2 DESC LIMIT 5", "rows")
    add("sql-05", f"What was total profit in EMEA in {y}?",
        {"total_profit_usd": r2(emea[emea.fiscal_year == y].profit.sum())},
        f"SELECT SUM(profit) AS total_profit_usd FROM sales_db.saas_sales WHERE region='EMEA' AND fiscal_year={y}")
    apj_q4 = s[(s.region == "APJ") & (s.fiscal_year == y) & (s.quarter == 4)]
    add("sql-06", f"How many distinct orders did APJ book in Q4 {y}?",
        {"orders": int(apj_q4.order_id.nunique())},
        f"SELECT COUNT(DISTINCT order_id) AS orders FROM sales_db.saas_sales WHERE region='APJ' AND fiscal_year={y} AND quarter=4")
    add("sql-07", "What is the average discount by customer segment (all years)?",
        [{"segment": k, "avg_discount": round(float(v), 4)} for k, v in s.groupby("segment").discount.mean().sort_index().items()],
        "SELECT segment, AVG(discount) AS avg_discount FROM sales_db.saas_sales GROUP BY segment ORDER BY segment", "rows")
    add("sql-08", "Who are the top 3 customers by total revenue across all years?",
        [{"customer": k, "total_net_revenue_usd": r2(v)} for k, v in s.groupby("customer").sales.sum().nlargest(3).items()],
        "SELECT customer, SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales GROUP BY customer ORDER BY 2 DESC LIMIT 3", "rows")
    e1, e0 = emea[emea.fiscal_year == y].sales.sum(), emea[emea.fiscal_year == y - 1].sales.sum()
    add("sql-09", f"What was EMEA year-over-year revenue growth from {y - 1} to {y}, in percent?",
        {"revenue_prev_usd": r2(e0), "revenue_curr_usd": r2(e1), "yoy_growth_pct": r2(100 * (e1 / e0 - 1))},
        f"SELECT SUM(CASE WHEN fiscal_year={y} THEN sales END) AS revenue_curr_usd, SUM(CASE WHEN fiscal_year={y - 1} THEN sales END) AS revenue_prev_usd, "
        f"100*(SUM(CASE WHEN fiscal_year={y} THEN sales END)/SUM(CASE WHEN fiscal_year={y - 1} THEN sales END)-1) AS yoy_growth_pct FROM sales_db.saas_sales WHERE region='EMEA'")
    q2e = emea[(emea.fiscal_year == y) & (emea.quarter == 2)]
    add("sql-10", f"Break down EMEA Q2 {y} revenue by customer segment.",
        [{"segment": k, "total_net_revenue_usd": r2(v)} for k, v in q2e.groupby("segment").sales.sum().sort_values(ascending=False).items()],
        f"SELECT segment, SUM(sales) AS total_net_revenue_usd FROM sales_db.saas_sales WHERE region='EMEA' AND fiscal_year={y} AND quarter=2 GROUP BY segment ORDER BY 2 DESC", "rows")
    row = p[(p["product"] == "Big Ol Database") & (p.segment == "Enterprise")].iloc[0]
    add("sql-11", "What is the median list unit price of Big Ol Database for the Enterprise segment?",
        {"median_list_unit_price_usd": r2(row.median_list_unit_price_usd)},
        "SELECT median_list_unit_price_usd FROM sales_db.product_pricing WHERE product='Big Ol Database' AND segment='Enterprise'")
    return {"latest_year": y, "tolerance_abs": 0.01,
            "note": "Computed with pandas from data/raw/SaaS-Sales.csv by data/build_tables.py; sales = net revenue after discount (USD)",
            "answers": qa}


def summarize(s: pd.DataFrame) -> None:
    print(f"saas_sales: {len(s):,} rows, {s.order_id.nunique():,} orders, {s.customer.nunique()} customers")
    print(f"  columns: {list(s.columns)}")
    print(f"  date range: {s.order_date.min()} -> {s.order_date.max()}")
    print(f"  rows per year: {s.fiscal_year.value_counts().sort_index().to_dict()}")
    print(f"  regions: {s.region.value_counts().sort_index().to_dict()}")
    print(f"  segments: {s.segment.value_counts().sort_index().to_dict()}")
    print(f"  products ({s['product'].nunique()}): {sorted(s['product'].unique())}")
    print(f"  discount range: {s.discount.min():.2f}-{s.discount.max():.2f} (mean {s.discount.mean():.3f}); "
          f"levels: {sorted(s.discount.unique().tolist())}")
    print(f"  total sales ${s.sales.sum():,.2f}, total profit ${s.profit.sum():,.2f}")


def write(df: pd.DataFrame, name: str) -> None:
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    df.to_parquet(d / f"{name}.parquet", index=False)


def main() -> None:
    pd.set_option("display.width", 160, "display.max_columns", 20)
    s = load_sales()
    p = product_pricing(s)
    t = discount_tiers()
    summarize(s)
    print(f"\nproduct_pricing: {len(p)} rows (product x segment, derived=true)")
    print(p.pivot(index="product", columns="segment", values="median_list_unit_price_usd").to_string())
    print(f"\ndiscount_tiers: {len(t)} rules\n{t.to_string(index=False)}")
    print("\ndiscount_tiers check vs observed orders (max line discount per order, gross list value band):")
    print(check_tiers(s, t).to_string(index=False))
    for df, name in [(s, "saas_sales"), (p, "product_pricing"), (t, "discount_tiers")]:
        write(df, name)
    ea = expected_answers(s, p)
    (HERE / "expected_answers.json").write_text(json.dumps(ea, indent=2) + "\n")
    print(f"\nwrote {OUT}/<table>/<table>.parquet and {HERE / 'expected_answers.json'}")


if __name__ == "__main__":
    main()
