import json
import csv
import os
import re
import time
import requests
import pandas as pd
from datetime import date
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from functools import lru_cache
from SEC_data_downloader import companies, recover_missing_values, reporting_date, read_statement_table


#Extracts, cleans, and standardizes annual financial data from SEC filings. Handles inconsistent accounting tags, 
#missing financial values, reporting differences, and balance sheet classifications across companies.
#Calculates financial performance metrics and exports a structured dataset for analysis


 #this dictionary contains the metrics we want to extract from the SEC data, with the metric name as the key and a list of possible accounting tags as the value
metrics = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet"
    ],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": [
    "NetIncomeLoss",
    "ProfitLoss"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "equity": [
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "StockholdersEquity"],
    "temporary_equity": [
        "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "TemporaryEquityCarryingAmount",
        "RedeemableNoncontrollingInterestEquityCarryingAmount",
        "TemporaryEquityCarryingAmountAttributableToParent"
    ],
    "operating_cash_flow": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"
    ],
    "capital_expenditures": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets"
    ]
}
flow_metrics = [
    "revenue",
    "operating_income",
    "net_income",
    "operating_cash_flow",
    "capital_expenditures"
]

#this function takes the financials dictionary, a list of tags, and a boolean indicating whether the metric is annual or not, and returns a list of valid facts for the given tags and annuality
def get_facts(financials, tags, annual):
    valid_facts = []
    for priority, tag in enumerate(tags):
        if tag not in financials:
            continue
        facts = financials[tag].get("units", {}).get("USD", [])
        for fact in facts:
            if fact.get("form") != "10-K":
                continue
            if "end" not in fact or "val" not in fact:
                continue
            if annual:
                if "start" not in fact:
                    continue
                start = date.fromisoformat(fact["start"])
                end = date.fromisoformat(fact["end"])
                days = (end - start).days
                if not 330 <= days <= 400:   #days in a year, allowing for some variation due to leap years and fiscal year differences
                    continue
            else:
                if "start" in fact:
                    continue
            record = fact.copy()
            record["source_tag"] = tag
            record["tag_priority"] = priority
            valid_facts.append(record)
    return valid_facts

#this function takes a list of facts and an end date, and returns the value of the fact with the best priority and latest filing date for the given end date
def find_value(facts, end_date):
    matches = [
        fact for fact in facts
        if fact["end"] == end_date
    ]
    if not matches:
        return None
    best_priority = min(
        fact["tag_priority"] for fact in matches
    )
    matches = [
        fact for fact in matches
        if fact["tag_priority"] == best_priority
    ]
    latest = max(
        matches,
        key=lambda fact: fact.get("filed", "")
    )
    return latest["val"]
mezzanine_labels = {
    "mastercard": ["Redeemable non-controlling interests"],
    "nvidia": ["Convertible debt conversion obligation"],
    "tesla": [
        "Redeemable noncontrolling interests in subsidiaries",
        "Convertible senior notes"
    ]
}

def normalize_label(label):
    label = re.sub(r"\(notes?\s+[^)]*\)", "", str(label), flags=re.I)
    return re.sub(r"[^a-z0-9]", "", label.lower())
@lru_cache(maxsize=None)

#this function takes a year and a quarter, and returns a list of balance sheet records from the SEC statement data sets for the given period, caching the results in a local JSON file to avoid repeated downloads
def supplemental_balance_data(year, quarter):
    filename = "data/raw/sec_statement_cache.json"
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as file:
            cache = json.load(file)
    else:
        cache = {}
    key = f"balance_v1_{year}q{quarter}"
    if key in cache:
        return cache[key]
    url = (
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-data-sets/"
        f"{year}q{quarter}.zip"
    )
    headers = {"User-Agent": "Financial Research " + os.environ["SEC_EMAIL"]}
    print(f"Checking SEC balance sheet disclosures: {year} Q{quarter}")
    try:
        response = requests.get(url, headers=headers, timeout=180)
        response.raise_for_status()
        time.sleep(1)
        with ZipFile(BytesIO(response.content)) as archive:
            with archive.open("sub.txt") as file:
                submissions = pd.read_csv(file, sep="\t", dtype=str, keep_default_na=False)
            filings = submissions[
                (submissions["form"] == "10-K")
                & submissions["cik"].str.lstrip("0").isin(
                    [companies[company] for company in mezzanine_labels]
                )
            ]
            accessions = filings["adsh"].tolist()
            #below is a check to see if there are any accessions for the given year and quarter, if not it returns an empty list, then it reads the presentation and number 
            # tables from the zip file, filters the presentation table to only include balance sheet items at the top level of the hierarchy, and merges the two tables to get the relevant records
            if not accessions: 
                return []
            presentation = read_statement_table(archive, "pre.txt", accessions)
            numbers = read_statement_table(archive, "num.txt", accessions)
            presentation = presentation[
                (presentation["stmt"] == "BS") & (presentation["inpth"] == "0") 
            ].copy()
            presentation["label_key"] = presentation["plabel"].map(normalize_label)
            approved = {normalize_label(label) for labels in mezzanine_labels.values() for label in labels}
            presentation = presentation[presentation["label_key"].isin(approved)]
            numbers = numbers[
                (numbers["qtrs"] == "0") & (numbers["uom"] == "USD")
                & (numbers["coreg"] == "") & (numbers["value"] != "")
            ]
            if "segments" in numbers.columns:
                numbers = numbers[numbers["segments"] == ""]
            matches = presentation.merge(numbers, on=["adsh", "tag", "version"])
            records = matches[["adsh", "ddate", "tag", "version", "plabel", "label_key", "value", "negating"]].drop_duplicates().to_dict("records")
        if records:
            if os.path.exists(filename):
                with open(filename, "r", encoding="utf-8") as file:
                    cache = json.load(file)
            cache[key] = records
            with open(filename, "w", encoding="utf-8") as file:
                json.dump(cache, file, indent=4)
        return records
    except (requests.RequestException, BadZipFile, KeyError, ValueError, OSError, pd.errors.ParserError) as error:
        print(f"Supplemental balance sheet download failed: {error}")
        return []

#recovers temporary equity values from the SEC statement data sets for companies with mezzanine labels, 
# if the existing temporary equity value is missing or inconsistent with the balance sheet items
def recover_temporary_equity(row, filed): 
    company = row["company"]
    if company not in mezzanine_labels or not filed:
        return
    if any(row[key] is None for key in ["assets", "liabilities", "equity"]):
        return
    difference = row["assets"] - row["liabilities"] - row["equity"] - (row["temporary_equity"] or 0)
    if abs(difference) <= 0.02:
        return
    filing_date = date.fromisoformat(filed)
    quarter = (filing_date.month - 1) // 3 + 1
    period = reporting_date(row["fiscal_year_end"])
    records = supplemental_balance_data(filing_date.year, quarter)
    selected = []
    for label in mezzanine_labels[company]:
        matches = [
            record for record in records
            if record["adsh"] == row["balance_sheet_filing"]
            and record["ddate"] == period
            and record["label_key"] == normalize_label(label)
        ]
        values = {float(record["value"]) * (-1 if record["negating"] == "1" else 1) for record in matches}
        if len(values) > 1:
            return
        if len(values) == 1:
            selected.append((values.pop(), matches[0]["tag"]))
    if not selected:
        return
    amount = round(sum(value for value, tag in selected) / 1_000_000, 2)
    # If the recovered temporary equity amount is less than the existing temporary equity minus 0.02, we do not update it to avoid overwriting a more accurate value. 
    # Otherwise, we update the temporary equity and record the source of the recovery.
    if row["temporary_equity"] is not None and amount < row["temporary_equity"] - 0.02:
        return
    row["temporary_equity"] = amount
    row["temporary_equity_source"] = "SEC statement: " + " + ".join(tag for value, tag in selected)
    print(f"Recovered balance sheet items: {company} {row['year_ended']} | {amount}")

def align_balance_sheet(row, company_facts, end_date): 
    balance_metrics = ["assets", "liabilities", "equity"]
    row["balance_sheet_filing"] = None
    row["liabilities_derived"] = False
    row["liabilities_source"] = "unavailable"
    row["temporary_equity_source"] = None
    accessions = {
        metric: {fact["accn"] for fact in company_facts[metric]
                 if fact["end"] == end_date and fact.get("accn")}
        for metric in balance_metrics + ["current_liabilities", "noncurrent_liabilities"]
    }
    common = accessions["assets"] & accessions["equity"]
    reported = common & accessions["liabilities"]
    components = common & accessions["current_liabilities"] & accessions["noncurrent_liabilities"]
    eligible = reported | components
    if not eligible:
        eligible = common
    if not eligible:
        if row["liabilities"] is not None:
            row["liabilities_source"] = "reported_unaligned"
        return
    latest = max(
        (fact for fact in company_facts["assets"]
         if fact["end"] == end_date and fact.get("accn") in eligible),
        key=lambda fact: (fact.get("filed", ""), fact["accn"])
    )
    accession = latest["accn"]
    row["balance_sheet_filing"] = accession

#from_filing is a helper function that retrieves the value of a given metric from the company facts for the specified accession number and end date. 
# It uses the find_value function to locate the appropriate fact and returns the value if found, or None if not found. 
# The retrieved value is then converted to millions and rounded to two decimal places before being assigned to the corresponding metric in the row dictionary.
    def from_filing(metric):
        return find_value([fact for fact in company_facts[metric] if fact.get("accn") == accession], end_date)
    for metric in balance_metrics:
        value = from_filing(metric)
        row[metric] = round(value / 1_000_000, 2) if value is not None else None
    # aggregate temporary equity from total, parent, and noncontrolling components if available, prioritizing the total if present
    total = from_filing("temporary_equity_total")
    parent = from_filing("temporary_equity_parent")
    noncontrolling = from_filing("temporary_equity_noncontrolling")
    if total is not None:
        row["temporary_equity"] = round(total / 1_000_000, 2)
        row["temporary_equity_source"] = "reported_total"
    elif parent is not None or noncontrolling is not None:
        row["temporary_equity"] = round(((parent or 0) + (noncontrolling or 0)) / 1_000_000, 2)
        row["temporary_equity_source"] = "reported_components"
    else:
        row["temporary_equity"] = None

    if row["liabilities"] is not None:
        row["liabilities_source"] = "reported_total"
    else:
        current = from_filing("current_liabilities")
        noncurrent = from_filing("noncurrent_liabilities")
        if current is not None and noncurrent is not None:
            row["liabilities"] = round((current + noncurrent) / 1_000_000, 2)
            row["liabilities_source"] = "sum_reported_liability_subtotals"
    recover_temporary_equity(row, latest.get("filed"))

def clean_data():
    #checking for the folder and creating it if it doesn't exist
    os.makedirs("data/clean", exist_ok=True)
    results = []

    for company in companies:
        filename = f"data/raw/{company}.json"
        if not os.path.exists(filename):
            print(f"Missing company file: {company}") #Loops through the companies and checks if the file exists, if not it will print a message and skip to the next company
            continue

        with open(filename, "r", encoding="utf-8") as file:
            data = json.load(file)
        financials = data.get("facts", {}).get("us-gaap", {}) #gets financials from the JSON file, then loops through metrics and gets the facts, dates, and values for each metric
        company_facts = {}
        for metric, tags in metrics.items():
            if company in ["mastercard", "general_motors"] and metric == "revenue":
                tags = ["Revenues", "SalesRevenueNet"]
            annual = metric in flow_metrics
            company_facts[metric] = get_facts(
                financials, tags, annual
            )
        company_facts["current_liabilities"] = get_facts(financials, ["LiabilitiesCurrent"], False)
        company_facts["noncurrent_liabilities"] = get_facts(financials, ["LiabilitiesNoncurrent"], False)
        company_facts["temporary_equity_total"] = get_facts(financials, ["TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests", "TemporaryEquityCarryingAmount"], False)
        company_facts["temporary_equity_parent"] = get_facts(financials, ["TemporaryEquityCarryingAmountAttributableToParent"], False)
        company_facts["temporary_equity_noncontrolling"] = get_facts(financials, ["RedeemableNoncontrollingInterestEquityCarryingAmount"], False)
        revenue_facts = get_facts(financials, metrics["revenue"], True)
        years = {}
        for fact in revenue_facts:
            year = int(fact["end"][:4])
            if 2015 <= year <= 2025:
                years[year] = max(
                    years.get(year, ""),
                    fact["end"]
                )
        for year, end_date in sorted(years.items()):
            row = {
                "company": company,
                "fiscal_year_end": end_date,
                "year_ended": year
            }
            for metric in metrics:
                value = find_value(company_facts[metric], end_date)
                row[metric] = (
                    round(value / 1_000_000, 2) #in millions
                    if value is not None else None
                )
            recover_missing_values(row)
            align_balance_sheet(row, company_facts, end_date)
            if (
                row["liabilities"] is None
                and row["assets"] is not None   #Calculates liabilities if assets and equity are present, Liabilities = Assets - Equity - Temporary Equity
                and row["equity"] is not None
                and row["balance_sheet_filing"] is not None
            ):
                row["liabilities"] = round(
                    row["assets"] - row["equity"] - (row["temporary_equity"] or 0), 2
                )
                row["liabilities_derived"] = True
                row["liabilities_source"] = "derived_from_assets_and_equity"

            revenue = row["revenue"]
            operating_income = row["operating_income"]    #Calculates operating margin if revenue and operating income are present, Operating Margin = Operating Income / Revenue * 100
            row["operating_margin"] = (
                round(operating_income / revenue * 100, 2)
                if revenue and operating_income is not None
                else None
            )
            cash = row["operating_cash_flow"]
            capex = row["capital_expenditures"]
            row["free_cash_flow"] = (                          #Calculates free cash flow if operating cash flow and capital expenditures are present, Free Cash Flow = Operating Cash Flow - Capital Expenditures
                round(cash - capex, 2)
                if cash is not None and capex is not None
                else None
            )
            results.append(row)
        print(f"Processed: {company} ({len(years)} years)")
    output = "data/clean/annual_financials.csv"
    if not results:
        print("No annual financial records found.")
        return
    with open(output, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)
    print(f"\nSaved {len(results)} records to {output}")


if __name__ == "__main__":
    clean_data()
