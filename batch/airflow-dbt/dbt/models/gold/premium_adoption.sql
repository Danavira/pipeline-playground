-- Activity split between free and premium users, per week.
-- Answers: do premium users engage more? Is the premium tier driving retention?
{{
  config(
    engine   = 'SummingMergeTree',
    order_by = '(completed_year, completed_week)',
  )
}}

SELECT
    a.completed_year,
    a.completed_week,
    u.is_premium,
    count()                         AS total_completions,
    countDistinct(a.user_id)        AS distinct_users,
    avg(a.day_number)               AS avg_day_number
FROM {{ ref('stg_user_activity') }} AS a
INNER JOIN {{ ref('stg_users') }} AS u ON a.user_id = u.id
GROUP BY ALL
