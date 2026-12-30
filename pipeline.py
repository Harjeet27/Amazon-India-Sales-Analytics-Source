"""Process one year at a time before combining any records."""

from pathlib import Path
import pandas as pd
import duckdb

raw = Path("data/raw")
out = Path("data/clean")
cities = {
    "Bangalore": "Bengaluru",
    "Banglore": "Bengaluru",
    "Bengalore": "Bengaluru",
    "Bombay": "Mumbai",
    "Mumba": "Mumbai",
    "New Delhi": "Delhi",
    "Delhi Ncr": "Delhi",
    "Madras": "Chennai",
    "Chenai": "Chennai",
    "Calcutta": "Kolkata",
}


def annual(file, products):
    """Use independent fields to validate repairs. Preserve raw inputs."""
    year = int(file.stem[-4:])
    d = pd.read_csv(file, dtype=str)
    audit = dict(
        year=year,
        rows=len(d),
        columns=len(d.columns),
        categories=d.category.nunique(),
        subcategories=d.subcategory.nunique(),
    )
    s = d.order_date
    dates = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    for fmt in ["%d-%m-%Y", "%d-%m-%y", "%d/%m/%Y", "%m/%d/%Y"]:
        alt = pd.to_datetime(s, format=fmt, errors="coerce")
        dates = dates.fillna(alt.where(alt.dt.month == d.order_month.astype(int)))
    bad = (dates.dt.year != year) | (dates.dt.month != d.order_month.astype(int))
    audit.update(
        date_changes=(s != dates.dt.strftime("%Y-%m-%d")).sum(), invalid_dates=bad.sum()
    )
    d.order_date = dates.mask(bad)
    for col in [
        "discounted_price_inr",
        "discount_percent",
        "quantity",
        "subtotal_inr",
        "delivery_charges",
        "final_amount_inr",
    ]:
        d[col] = pd.to_numeric(d[col], errors="raise")
    fee = d.final_amount_inr - d.subtotal_inr
    audit["missing_fee"] = d.delivery_charges.isna().sum()
    d.delivery_charges = d.delivery_charges.fillna(fee.where(fee >= 0)).round(2)
    price = pd.to_numeric(
        d.original_price_inr.str.replace(r"₹|Rs\.?|INR|,|\s", "", regex=True),
        errors="coerce",
    )
    med = price.where(price > 0).groupby(d.product_id).transform("median")
    suspect = (price <= 0) | price.isna() | (price > med * 10) | (price < med / 10)
    implied = d.discounted_price_inr / (1 - d.discount_percent / 100)
    # A strict >10 cutoff misses exact tenfold errors. Require independent
    # support from both the sale arithmetic and the annual product median.
    scale_error = (price / implied).between(9.9, 10.1) & (price > med * 8)
    audit["additional_tenfold"] = (scale_error & ~suspect).sum()
    suspect |= scale_error
    fixed = implied.where(implied.between(med * 0.8, med * 1.2))
    # Prefer the exact median where the implied amount agrees within 0.1%.
    fixed = fixed.mask((fixed / med - 1).abs() < 0.001, med)
    audit.update(
        price_formats=pd.to_numeric(d.original_price_inr, errors="coerce").isna().sum(),
        outliers=suspect.sum(),
        unresolved=(suspect & fixed.isna()).sum(),
    )
    d.original_price_inr = price.mask(suspect, fixed).round(2)
    rating = pd.to_numeric(
        d.customer_rating.str.extract(
            r"^([\d.]+)(?: stars?|/5(?:\.0)?)?$", expand=False
        ),
        errors="coerce",
    )
    d.customer_rating = rating.where(rating.between(1, 5))
    city = d.customer_city.str.strip().str.title().replace(cities)
    audit.update(
        unrated=d.customer_rating.isna().sum(),
        city_changes=(city != d.customer_city).sum(),
        unknown_age=d.customer_age_group.isna().sum(),
    )
    d.customer_city = city
    d.customer_age_group = d.customer_age_group.fillna("Unknown")
    for col in ["is_prime_member", "is_prime_eligible", "is_festival_sale"]:
        b = (
            d[col]
            .str.lower()
            .map(
                dict.fromkeys(["true", "yes", "y", "1"], True)
                | dict.fromkeys(["false", "no", "n", "0"], False)
            )
            .astype("boolean")
        )
        audit[col + "_unknown"] = b.isna().sum()
        audit[col + "_changes"] = (d[col] != b.astype(str)).sum()
        d[col] = b
    category = d.product_id.map(products.category)
    assert category.notna().all()
    audit["category_changes"] = (d.category != category).sum()
    d.category = category
    days = pd.to_numeric(
        d.delivery_days.replace({"Same Day": "0", "1-2 days": "1.5"}), errors="coerce"
    )
    d.delivery_days = days.where(days.between(0, 30))
    audit.update(invalid_days=d.delivery_days.isna().sum(), ranges=(days == 1.5).sum())
    key = d.payment_method.str.lower().str.replace("[^a-z]", "", regex=True)
    pay = key.map(
        {
            "upi": "UPI",
            "phonepe": "UPI",
            "googlepay": "UPI",
            "creditcard": "Credit Card",
            "cc": "Credit Card",
            "cashondelivery": "COD",
            "cod": "COD",
            "debitcard": "Debit Card",
            "bnpl": "BNPL",
            "wallet": "Wallet",
            "netbanking": "Net Banking",
        }
    ).fillna("Unknown")
    audit["payment_changes"] = (pay != d.payment_method).sum()
    d.payment_method = pay
    d["payment_family"] = pay.replace(
        {
            "Credit Card": "Card",
            "Debit Card": "Card",
            "Wallet": "Digital",
            "Net Banking": "Digital",
            "UPI": "Digital",
        }
    )
    audit["exact_removed"] = d.duplicated().sum()
    d = d.drop_duplicates()
    assert d.transaction_id.is_unique
    d["possible_duplicate"] = d.order_date.notna() & d.duplicated(
        ["customer_id", "product_id", "order_date", "final_amount_inr"], keep=False
    )
    audit["review_only"] = d.possible_duplicate.sum()
    d.to_parquet(out / f"{year}.parquet", index=False)
    print(year, len(d), flush=True)
    return audit


def build():
    """Publish a validated replacement database only after loading every year."""
    out.mkdir(exist_ok=True)
    catalog = next(raw.glob("*catalog.csv"))
    products = pd.read_csv(catalog).set_index("product_id")
    files = sorted(raw.glob("*_20??.csv"))
    assert set(range(2015, 2026)) <= {int(f.stem[-4:]) for f in files}
    audits = [annual(f, products) for f in files]
    pd.DataFrame(audits).to_csv("audit.csv", index=False)
    db = Path("data/build.db")
    db.unlink(missing_ok=True)
    with duckdb.connect(str(db)) as con:
        con.execute(Path("schema.sql").read_text())
        count, total = con.execute("select count(*),sum(amount) from sales").fetchone()
        assert count == sum(a["rows"] - a["exact_removed"] for a in audits)
        assert (
            total
            == con.execute(
                "select sum(final_amount_inr::decimal(16,2)) from src"
            ).fetchone()[0]
        )
        print(count, total)
    db.replace("data/sales.db")


if __name__ == "__main__":
    build()
