-- Completions per persona per week.
-- Answers: which personas are users actually engaging with?
{{
  config(
    engine   = 'SummingMergeTree',
    order_by = '(persona_id, completed_year, completed_week)',
  )
}}

SELECT
    a.persona_id,
    p.name                          AS persona_name,
    p.category                      AS persona_category,
    a.completed_year,
    a.completed_week,
    count()                         AS total_completions,
    countDistinct(a.user_id)        AS distinct_users
FROM {{ ref('stg_user_activity') }} AS a
INNER JOIN {{ ref('stg_personas') }} AS p ON a.persona_id = p.id
GROUP BY ALL
