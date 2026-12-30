"""Each row defines a dashboard question, an interpretation and aggregate SQL."""

pages = ["Overview", "Sales", "Customers", "Products", "Operations", "Planning"]
rfm = """with people as (select customer_id, max(day_key) recent,count(*) frequency,sum(amount) monetary
from f where status='Delivered' group by 1),
scores as (select *,max(recent) over()-recent recency,median(monetary) over() middle from people)
select case when recency>180 then 'Inactive >180d' when frequency=1 then 'Recent single'
when monetary>=middle then 'Core repeat' else 'Other repeat' end audience,
count(*) customers,avg(recency) days_since,avg(frequency) orders,avg(monetary) spend from scores group by 1 order by 2 desc"""
journey = """with steps as (select customer_id,line,lag(line) over(partition by customer_id order by day_key,transaction_id) previous_line from f where status='Delivered')
select previous_line||' → '||line movement,count(*) transitions from steps where previous_line is not null group by 1 order by 2 desc limit 12"""
cohort = """with orders as (select customer_id,day_key,min(day_key) over(partition by customer_id) start_day from f where status='Delivered'),
people as (select customer_id,start_day,max(day_key-start_day) span_days from orders group by 1,2)
select year(start_day) cohort_year,100*avg((span_days>=30)::int) repeat_pct,count(*) eligible from people
where start_day<=(select max(day_key)-30 from f) group by 1 order by 1"""
charts = [
    (
        "Delivered sales · ₹ crore",
        "Compare full years. Growth uses the preceding visible year.",
        """with annual as (select yr,sum(revenue)/1e7 cr,count(distinct customer_id) active_ids,avg(amount) filter(status='Delivered') aov from f group by 1) select *,100*(cr/nullif(lag(cr) over(order by yr),0)-1) growth_pct from annual order by yr""",
    ),
    (
        "Orders placed per calendar day",
        "Check staffing against the latest 12 observed months.",
        "select period,count(*)/day(last_day(max(day_key))) daily_orders from f group by 1 order by 1 desc limit 12",
    ),
    (
        "Brand share · %",
        "Within selected delivered sales only.",
        "select brand,100*sum(revenue)/nullif(sum(sum(revenue)) over(),0) share_pct from f group by 1 order by 2 desc limit 10",
    ),
    (
        "Delivery fees · ₹",
        "Fees charged on delivered orders cannot measure profit.",
        "select line,sum(fee) fees from f where status='Delivered' group by 1 order by 2 desc",
    ),
    (
        "Customers placing orders",
        "Year-coded IDs limit comparisons to counts.",
        "select yr,count(distinct customer_id) customers,count(distinct product_id) assortment from f group by 1 order by 1",
    ),
    (
        "Sales trend · ₹ crore",
        "Switch the time scale to inspect seasonal changes.",
        "select period,sum(revenue)/1e7 cr from f group by 1 order by 1",
    ),
    (
        "Electronics mix · ₹ crore",
        "Choose a product line to drill into its brands.",
        "select line,sum(revenue)/1e7 cr from f group by 1 order by 2 desc",
    ),
    (
        "State sales · ₹ crore",
        "Filter a state to compare cities. Use tier to narrow the comparison.",
        "select state,sum(revenue)/1e7 cr from f group by 1 order by 2 desc",
    ),
    (
        "Festival sales per active day · ₹ lakh",
        "Compare flagged transactions. Concurrent sales and timing confound lift.",
        "select coalesce(event_name,'Regular') occasion,sum(revenue)/count(distinct day_key)/1e5 lakh from f group by 1 order by 2 desc",
    ),
    (
        "Price bands · units ordered",
        "Volume also reflects product mix. Test price changes within a brand.",
        "select floor(price/20000)*20000 lower_inr,sum(units) quantity_ordered,avg(discount) mean_discount from f group by 1 order by 1",
    ),
    (
        "RFM segments",
        "Try reactivation for inactive IDs. Recency uses the last delivered date in scope.",
        rfm,
    ),
    (
        "Next product line",
        "Consecutive deliveries per ID. Same-day ties use transaction ID.",
        journey,
    ),
    (
        "Prime order value · ₹",
        "Compare within tier before testing membership offers.",
        "select if(prime,'Prime','Standard') membership,avg(amount) aov,count(*)/count(distinct customer_id) frequency from f where status='Delivered' group by 1",
    ),
    (
        "Repeat after 30+ days · %",
        "First observed delivery cohorts with 30 days of follow-up. Recent cohorts have shorter exposure.",
        cohort,
    ),
    (
        "Spend by age · ₹ per buying ID",
        "Keep unknown ages separate.",
        "select age_band,sum(amount)/count(distinct customer_id) spend from f where status='Delivered' group by 1 order by 1",
    ),
    (
        "Leading SKUs · ₹ lakh",
        "Check units and returns in the table before allocating space.",
        "select product_id,sum(revenue)/1e5 lakh,sum(units) ordered,avg(stars) score,100*avg(returned) return_pct,max(product_name) item from f group by 1 order by 2 desc limit 10",
    ),
    (
        "Most purchased brands · units",
        "Compare with revenue share to distinguish volume from value.",
        "select brand,sum(units) ordered from f group by 1 order by 2 desc limit 10",
    ),
    (
        "Monthly demand · units",
        "Order volume guides planning. Stock levels are unavailable.",
        "select period,sum(units) ordered from f group by 1 order by 1",
    ),
    (
        "Customer scores · rated orders",
        "Inspect lower ratings by product line. Text is unavailable.",
        "select stars,count(*) responses from f where stars is not null group by 1 order by 1",
    ),
    (
        "Launch year demand · units",
        "Only orders in the catalog launch year. Exposure varies.",
        "select launch_year,sum(units) ordered from f where yr=launch_year group by 1 order by 1",
    ),
    (
        "Delivery speed · days",
        "Investigate slower tiers. No promised dates for SLA checks.",
        "select tier,avg(days_taken) mean_days,median(days_taken) typical from f where status='Delivered' group by 1 order by 2 desc",
    ),
    (
        "Payment mix · %",
        "Use year filters to compare adoption. Attempts are unavailable.",
        "select payment,100*count(*)/sum(count(*)) over() pct from f group by 1 order by 2 desc",
    ),
    (
        "Returns · % of orders",
        "Use cancellation rates in the table to separate outcomes.",
        "select line,100*avg(returned) return_pct,100*avg((status='Cancelled')::int) cancel_pct from f group by 1 order by 2 desc",
    ),
    (
        "Service proxy · customer stars",
        "Rated delivered orders only. No complaint records.",
        "select service,avg(stars) score,count(stars) responses from f where status='Delivered' group by 1",
    ),
    (
        "Delivery reliability · 90th percentile days",
        "Review slow tails by state. Suppliers are unidentified.",
        "select state,quantile_cont(days_taken,.9) p90 from f where status='Delivered' group by 1 order by 2 desc",
    ),
    (
        "Forecast · ₹ crore",
        "Seasonal naïve scenario repeats each month from one year earlier. Requires complete monthly coverage.",
        """with m as (select date_trunc('month',day_key) dt,sum(revenue)/1e7 cr from f group by 1) select strftime(dt+interval 1 year,'%Y-%m') future_month,cr from m where dt>(select max(dt)-interval 1 year from m) qualify count(*) over()=12 order by 1""",
    ),
    (
        "Brand price positioning · ₹",
        "Compare median unit prices within one line. Internal comparison only.",
        "select brand,median(price) typical_price from f group by 1 order by 2 desc",
    ),
    (
        "Cross-line opportunities · transitions",
        "Validate bundles experimentally. Orders have no basket key.",
        journey.replace("is not null", "<>line"),
    ),
    (
        "Seasonal demand · units per selling day",
        "Use repeated peaks to plan capacity.",
        "select mo,sum(units)/count(distinct day_key) daily_units from f group by 1 order by 1",
    ),
    (
        "Non-delivered orders · %",
        "Review spikes against the alert threshold above.",
        "select period,100*avg((status<>'Delivered')::int) exceptions_pct from f group by 1 order by 1",
    ),
]

# Shared computations used by the richer dashboard views.
import insights as detail

for number, query in {
    2: detail.monthly,
    5: detail.growth,
    13: detail.prime,
    14: detail.retention,
    15: detail.ages,
    20: detail.launch,
    22: detail.payments,
    26: detail.forecast,
}.items():
    title, note, _ = charts[number - 1]
    if number == 14:
        title, note = (
            "Annual cohort retention · %",
            "Delivered buyers active in each subsequent calendar year. Year zero is 100%. Select All years for follow-up.",
        )
    if number == 16:
        title = "Product rankings"
    charts[number - 1] = (title, note, query)
charts[15] = ("Product rankings", *charts[15][1:])
