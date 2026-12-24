{{
  config(
    engine    = 'ReplacingMergeTree',
    order_by  = 'id',
    unique_key = 'id',
  )
}}

SELECT
    id,
    name,
    category,
    coalesce(base_template_modifiers, '') AS base_template_modifiers,
    is_active,
    created_at,
    updated_at,
    _loaded_at
FROM {{ source('playground_raw', 'personas') }}
WHERE is_active = 1
