"""Read-only SQL explorer. Only small aggregates enter Streamlit's cache."""

from pathlib import Path
import duckdb
import pandas as pd
import insights as info
from visuals import chart
import streamlit as st
from questions import pages, charts

st.set_page_config(page_title="India | Sales analytics", layout="wide")
path = Path("data/sales.db")
if not path.exists():
    st.error("Run python pipeline.py first.")
    st.stop()


@st.cache_data(max_entries=180, show_spinner=False)
def query(version, sql, filters=()):
    """Bind selections as values. Column names come from the fixed sidebar list."""
    clause = " and ".join(k + "=?" for k, v in filters) or "true"
    with duckdb.connect(str(path), read_only=True) as db:
        db.execute("set threads=4")
        return db.execute(
            "with f as (select * from dashboard where "
            + clause
            + ") select * from ("
            + sql
            + ") result",
            [v for k, v in filters],
        ).df()


version = path.stat().st_mtime_ns
with st.sidebar:
    st.caption("AMAZON INDIA / SALES ANALYTICS")
    page = st.radio("Explore", pages, key="section")
    st.divider()
    if st.button("Refresh SQL data"):
        query.clear()
    dims = ["yr", "state", "tier", "line", "brand"]
    options = query(
        version,
        "select "
        + ",".join("list(distinct " + k + " order by " + k + ") " + k for k in dims)
        + " from f",
    )
    filters = []
    for k, label in zip(
        dims, ["Order year", "State", "City tier", "Product line", "Brand"]
    ):
        value = st.selectbox(label, ["All"] + options[k][0].tolist())
        if value != "All":
            filters.append((k, value))
    limit = st.slider("Non-delivery alert (%)", 1, 30, 10)
    st.caption(
        "Historical snapshot • Rebuild after adding annual files. Refresh reads the latest database."
    )


def run(sql):
    """Apply the same scope to every business metric."""
    return query(version, sql, tuple(filters))


st.caption("AMAZON INDIA / SALES ANALYTICS")
st.title(page)
a = run("""select count(*) n,sum(revenue)/1e7 cr,count(distinct customer_id) buyers,
avg(amount) filter(status='Delivered') aov,100*avg((status!='Delivered')::int) risk,
min(day_key) start_date,max(day_key) end_date from f""").iloc[0]
if not a.n:
    st.info("No orders match. Broaden a sidebar filter.")
    st.stop()
st.caption(
    f"{a.start_date:%d %b %Y} — {a.end_date:%d %b %Y}    /    Delivered values include delivery fees. Order counts include every status."
)
st.html("""<style>
[data-testid="stMetricValue"] {font-size:clamp(16px,1.6vw,26px);line-height:1.4}
[data-testid="stMetricValue"] * {white-space:normal!important;overflow:visible!important;text-overflow:clip!important}
[data-testid="stMetric"] {background:#fff}
</style>""")
for col, title, val in zip(
    st.columns(2) * 2,
    ["Delivered sales", "Orders", "Ordering IDs", "Delivered AOV"],
    [
        f"₹{a.cr:,.2f} cr",
        f"{a.n:,}",
        f"{a.buyers:,}",
        f"₹{a.aov:,.0f}" if pd.notna(a.aov) else "No deliveries",
    ],
):
    col.metric(title, val, border=True)
msg = f"{a.risk:.2f}% returned or cancelled   ·   {limit}% review threshold"
(st.warning if a.risk >= limit else st.success)(msg)
offset = pages.index(page) * 5
for row in [[1], [2], [3], [4], [5]]:
    for col, j in zip(st.columns(len(row)), row):
        i = offset + j
        title, note, sql = charts[i - 1]
        with col.container(border=True):
            show_map = False
            if i == 8 and dict(filters).get("state"):
                title = "City sales · ₹ crore"
            if i == 7 and dict(filters).get("line"):
                title = "Brand mix · ₹ crore"
            st.subheader(f"{i:02}  {title}")
            st.caption(note)
            if i == 8 and not dict(filters).get("state") and Path("states.geojson").is_file():
                show_map = (
                    st.radio("Display", ["Map", "Ranking"], horizontal=True, key="geo")
                    == "Map"
                )
                if show_map:
                    st.caption(
                        "Dark teal indicates higher sales. Grey means no orders in scope. Zoom or hover for detail. India boundaries by DataMeet India community (CC BY 4.0), simplified."
                    )
            if i == 16:
                rank = st.selectbox(
                    "Rank by",
                    [
                        "Delivered sales",
                        "Units ordered",
                        "Customer rating",
                        "Return rate",
                    ],
                )
                field = {
                    "Delivered sales": "lakh",
                    "Units ordered": "ordered",
                    "Customer rating": "score",
                    "Return rate": "return_pct",
                }[rank]
                sql = sql.replace(
                    "order by 2 desc", f"order by {field} desc nulls last, product_id"
                )
            if i == 26:
                shift = st.slider("Scenario change (%)", -50, 50, 0, 5)
            if i == 6:
                grain = st.radio(
                    "Period", ["Month", "Quarter", "Year"], key="grain", horizontal=True
                )
                sql = sql.replace(
                    "period",
                    {"Month": "period", "Quarter": "yr||'-Q'||qtr", "Year": "yr"}[
                        grain
                    ],
                )
            if i == 8 and dict(filters).get("state"):
                sql = sql.replace("state", "city")
            if i == 7 and dict(filters).get("line"):
                sql = sql.replace("line", "brand")
            frame = run(sql)
            if i == 16:
                frame = frame[
                    ["product_id", field]
                    + [v for v in frame if v not in ("product_id", field)]
                ]
                st.caption(
                    f"Axis • {rank} "
                    + {
                        "lakh": "(₹ lakh)",
                        "ordered": "(units)",
                        "score": "(stars)",
                        "return_pct": "(%)",
                    }[field]
                )
            if i == 26:
                frame["cr"] = frame.cr * (1 + shift / 100)
                frame["ordered"] = (frame.ordered * (1 + shift / 100)).round()
                st.caption(
                    "2025 full-sample backtest error was 77.55% (WAPE). Use for scenarios only. The same adjustment applies to units in the table."
                )
            if frame.empty or frame.iloc[:, 1].isna().all():
                st.info("Insufficient observations in this selection.")
                continue
            if i == 2:
                frame = frame.sort_values("period")
                latest = frame.iloc[-1]
                st.write(
                    f"{latest.period} · ₹{latest.sales_cr:,.2f} cr delivered · ₹{latest.daily_lakh:,.2f} lakh/day · {latest.first_in_scope:,.0f} first-seen IDs in selection"
                )
                target = st.number_input(
                    "Optional monthly sales goal (₹ crore, 0 disables)",
                    min_value=0.0,
                    step=1.0,
                )
                if target:
                    (st.warning if latest.sales_cr < target else st.success)(
                        f"{latest.sales_cr/target:.1%} of user goal"
                    )
            if i == 1 and len(frame) > 1 and pd.notna(frame.growth_pct.iloc[-1]):
                st.write(
                    f"Latest annual change {frame.growth_pct.iloc[-1]:+.1f}% versus previous observed year"
                )
            if i == 6:
                frame.columns = ["period", "cr"]
                frame["growth_pct"] = (
                    frame.cr.pct_change(fill_method=None).replace(
                        [float("inf"), -float("inf")], float("nan")
                    )
                    * 100
                )
            if i == 22:
                st.caption("Order share by year. A single year uses a stacked bar.")
            if i == 14:
                st.caption(
                    "Rows show first delivery year. Columns count years since first delivery. Blank cells are future years. Hover for percentages."
                )
            fig = chart(i, frame, show_map)
            st.plotly_chart(fig, key=str(i), width="stretch", theme=None)
            drawer = st.expander(
                "Figures & export", key=f"detail{i}", on_change="rerun"
            )
            if not drawer.open:
                continue
            with drawer:
                st.dataframe(frame, hide_index=True)
                if i in info.extras:
                    more = run(info.extras[i])
                    st.caption(
                        {
                            6: "Seasonal baseline • next twelve months from the previous twelve, in crore and units.",
                            18: "Seasonal baseline • expected orders in units and delivered sales in crore.",
                            12: "Purchase stage 5 includes all subsequent orders.",
                            26: "90-day inactivity proxy. Segment by days since last delivery among buyers active in the previous 90 days. Compare rates from the penultimate 90 days to the final 90 days. Requires 270 days. This does not measure permanent churn.",
                            9: "Average daily sales in lakh across all orders in observed event windows and seven days on either side. Calendar dates use the full dataset. Overlaps are possible.",
                            8: "Growth vs previous observed year within tier.",
                            7: "Contribution and percentage-point change vs previous observed year.",
                        }.get(
                            i,
                            "Supporting detail • first seen and cohorts use the selected scope.",
                        )
                    )
                    if more.empty:
                        st.info("Broaden filters for the supporting comparison.")
                    st.dataframe(more, hide_index=True)
                st.download_button(
                    "Download CSV",
                    frame.to_csv(index=False),
                    f"analysis-{i}.csv",
                    key="file" + str(i),
                )
if page == "Customers":
    cid = st.text_input("Inspect an ID from the source data")
    if cid:
        st.dataframe(
            query(
                version,
                "select day_key,product_name,amount,status from f order by 1",
                tuple(filters + [("customer_id", cid)]),
            )
        )
