"""Shared analyses. f always means the currently selected transactions."""

retention = """
with visits as (
 select distinct customer_id, yr from f where status='Delivered'
), acquired as (
 select customer_id,min(yr) cohort_year from visits group by 1
), sizes as (
 select cohort_year,count(*) buyers from acquired group by 1
), activity as (
 select cohort_year,yr,count(*) active_ids
 from visits join acquired using(customer_id) group by 1,2
)
select cohort_year,yr-cohort_year years_later,buyers,coalesce(active_ids,0) retained,
100*coalesce(active_ids,0)/buyers retained_pct
from sizes cross join (select distinct yr from f)
left join activity using(cohort_year,yr)
where yr>=cohort_year order by 1,2"""
observed = """
with people as (select customer_id,year(min(day_key)) cohort_year,
count(*) orders,sum(amount) spend from f where status='Delivered' group by 1)
select cohort_year,if(orders=1,'Single','Repeat') segment,count(*) buyers,
median(spend) median_inr,avg(spend) mean_inr,quantile_cont(spend,.9) p90_inr
from people group by 1,2 order by 1,2"""
payments = """select yr,payment,100*count(*)/sum(count(*)) over(partition by yr) pct
from f group by 1,2 order by 1,2"""
events = """
with windows as (select yr,event_name,min(day_key) a,max(day_key) b
from dashboard where event_name is not null group by 1,2),
daily as (select day_key,sum(revenue)/1e5 lakh from f group by 1),
calendar as (select distinct day_key,yr from dashboard where yr in (select distinct yr from f))
select event_name,case when c.day_key<a then 'Before' when c.day_key>b then 'After' else 'During' end phase,
avg(coalesce(lakh,0)) daily_lakh,count(*) observed_days
from windows join calendar c on c.yr=windows.yr and c.day_key between a-7 and b+7
left join daily using(day_key) group by 1,2 order by 1,2"""
annual_mix = """
with grouped as (select yr,line,sum(revenue)/1e7 cr,sum(units) ordered from f group by 1,2),
shares as (select *,100*cr/nullif(sum(cr) over(partition by yr),0) share_pct from grouped)
select *,100*(cr/nullif(lag(cr) over w,0)-1) growth_pct,share_pct-lag(share_pct) over w change_pp
from shares window w as (partition by line order by yr) order by yr desc,cr desc"""
growth = """with buyers as (select customer_id,min(yr) first_year from f group by 1),
g as (select yr,count(distinct customer_id) customers,count(distinct product_id) assortment,
count(distinct city) cities,count(distinct state) states,count(distinct customer_id) filter(yr=first_year) first_in_scope
from f join buyers using(customer_id) group by 1)
select *,100*(customers/lag(customers) over(order by yr)-1) growth_pct from g order by yr"""
forecast = """with m as (select date_trunc('month',day_key) dt,sum(revenue)/1e7 cr,sum(units) ordered from f group by 1)
select strftime(dt+interval 1 year,'%Y-%m') future_month,cr,ordered from m
where dt>(select max(dt)-interval 1 year from m) qualify count(*) over()=12 order by 1"""
monthly = """with seen as (select customer_id,min(period) first_month from f group by 1)
select period,count(*)/day(last_day(max(day_key))) daily_orders,sum(revenue)/1e7 sales_cr,
sum(revenue)/1e5/day(last_day(max(day_key))) daily_lakh,
count(distinct customer_id) filter(first_month=period) first_in_scope,
100*avg((status!='Delivered')::int) exception_pct
from f join seen using(customer_id) group by 1 order by 1 desc limit 12"""
prime = """with p as (select prime,customer_id,count(*) n,sum(amount) spend from f where status='Delivered' group by 1,2)
select if(prime,'Prime','Standard') membership,sum(spend)/sum(n) aov,avg(n) frequency,
100*avg((n>1)::int) repeat_pct,avg(spend) spend_inr from p group by 1"""
ages = """select age_band,sum(amount)/count(distinct customer_id) spend,mode(line order by line) favourite,
mode(state order by state) leading_state,count(*)/count(distinct customer_id) frequency
from f where status='Delivered' group by 1 order by 1"""
brands = """select yr,brand,sum(revenue)/1e7 cr,100*sum(revenue)/nullif(sum(sum(revenue)) over(partition by yr),0) share_pct,
median(price) price_inr,sum(units) ordered from f group by 1,2 order by 1 desc,3 desc"""
discounts = """select floor(discount/5)*5 discount_floor,sum(units) ordered,sum(revenue)/1e7 sales_cr,
avg(units) units_per_order,corr(price,units) price_units_r from f group by 1 order by 1"""
tiers = """with t as (select yr,tier,sum(revenue)/1e7 cr from f group by 1,2)
select *,100*(cr/nullif(lag(cr) over(partition by tier order by yr),0)-1) growth_pct from t order by yr desc,tier"""
trajectory = """with seq as (select customer_id,day_key,amount,line,
row_number() over(partition by customer_id order by day_key,transaction_id) nth from f where status='Delivered')
select least(nth,5) purchase_stage,count(distinct customer_id) buyers,avg(amount) aov,mode(line order by line) favourite from seq group by 1 order by 1"""
quality = """select line,count(stars) rated,avg(stars) mean_stars,100*avg(returned) return_pct,
corr(stars,returned) score_return_r,corr(stars,amount) score_amount_r
from f group by 1 order by 2 desc"""
launch = """select launch_year,sum(units) ordered,count(distinct product_id) skus,
sum(units)/count(distinct product_id) per_sku,sum(revenue)/1e7 cr,avg(stars) customer_score
from f where yr=launch_year group by 1 order by 1"""
calendar = """select yr,event_name,min(day_key) first_order,max(day_key) last_order,
sum(units) ordered,sum(revenue)/1e7 cr from f where event_name is not null group by 1,2 order by 1 desc,3"""
extras = {
    1: annual_mix,
    3: growth,
    4: annual_mix,
    6: forecast,
    7: annual_mix,
    8: tiers,
    9: events,
    10: discounts,
    11: observed,
    12: trajectory,
    13: "select prime,line,count(*) orders,avg(amount) aov from f where status='Delivered' group by 1,2 order by 1,3 desc",
    14: observed,
    16: launch,
    17: brands,
    18: forecast,
    19: quality,
    20: brands,
    21: "select city,avg(days_taken) days_mean,count(days_taken) measured,corr(days_taken,stars) speed_score_r from f where status='Delivered' group by 1 order by 2 desc",
    23: quality,
    24: quality,
    25: "select service,quantile_cont(days_taken,.9) p90,avg(fee) mean_fee_inr from f where status='Delivered' group by 1",
    27: brands,
    29: calendar,
    30: monthly,
}

# Backtest a simple risk table. Both cutoffs use equal 90-day lookbacks.
risk = """with cutoff as (select max(day_key) last_day_seen,min(day_key) first_day_seen from f),
windows as (select 'Calibration' phase,last_day_seen-180 t from cutoff where last_day_seen-first_day_seen>=269
union all select 'Holdout',last_day_seen-90 from cutoff where last_day_seen-first_day_seen>=269),
sample as (select phase,customer_id,t-max(day_key) filter(day_key<=t) recency,
count(*) filter(day_key>t)=0 inactive from windows join f on day_key between t-89 and t+90
where status='Delivered' group by phase,customer_id,t having count(*) filter(day_key<=t)>0),
rates as (select phase,case when recency<30 then '00–29 days' when recency<60 then '30–59 days' else '60–89 days' end last_delivery,
count(*) buyers,100*avg(inactive::int) inactive_pct from sample group by 1,2)
select last_delivery,a.buyers calibration_n,a.inactive_pct expected_pct,b.buyers holdout_n,b.inactive_pct observed_pct
from rates a join rates b using(last_delivery) where a.phase='Calibration' and b.phase='Holdout' order by 1"""
extras[26] = risk
