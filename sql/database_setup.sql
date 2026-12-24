
-- Creates the financial intelligence database and its relational tables.
-- Stores company information and annual financial records extracted from SEC filings. All monetary values are in millions of USD.

CREATE DATABASE IF NOT EXISTS financial_intelligence;

USE financial_intelligence;

CREATE TABLE IF NOT EXISTS companies (
    company VARCHAR(50) PRIMARY KEY,
    company_name VARCHAR(100) NOT NULL,
    ticker VARCHAR(10) NOT NULL UNIQUE,
    industry VARCHAR(50) NOT NULL,
    cik VARCHAR(10) NOT NULL
);

CREATE TABLE IF NOT EXISTS annual_financials (
    company VARCHAR(50) NOT NULL,
    fiscal_year_end DATE NOT NULL,
    year_ended INT NOT NULL,
    revenue DECIMAL(18,2),
    operating_income DECIMAL(18,2),
    net_income DECIMAL(18,2),
    assets DECIMAL(18,2),
    liabilities DECIMAL(18,2),
    equity DECIMAL(18,2),
    temporary_equity DECIMAL(18,2),
    operating_cash_flow DECIMAL(18,2),
    capital_expenditures DECIMAL(18,2),
    balance_sheet_filing VARCHAR(30),
    liabilities_derived BOOLEAN,
    liabilities_source VARCHAR(100),
    temporary_equity_source VARCHAR(255),
    operating_margin DECIMAL(10,2),
    free_cash_flow DECIMAL(18,2),

    PRIMARY KEY (company, fiscal_year_end),
    FOREIGN KEY (company) REFERENCES companies(company)
);


-- Inserts company information for industry and financial comparisons.

INSERT INTO companies
    (company, company_name, ticker, industry, cik)
VALUES
    ('visa', 'Visa Inc.', 'V', 'Payment Services', '1403161'),
    ('mastercard', 'Mastercard Inc.', 'MA', 'Payment Services', '1141391'),
    ('apple', 'Apple Inc.', 'AAPL', 'Technology', '320193'),
    ('microsoft', 'Microsoft Corporation', 'MSFT', 'Technology', '789019'),
    ('walmart', 'Walmart Inc.', 'WMT', 'Retail', '104169'),
    ('target', 'Target Corporation', 'TGT', 'Retail', '27419'),
    ('nvidia', 'NVIDIA Corporation', 'NVDA', 'Semiconductors', '1045810'),
    ('amd', 'Advanced Micro Devices Inc.', 'AMD', 'Semiconductors', '2488'),
    ('tesla', 'Tesla Inc.', 'TSLA', 'Automotive', '1318605'),
    ('general_motors', 'General Motors Company', 'GM', 'Automotive', '1467858');

