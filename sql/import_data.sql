
-- Imports the cleaned financial dataset into the MySQL database.
-- Preserves missing financial values as NULL and converts Python boolean values into MySQL-compatible values.

USE financial_intelligence;

LOAD DATA LOCAL INFILE
-- please change to your own path to the dataset
'C:/Users/anton/Desktop/Financial Intelligence Project/data/clean/annual_financials.csv'
INTO TABLE annual_financials
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 ROWS
(
    company,
    fiscal_year_end,
    year_ended,
    @revenue,
    @operating_income,
    @net_income,
    @assets,
    @liabilities,
    @equity,
    @temporary_equity,
    @operating_cash_flow,
    @capital_expenditures,
    @balance_sheet_filing,
    @liabilities_derived,
    @liabilities_source,
    @temporary_equity_source,
    @operating_margin,
    @free_cash_flow
)
SET
    revenue = NULLIF(@revenue, ''),
    operating_income = NULLIF(@operating_income, ''),
    net_income = NULLIF(@net_income, ''),
    assets = NULLIF(@assets, ''),
    liabilities = NULLIF(@liabilities, ''),
    equity = NULLIF(@equity, ''),
    temporary_equity = NULLIF(@temporary_equity, ''),
    operating_cash_flow = NULLIF(@operating_cash_flow, ''),
    capital_expenditures = NULLIF(@capital_expenditures, ''),
    balance_sheet_filing = NULLIF(@balance_sheet_filing, ''),
    liabilities_derived = CASE
        WHEN LOWER(@liabilities_derived) = 'true' THEN 1
        WHEN LOWER(@liabilities_derived) = 'false' THEN 0
        ELSE NULL
    END,
    liabilities_source = NULLIF(@liabilities_source, ''),
    temporary_equity_source = NULLIF(@temporary_equity_source, ''),
    operating_margin = NULLIF(@operating_margin, ''),
    free_cash_flow = NULLIF(@free_cash_flow, '');

SHOW WARNINGS;
