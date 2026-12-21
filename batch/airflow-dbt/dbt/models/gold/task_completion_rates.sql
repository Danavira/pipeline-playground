-- Completions per (persona, day_number).
-- Answers: how far do users progress into a persona's task sequence?
-- High day-30 completions = strong retention signal.
{{
  config(
    engine   = 'SummingMergeTree',
    order_by = '(persona_id, day_number)',
  )
}}

SELECT
    a.persona_id,
    p.name          AS persona_name,
    p.category      AS persona_category,
    a.day_number,
    count()         AS total_completions,
    countDistinct(a.user_id) AS distinct_users
FROM {{ ref('stg_user_activity') }} AS a
INNER JOIN {{ ref('stg_personas') }} AS p ON a.persona_id = p.id
GROUP BY ALL
