{{
  config(
    engine    = 'ReplacingMergeTree',
    order_by  = 'id',
    unique_key = 'id',
  )
}}

SELECT
    id,
    email,
    is_premium,
    created_at,
    updated_at,
    _loaded_at
FROM {{ source('playground_raw', 'users') }}
