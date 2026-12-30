-- Reconcile status totals without rounding to crores.
SELECT status,count(*) orders,sum(amount) booked,sum(revenue) delivered FROM sales GROUP BY status;
-- Four-table join. Cohorts here start at the first order of any status.
SELECT year(c.first_seen) cohort,d.yr,p.subcategory,count(*) deliveries,sum(t.amount) sales_inr
FROM transactions t JOIN customers c USING(customer_id)
JOIN products p USING(product_id) JOIN time_dimension d USING(day_key)
WHERE t.status='Delivered' GROUP BY 1,2,3 ORDER BY 1,2,3;
-- Hold out the latest year and repeat prior-year monthly values.
WITH monthly AS (SELECT yr,mo,sum(revenue) actual FROM sales GROUP BY 1,2)
SELECT a.yr,100*sum(abs(a.actual-b.actual))/sum(a.actual) wape_pct
FROM monthly a JOIN monthly b ON a.yr=b.yr+1 AND a.mo=b.mo
GROUP BY 1 ORDER BY 1 DESC;
