
-- Creates a financial KPI view using historical SEC financial data.
-- Calculates growth, profitability, financial health, cash flow, and capital investment metrics for company and industry analysis.

USE financial_intelligence;

CREATE OR REPLACE VIEW financial_kpis AS

WITH historical_data AS (
    SELECT
        f.*,
        c.company_name,
        c.ticker,
        c.industry,

        LAG(year_ended) OVER (
            PARTITION BY f.company
            ORDER BY fiscal_year_end
        ) AS previous_year,

        LAG(revenue) OVER (
            PARTITION BY f.company
            ORDER BY fiscal_year_end
        ) AS previous_revenue,

        LAG(net_income) OVER (
            PARTITION BY f.company
            ORDER BY fiscal_year_end
        ) AS previous_net_income,

        LAG(assets) OVER (
            PARTITION BY f.company
            ORDER BY fiscal_year_end
        ) AS previous_assets,

        LAG(equity) OVER (
            PARTITION BY f.company
            ORDER BY fiscal_year_end
        ) AS previous_equity

    FROM annual_financials AS f
    JOIN companies AS c
        ON f.company = c.company
)

SELECT
    *,

    CASE
        WHEN previous_year = year_ended - 1
        THEN ROUND(
            (revenue - previous_revenue)
            / NULLIF(previous_revenue, 0) * 100, 2
        )
    END AS revenue_yoy_growth,

    CASE
        WHEN previous_year = year_ended - 1
            AND previous_net_income > 0
        THEN ROUND(
            (net_income - previous_net_income)
            / previous_net_income * 100, 2
        )
    END AS net_income_yoy_growth,

    ROUND(
        net_income / NULLIF(revenue, 0) * 100, 2
    ) AS net_profit_margin,

    ROUND(
        liabilities / NULLIF(assets, 0) * 100, 2
    ) AS liabilities_to_assets,

    CASE
        WHEN previous_year = year_ended - 1
        THEN ROUND(
            net_income
            / NULLIF((assets + previous_assets) / 2, 0)
            * 100, 2
        )
    END AS return_on_assets,

    CASE
        WHEN previous_year = year_ended - 1
            AND equity > 0
            AND previous_equity > 0
        THEN ROUND(
            net_income
            / ((equity + previous_equity) / 2)
            * 100, 2
        )
    END AS return_on_equity,

    ROUND(
        free_cash_flow / NULLIF(revenue, 0) * 100, 2
    ) AS free_cash_flow_margin,

    ROUND(
        operating_cash_flow / NULLIF(revenue, 0) * 100, 2
    ) AS operating_cash_flow_margin,

    ROUND(
        capital_expenditures / NULLIF(revenue, 0) * 100, 2
    ) AS capex_intensity

FROM historical_data;

-- Compares company profitability against its industry peers

SELECT
    company_name,
    industry,
    year_ended,
    operating_margin,

    ROUND(
        AVG(operating_margin) OVER (
            PARTITION BY industry
        ), 2
    ) AS industry_avg_margin,

    ROUND(
        operating_margin - AVG(operating_margin) OVER (
            PARTITION BY industry
        ), 2
    ) AS margin_vs_industry,

    RANK() OVER (
        PARTITION BY industry
        ORDER BY operating_margin DESC
    ) AS industry_rank

FROM financial_kpis
WHERE year_ended = 2025
ORDER BY industry, industry_rank;

-- Calculates the compound annual revenue growth rate for each company between 2015 and 2025. Long-term revenue growth 

WITH growth_data AS (
    SELECT
        company_name,
        industry,
        MAX(CASE WHEN year_ended = 2015
            THEN revenue END) AS revenue_2015,
        MAX(CASE WHEN year_ended = 2025
            THEN revenue END) AS revenue_2025
    FROM financial_kpis
    GROUP BY company_name, industry
)

SELECT
    company_name,
    industry,
    revenue_2015,
    revenue_2025,

    ROUND(
        (
            POWER(
                revenue_2025 / NULLIF(revenue_2015, 0),
                1.0 / 10
            ) - 1
        ) * 100, 2
    ) AS revenue_cagr

FROM growth_data
ORDER BY revenue_cagr DESC;

-- Calculates a three-year rolling average of annual revenue growth to identify historical performance trends. Three-year revenue growth trends

SELECT
    company_name,
    year_ended,
    revenue,
    revenue_yoy_growth,

    ROUND(
        AVG(revenue_yoy_growth) OVER (
            PARTITION BY company
            ORDER BY fiscal_year_end
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ), 2
    ) AS rolling_3yr_growth

FROM financial_kpis
ORDER BY company_name, fiscal_year_end;

-- Compares company financial health and profitability for 2025.

SELECT
    company_name,
    industry,
    year_ended,
    net_profit_margin,
    return_on_assets,
    return_on_equity,
    liabilities_to_assets

FROM financial_kpis
WHERE year_ended = 2025
ORDER BY return_on_assets DESC;

-- Compares cash flow generation and capital investment in 2025.

SELECT
    company_name,
    industry,
    year_ended,
    operating_cash_flow,
    capital_expenditures,
    free_cash_flow,
    operating_cash_flow_margin,
    free_cash_flow_margin,
    capex_intensity

FROM financial_kpis
WHERE year_ended = 2025
ORDER BY free_cash_flow_margin DESC;

-- Creates an executive financial performance scorecard.
-- Combines revenue growth, profitability, cash flow, and industry peer comparisons into one reusable view.

CREATE OR REPLACE VIEW executive_scorecard AS

WITH peer_comparison AS (
    SELECT
        company,
        company_name,
        industry,
        year_ended,
        revenue,
        revenue_yoy_growth,
        operating_margin,
        net_profit_margin,
        free_cash_flow,
        free_cash_flow_margin,
        capex_intensity,
        return_on_assets,
        return_on_equity,

        AVG(operating_margin) OVER (
            PARTITION BY industry, year_ended
        ) AS peer_avg_operating_margin,

        AVG(free_cash_flow_margin) OVER (
            PARTITION BY industry, year_ended
        ) AS peer_avg_fcf_margin,

        RANK() OVER (
            PARTITION BY industry, year_ended
            ORDER BY operating_margin DESC
        ) AS peer_profitability_rank

    FROM financial_kpis
)

SELECT
    company,
    company_name,
    industry,
    year_ended,
    revenue,
    revenue_yoy_growth,
    operating_margin,
    net_profit_margin,
    free_cash_flow,
    free_cash_flow_margin,
    capex_intensity,
    return_on_assets,
    return_on_equity,

    ROUND(peer_avg_operating_margin, 2)
        AS peer_avg_operating_margin,

    ROUND(operating_margin - peer_avg_operating_margin, 2)
        AS operating_margin_vs_peers,

    ROUND(peer_avg_fcf_margin, 2)
        AS peer_avg_fcf_margin,

    ROUND(free_cash_flow_margin - peer_avg_fcf_margin, 2)
        AS fcf_margin_vs_peers,

    peer_profitability_rank

FROM peer_comparison;


-- Retrieves historical financial data for Excel forecasting. All financial amounts are in millions of USD.

SELECT
    company,
    company_name,
    industry,
    fiscal_year_end,
    year_ended,
    revenue,
    operating_income,
    net_income,
    operating_cash_flow,
    capital_expenditures,
    free_cash_flow,
    operating_margin,
    net_profit_margin,
    revenue_yoy_growth

FROM financial_kpis
ORDER BY company, fiscal_year_end;
