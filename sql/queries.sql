.headers on
.mode column

-- 1. rates vs penalty share
SELECT  m.year,
        ROUND(SUM(CASE WHEN m.measure = 'AMI'
                       THEN m.predicted_rate * m.discharges END)
            / SUM(CASE WHEN m.measure = 'AMI' THEN m.discharges END), 2) AS ami_rate,
        ROUND(SUM(CASE WHEN m.measure = 'HF'
                       THEN m.predicted_rate * m.discharges END)
            / SUM(CASE WHEN m.measure = 'HF' THEN m.discharges END), 2)  AS hf_rate,
        ROUND(SUM(CASE WHEN m.measure = 'PN'
                       THEN m.predicted_rate * m.discharges END)
            / SUM(CASE WHEN m.measure = 'PN' THEN m.discharges END), 2)  AS pn_rate,
        (SELECT ROUND(100.0 * AVG(penalised), 1)
           FROM hospital_year h WHERE h.year = m.year)                   AS pct_penalised
FROM    measure_year m
WHERE   m.core3 = 1 AND m.discharges IS NOT NULL
GROUP BY m.year
ORDER BY m.year;

-- 2. heart failure by decile of CMS expected rate
WITH ranked AS (
    SELECT  ccn, err, expected_rate,
            NTILE(10) OVER (ORDER BY expected_rate) AS expected_decile
    FROM    measure_year
    WHERE   measure = 'HF'
      AND   year = (SELECT MAX(year) FROM measure_year)
      AND   expected_rate IS NOT NULL
)
SELECT  expected_decile,
        COUNT(*)                                                     AS hospitals,
        ROUND(AVG(expected_rate), 2)                                 AS mean_expected_rate,
        ROUND(AVG(err), 4)                                           AS mean_err,
        ROUND(100.0 * AVG(CASE WHEN err > 1 THEN 1.0 ELSE 0 END), 1) AS pct_over_1
FROM    ranked
GROUP BY expected_decile
ORDER BY expected_decile;

-- 3. states with 20 or more hospitals
SELECT  h.state,
        COUNT(*)                            AS hospitals,
        ROUND(100.0 * AVG(hy.penalised), 1) AS pct_penalised,
        ROUND(AVG(hy.err_core3_wtd), 4)     AS mean_err,
        ROUND(AVG(hy.care_transition), 1)   AS mean_care_transition
FROM    hospital_year hy
JOIN    hospital h ON h.ccn = hy.ccn
WHERE   hy.year = (SELECT MAX(year) FROM hospital_year)
GROUP BY h.state
HAVING  COUNT(*) >= 20
ORDER BY pct_penalised DESC;

-- 4. persistence since 2018
WITH recent AS (
    SELECT ccn, COUNT(*) AS years_present, SUM(penalised) AS years_penalised
    FROM   hospital_year
    WHERE  year >= 2018
    GROUP BY ccn
)
SELECT  CASE WHEN years_penalised = years_present THEN 'every year'
             WHEN years_penalised = 0             THEN 'never'
             ELSE 'crossed the line at least once' END      AS pattern,
        COUNT(*)                                            AS hospitals,
        ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS pct
FROM    recent
WHERE   years_present = (SELECT COUNT(DISTINCT year) FROM hospital_year WHERE year >= 2018)
GROUP BY pattern
ORDER BY hospitals DESC;

-- 5. biggest improvers, 300+ discharges
WITH bounds AS (
    SELECT MIN(year) AS y0, MAX(year) AS y1 FROM hospital_year
),
paired AS (
    SELECT  a.ccn, a.err_core3_wtd AS err_start, b.err_core3_wtd AS err_end,
            b.discharges_core3 AS discharges
    FROM    hospital_year a
    JOIN    hospital_year b ON b.ccn = a.ccn
    JOIN    bounds ON a.year = bounds.y0 AND b.year = bounds.y1
)
SELECT  h.hospital_name, h.state, h.ownership_group,
        ROUND(p.err_start, 3)             AS err_start,
        ROUND(p.err_end, 3)               AS err_end,
        ROUND(p.err_end - p.err_start, 3) AS change
FROM    paired p
JOIN    hospital h ON h.ccn = p.ccn
WHERE   p.discharges >= 300
ORDER BY change ASC
LIMIT 15;
