-- M26: why a task went to its agent and model (seat model, specialist, fallback), shown on the Workers screen
ALTER TABLE tasks ADD COLUMN routed TEXT;
