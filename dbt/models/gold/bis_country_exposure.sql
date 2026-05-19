-- Net cross-border exposure (claims minus liabilities, stocks) per reporting
-- country / counterparty country pair, per quarter.
-- Negative net_exposure means the reporting country owes more than it is owed.
{{
  config(
    engine   = 'MergeTree',
    order_by = '(rep_country, cp_country, period)',
  )
}}

WITH claims AS (
    SELECT
        o.period,
        o.period_year,
        o.period_quarter,
        o.period_date,
        s.rep_country,
        s.rep_country_label,
        s.cp_country,
        s.cp_country_label,
        sum(o.value) AS total_claims
    FROM {{ ref('stg_bis_observations') }} AS o
    INNER JOIN {{ ref('stg_bis_series') }} AS s ON o.series_key = s.series_key
    WHERE s.position = 'C' AND s.measure = 'S'
    GROUP BY ALL
),
liabilities AS (
    SELECT
        o.period,
        s.rep_country,
        s.cp_country,
        sum(o.value) AS total_liabilities
    FROM {{ ref('stg_bis_observations') }} AS o
    INNER JOIN {{ ref('stg_bis_series') }} AS s ON o.series_key = s.series_key
    WHERE s.position = 'L' AND s.measure = 'S'
    GROUP BY ALL
)
SELECT
    c.period,
    c.period_year,
    c.period_quarter,
    c.period_date,
    c.rep_country,
    c.rep_country_label,
    c.cp_country,
    c.cp_country_label,
    c.total_claims,
    coalesce(l.total_liabilities, 0)                         AS total_liabilities,
    c.total_claims - coalesce(l.total_liabilities, 0)        AS net_exposure
FROM claims AS c
LEFT JOIN liabilities AS l
    ON  c.period      = l.period
    AND c.rep_country = l.rep_country
    AND c.cp_country  = l.cp_country
