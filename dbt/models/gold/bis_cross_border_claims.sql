-- Aggregate cross-border claims (stocks) by reporting country, counterparty
-- country, and currency denomination, per quarter.
-- position = 'C' (Claims), measure = 'S' (Stocks / amounts outstanding).
{{
  config(
    engine   = 'SummingMergeTree',
    order_by = '(rep_country, cp_country, denomination, period)',
  )
}}

SELECT
    o.period,
    o.period_year,
    o.period_quarter,
    o.period_date,
    s.rep_country,
    s.rep_country_label,
    s.cp_country,
    s.cp_country_label,
    s.denomination,
    s.denomination_label,
    s.instrument,
    s.instrument_label,
    sum(o.value) AS total_value_usd_millions
FROM {{ ref('stg_bis_observations') }} AS o
INNER JOIN {{ ref('stg_bis_series') }} AS s ON o.series_key = s.series_key
WHERE
    s.position = 'C'
    AND s.measure  = 'S'
GROUP BY ALL
