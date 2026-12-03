SELECT
    COALESCE(SUM(line_total), 0) AS total_revenue,
    COUNT(*) AS transaction_count,
    COALESCE(SUM(quantity), 0) AS units_sold,
    CASE
        WHEN COUNT(*) = 0 THEN 0
        ELSE SUM(line_total) / COUNT(*)
    END AS average_transaction_value
FROM sales_transactions;

SELECT transaction_date, SUM(line_total) AS revenue, COUNT(*) AS transactions
FROM sales_transactions
GROUP BY transaction_date
ORDER BY transaction_date;

SELECT transaction_hour, SUM(line_total) AS revenue, COUNT(*) AS transactions
FROM sales_transactions
GROUP BY transaction_hour
ORDER BY transaction_hour;

SELECT category, SUM(line_total) AS revenue, SUM(quantity) AS units, COUNT(*) AS transactions
FROM sales_transactions
GROUP BY category
ORDER BY revenue DESC;

SELECT product_name, category, SUM(line_total) AS revenue, SUM(quantity) AS units, COUNT(*) AS transactions
FROM sales_transactions
GROUP BY product_name, category
ORDER BY revenue DESC
LIMIT 10;

SELECT payment_method, COUNT(*) AS transactions, SUM(line_total) AS revenue
FROM sales_transactions
GROUP BY payment_method
ORDER BY transactions DESC;

SELECT transaction_timestamp, transaction_id, product_name, quantity, unit_price, line_total, payment_method, store_location
FROM sales_transactions
ORDER BY transaction_timestamp DESC, transaction_id DESC
LIMIT 10;

SELECT COUNT(*) AS rejected_records
FROM rejected_transactions;

SELECT run_id, started_at, finished_at, extracted_count, inserted_count, rejected_count, duplicate_count, status, error_message
FROM pipeline_runs
ORDER BY run_id DESC
LIMIT 10;
