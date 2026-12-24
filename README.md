# Corporate Financial Intelligence & Forecasting Project

**Purpose:** Analyze financial performance of some top public companies and compare them with eachother and forecast future financial results.

**Tools:** Python, MySQL, Excel, Power BI, Power Query and DAX

**Dataset:** 10 companies across 5 industries, with 110 annual financial records from 2015 to 2025.

## Key findings

**Results:**

In 2025, 10 companies generated a combined revenue of about **$1.997 trillion** and about **$317.6 billion** in free cash flow.

Revenue increased by **88.8%** between 2015 and 2025.

Payment services had the highest average operating margin at **58.8%**, and automotive had the lowest at **3.1%** (among sampled industries).

The Projected revenue for 2028 ranges from **$2.78 trillion** under the downside scenario to **$3.23 trillion** under the upside scenario, with a base estimate of **$3.00 trillion**.

The model achieved a MAPE (Mean Absolute Percentage Error) of **21.65%** compared with **22.93%** for the benchmark, outperforming it in **70%** of historical tests.

## Power BI dashboards

### 1. Executive Overview

Summarizes revenue, net income, free cash flow, operating margin and revenue growth. Users can filter by company, industry and reporting year to compare financial performance.

![Executive Overview](docs/images/Executive%20Overview.png)

### 2. Historical Performance

Shows how revenue, profitability, cash flow, capital spending, debt levels and financial returns changed from 2015 to 2025.

![Historical Performance](docs/images/Historical%20Performance.png)

### 3. Benchmarking

Compares companies with the average performance of their sampled industry peers. Includes profitability comparisons, performance gaps and rankings. For example, AMD's 2025 operating margin was 25.88 percentage points below the semiconductor sample average.

![Peer Benchmarking](docs/images/Benchmarking.png)

### 4. Forecast & Scenario Analysis

Projects three years of financial performance under downside, base and upside scenarios. Users can change the company, base year and scenario to see how the assumptions affect the forecast.

![Forecast and Scenario Analysis](docs/images/Forecast%20analysis.png)

## Data sources

Financial data comes from the [SEC EDGAR API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) and the [SEC Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets).

| Industry          | Companies             |
| ----------------- | --------------------- |
| Payment Services  | Visa, Mastercard      |
| Technology        | Apple, Microsoft      |
| Retail            | Walmart, Target       |
| Semiconductors    | NVIDIA, AMD           |
| Automotive        | Tesla, General Motors |

*All financial amounts are in USD millions unless stated otherwise. Reporting years represent the calendar year in which each company's fiscal year ends.*

## How the project works

### Python

Python was used to download the required financial data, make standard accounting tags (or find them), remove duplicate observations, and convert financial amounts to USD millions. Supplemental SEC data was used when certain values were unavailable via API.

Validation checks cover missing values, duplicate records, financial ratios and balance sheet consistency. Missing values are left blank rather than replaced with zeros. Exceptions and derived liabilities are documented in the validation output.

### MySQL

The cleaned data is stored in a relational database. SQL joins, common table expressions and window functions such as `LAG` are used to calculate financial metrics, compare reporting periods and rank companies within their sampled industries.

| Metric                  | Calculation                                        |
| ----------------------- | -------------------------------------------------- |
| Revenue growth          | (Current revenue − prior revenue) / prior revenue  |
| Operating margin        | Operating income / revenue                         |
| Net profit margin       | Net income / revenue                               |
| Free cash flow (FCF)    | Operating cash flow − capital expenditures         |
| FCF margin              | Free cash flow / revenue                           |
| Liabilities to assets   | Total liabilities / total assets                   |
| Return on assets (ROA)  | Net income / average assets                        |
| Return on equity (ROE)  | Net income / average equity                        |

### Excel

I created an interactive financial model with six worksheets covering historical data, assumptions, forecasts, scenarios, variance analysis and an executive summary.

Functions such as `SORT`, `UNIQUE` and `FILTER` create company and base year dropdowns and `AVERAGEIFS` and `AVERAGE` with `FILTER` calculate historical assumptions. `XLOOKUP`, `SUMIFS` and `INDEX/MATCH` are used to connect the forecasts to the underlying data.

**NOTE:** Percentage values from SQL are converted to decimals before being used in formulas.

### Power BI

Power Query imports the MySQL data and prepares it for reporting. DAX measures calculate financial KPIs, peer averages, forecasts and backtesting results. The forecasting calculations follow the same methodology as the Excel.

## Forecasting

The model uses the average financial performance of the three most recent years, including the selected base year, to estimate future growth and profitability. Base years from 2018 to 2025 are available.

| Assumption                    |  Downside |      Base |    Upside |
| ----------------------------- | --------: | --------: | --------: |
| Revenue growth                |     −3 pp | No change |     +3 pp |
| Operating margin              |     −2 pp | No change |     +2 pp |
| Net profit margin             |     −2 pp | No change |     +2 pp |
| Operating cash flow margin    |     −2 pp | No change |     +2 pp |
| Capital expenditure intensity | No change | No change | No change |

All adjustments are in percentage points (pp). Revenue grows at the selected rate each year, while income, operating cash flow and capital spending are calculated as a percentage of projected revenue.

```text
Forecast revenue = Base year revenue × (1 + growth rate)^n
Forecast operating income = Forecast revenue × operating margin
Forecast net income = Forecast revenue × net profit margin
Forecast free cash flow = Forecast operating cash flow − forecast capital expenditures
```

Here, `n` is the number of years after the base year. The Excel variance analysis compares forecasts with actual results when they are available.

## Forecast accuracy

To evaluate the revenue model, I tested forecasts using five historical base years (2018 to 2022) for each of the 10 companies. Each test forecasts three years of revenue, giving 50 cases and 150 annual predictions per model.

The benchmark assumes revenue stays unchanged from the base year. Both models are evaluated using MAPE (Mean Absolute Percentage Error), which measures how far forecasts are from actual values in percentage terms. Lower values = better.

| Metric               |                 Result |
| -------------------- | ---------------------: |
| Forecast model MAPE  |                 21.65% |
| Benchmark MAPE       |                 22.93% |
| Error reduction      | 1.28 percentage points |
| Model wins           |               35 of 50 |
| Win rate             |                    70% |

The model performed better overall, but the improvement was modest.

For example: AMD forecast based on 2022 significantly overestimated future revenue after a period of unusually high growth.

## Repository structure

| Folder           | Contents                                         |
| ---------------- | ------------------------------------------------ |
| `python/`        | Data extraction, cleaning and validation scripts |
| `sql/`           | Database setup, imports and financial queries    |
| `data/clean/`    | Cleaned financial data and validation results    |
| `excel/`         | Historical data and forecasting workbook         |
| `powerbi/`       | Power BI report and semantic model               |
| `docs/images/`   | Dashboard screenshots                            |

## How to run the project

To reproduce the project, you will need Python, MySQL, Excel and Power BI Desktop with PBIP support.

### 1. Set up Python

In Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Add your SEC contact email to the local `.env` file. Run this:

```powershell
python python/SEC_data_downloader.py
python python/clean_financial_data.py
python python/validate_data.py
```

### 2. Set up MySQL

Run `sql/database_setup.sql`, `sql/import_data.sql` and `sql/financial_analysis.sql` in that order. Adjust the CSV import path and settings for your local environment. The cleaned dataset is also included, so downloading the SEC data again is optional, unless you want new companies.

### 3. Open Excel

Open `excel/financial_forecast.xlsx` and use the Assumptions sheet to select a company, base year and scenario. If refreshing the historical data, update the Power Query path to `excel/historical_actuals.csv` or an updated export from MySQL.

### 4. Open Power BI

Open `powerbi/financial_intelligence.pbip`. Keep its Report and SemanticModel folders in the same directory. Connect to the local MySQL `financial_intelligence` database, provide your own credentials and refresh the data. Install the required MySQL connector if prompted.

## Limitations

The peer averages represent only the two sampled companies in each industry and include the selected company. Companies have different fiscal calendars, and some historical metrics are missing, including Target's operating income in 2015 and 2016.

The forecasts assume historical growth and margins continue under the selected scenario. They do not account for unexpected market changes or company guidance. Backtesting evaluates revenue only and may include later restatements of historical filings. A new SEC download may produce slightly different results.

## Disclaimer

This project was made on the side, and produces no financial guidance.

AI was used to look over the README to include things I missed, as well as look over certain parts of the code, and to make my PowerBI look nicer. I do not believe in using AI for everything or as the main source of things.

I tried my best to document how the code works, and other steps in this project. Sorry if its not clear sometimes.
