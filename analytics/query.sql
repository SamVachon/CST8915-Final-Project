-- Input alias: orders; output alias: results.
-- Event time is stable across worker retries; distinct IDs prevent double-counting
-- within the same event-time window.
SELECT System.Timestamp() AS window_end,
       category,
       COUNT(DISTINCT order_id) AS fulfilled_orders
INTO results
FROM orders TIMESTAMP BY fulfilled_at
WHERE event_type = 'fulfilled'
GROUP BY TumblingWindow(minute, 1), category;
