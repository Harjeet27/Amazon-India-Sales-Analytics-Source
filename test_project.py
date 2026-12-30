"""Run with python test_project.py from the project folder."""

import duckdb
from streamlit.testing.v1 import AppTest
from questions import pages

with duckdb.connect("data/sales.db", read_only=True) as con:
    actual = con.execute(
        "select count(*),sum(amount),count(distinct transaction_id),count(day_key) from sales"
    ).fetchall()[0]
    expected = con.execute(
        "select count(*),sum(final_amount_inr::decimal(16,2)) from 'data/clean/*.parquet'"
    ).fetchall()[0]
    assert actual[:2] == expected and actual[0] == actual[2] == actual[3]
    assert not con.execute(
        "select count(*) from transactions where abs(amount-subtotal-fee)>.01 or amount<=0 or stars not between 1 and 5 or days_taken not between 0 and 30"
    ).fetchall()[0][0]
app = AppTest.from_file("app.py", default_timeout=120).run()
for name in pages:
    assert not app.exception, app.exception
    app.radio(key="section").set_value(name).run()
    print(name, len(app.get("plotly_chart")), flush=True)
    assert not app.exception and len(app.get("plotly_chart")) == 5
app.radio(key="section").set_value("Sales").run()
app.selectbox[0].select(2025)
app.selectbox[1].select("Delhi")
app.radio(key="grain").set_value("Quarter").run()
assert not app.exception and len(app.get("plotly_chart")) == 5
print("SQL and dashboard checks passed")

import pandas as pd
from pathlib import Path
from visuals import shapes, chart
from questions import charts
import insights as advanced

with duckdb.connect("data/sales.db", read_only=True) as db:
    db.execute("set threads=4")
    audit = pd.read_csv("audit.csv")
    assert not audit[["invalid_dates", "unresolved"]].to_numpy().any()
    assert actual[0] == sum(audit.rows - audit.exact_removed)
    assert (
        db.execute(
            "select count(*) from sales where list_price is null or list_price<=0 or abs(price/(1-discount/100)/list_price-1)>.01 or abs(price*units-subtotal)>.05"
        ).fetchall()[0][0]
        == 0
    )
    if Path("states.geojson").is_file():
        assert set(db.sql("select distinct state from sales").df().state) <= set(
            s["id"] for s in shapes()
        )
    assert (
        db.sql("select sum(revenue) from sales").fetchall()[0][0]
        == db.sql(
            "select sum(final_amount_inr::decimal(16,2)) from 'data/clean/*.parquet' where return_status='Delivered'"
        ).fetchall()[0][0]
    )
    db.execute("create temp view f as select * from dashboard")
    for sql in advanced.extras.values():
        db.execute(sql).fetchall()
    m = db.sql(advanced.retention).df()
    assert (
        m.retained_pct.between(0, 100).all()
        and (m.query("years_later==0").retained_pct == 100).all()
    )
    assert db.sql(advanced.payments).df().groupby("yr").pct.sum().round(6).eq(100).all()
    assert db.sql(advanced.forecast).df().shape[0] == 12
    for i in [1, 2, 6, 9, 12, 18, 26, 28, 30]:
        df = db.sql(charts[i - 1][2]).df()
        fig = chart(i, df)
        assert fig.layout.xaxis.automargin and fig.layout.yaxis.automargin
        if i in [2, 6, 18, 26, 30]:
            assert fig.layout.xaxis.type == "category"
            assert df.iloc[:, 0].str.fullmatch(r"\d{4}-\d{2}").all()
        if i in [9, 12, 28]:
            assert fig.layout.margin.l >= 130
    db.execute("create or replace temp view f as select * from dashboard where false")
    for _, _, sql in charts:
        assert db.sql(sql).df().empty
for page in pages:
    app.radio(key="section").set_value(page).run()
    assert not app.exception, (page, app.exception)
    print("Filtered:", page, len(app.get("plotly_chart")), flush=True)
app.selectbox[2].select("Rural").run()
assert not app.exception and any("No orders match" in x.value for x in app.info)
print("Reconciliation, annual audit, chart layout, filtered and empty views passed")

# A single year must render a bar instead of an empty stacked area.
app.selectbox[2].select("All").run()
app.radio(key="section").set_value("Products").run()
for label in ["Units ordered", "Customer rating", "Return rate"]:
    next(widget for widget in app.selectbox if widget.label == "Rank by").select(
        label
    ).run()
    assert not app.exception and len(app.get("plotly_chart")) == 5
app.radio(key="section").set_value("Planning").run()
print("Alternative product rankings passed")
