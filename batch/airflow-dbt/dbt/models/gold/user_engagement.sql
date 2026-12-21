-- Daily active users and new signups over time.
-- Answers: is the app growing? Are users returning?
{{
  config(
    engine   = 'SummingMergeTree',
    order_by = 'activity_date',
  )
}}

WITH daily_activity AS (
    SELECT
        completed_date              AS activity_date,
        countDistinct(user_id)      AS dau
    FROM {{ ref('stg_user_activity') }}
    GROUP BY completed_date
),
daily_signups AS (
    SELECT
        toDate(created_at)          AS signup_date,
        count()                     AS new_users,
        countIf(is_premium = 1)     AS new_premium_users
    FROM {{ ref('stg_users') }}
    GROUP BY toDate(created_at)
)
SELECT
    coalesce(a.activity_date, s.signup_date)    AS activity_date,
    coalesce(a.dau, 0)                          AS dau,
    coalesce(s.new_users, 0)                    AS new_users,
    coalesce(s.new_premium_users, 0)            AS new_premium_users
FROM daily_activity AS a
FULL OUTER JOIN daily_signups AS s ON a.activity_date = s.signup_date
