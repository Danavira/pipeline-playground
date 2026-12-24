{{
  config(
    engine    = 'ReplacingMergeTree',
    order_by  = '(persona_id, day_number)',
    unique_key = '(persona_id, day_number)',
  )
}}

SELECT
    id,
    persona_id,
    day_number,
    title,
    description,
    created_at,
    _loaded_at
FROM {{ source('playground_raw', 'generated_tasks') }}
