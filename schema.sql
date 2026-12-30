SET threads=4;
CREATE TEMP VIEW src AS SELECT * FROM read_parquet('data/clean/*.parquet');
CREATE TABLE products AS SELECT * FROM read_csv_auto('data/raw/amazon_india_products_catalog.csv');
ALTER TABLE products ADD PRIMARY KEY(product_id);
CREATE TABLE customers AS
SELECT customer_id, min(order_date)::date first_seen,max(order_date)::date last_seen,
count(*) orders, sum(final_amount_inr::decimal(16,2)) booked,
case when count(*)>1 then 'Repeat' else 'Single' end segment
FROM src GROUP BY 1;
ALTER TABLE customers ADD PRIMARY KEY(customer_id);
CREATE TABLE time_dimension AS SELECT d::date AS day_key,year(d) yr,quarter(d) qtr,month(d) mo,
strftime(d,'%Y-%m') period FROM generate_series((select min(order_date) from src),(select max(order_date) from src),interval 1 day) t(d);
ALTER TABLE time_dimension ADD PRIMARY KEY(day_key);
CREATE TABLE transactions AS SELECT transaction_id, customer_id,product_id,order_date::date AS day_key,
original_price_inr::decimal(16,2) list_price,discount_percent discount,discounted_price_inr::decimal(16,2) price,
quantity units,subtotal_inr::decimal(16,2) subtotal,delivery_charges::decimal(16,2) fee,final_amount_inr::decimal(16,2) amount,
customer_city city,customer_state state,customer_tier tier,customer_age_group age_band,customer_spending_tier spending,
payment_method payment,payment_family,delivery_days days_taken,delivery_type service,is_prime_member prime,
is_festival_sale festival,festival_name event_name,customer_rating stars,return_status status,possible_duplicate
FROM src ORDER BY day_key;
ALTER TABLE transactions ADD PRIMARY KEY(transaction_id);
CREATE INDEX by_customer ON transactions(customer_id);
CREATE INDEX by_product ON transactions(product_id);
CREATE INDEX by_day ON transactions(day_key);
CREATE VIEW dashboard AS SELECT t.*,p.product_name,p.category,p.subcategory AS line,p.brand,p.rating,p.launch_year,
d.yr,d.qtr,d.mo,d.period,
if(status='Delivered',amount,0) revenue, (status='Returned')::int returned
FROM transactions t JOIN products p USING(product_id)
LEFT JOIN time_dimension d USING(day_key);
CREATE VIEW sales AS SELECT a.*,c.first_seen,c.segment FROM dashboard a JOIN customers c USING(customer_id);
