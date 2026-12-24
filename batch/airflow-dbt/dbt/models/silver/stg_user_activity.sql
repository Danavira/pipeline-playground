{{
  config(
    engine       = 'MergeTree',
    order_by     = '(persona_id, completed_at)',
    partition_by = 'toYYYYMM(completed_at)',
  )
}}

SELECT
    id,
    user_id,
    persona_id,
    day_number,
    completed_at,
    toDate(completed_at)    AS completed_date,
    toYear(completed_at)    AS completed_year,
    toMonth(completed_at)   AS completed_month,
    toISOWeek(completed_at) AS completed_week,
    _loaded_at
FROM {{ source('playground_raw', 'user_activity') }}
