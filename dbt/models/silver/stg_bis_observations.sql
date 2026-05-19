{{
  config(
    engine       = 'ReplacingMergeTree',
    order_by     = '(series_key, period)',
    unique_key   = '(series_key, period)',
    partition_by = 'period_year',
  )
}}

SELECT
    id,
    series_id,
    series_key,
    period,
    period_year,
    period_quarter,
    period_date,
    value,
    created_at,
    updated_at,
    _loaded_at
FROM {{ source('bis_raw', 'bis_observations') }}
WHERE value IS NOT NULL
