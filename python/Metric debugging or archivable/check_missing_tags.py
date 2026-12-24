
#Companies may call metrics by different names, so this script is mainly for debugging and seeing if they are truly missing
#or just called by a different name. 

#You CAN match it to accounting tags on the official docuimentation per company, but the financial statement's
#displayed line-item name is not identical to the XBRL accounting tag name, or is not a direct description / match.
#I have opted to use the displayed line-item name as the metric name, and then match it to the accounting tag name(s) that are most likely to be used for that metric. (If it was necessary to do so, and I kept running tests, 
# until I eventually found that we had 0 reporting issues)

#LATEST UPDATE: This file is more so just archived, dont really need to use anymore...


import json
import os
from datetime import date
import pandas as pd

df = pd.read_csv("data/clean/annual_financials.csv")
search_terms = {
    "revenue": ["revenue", "sales"],
    "operating_income": ["operatingincome", "operatingprofit"],
    "net_income": ["netincome", "profitloss", "netearnings"],
    "assets": ["assets"],
    "liabilities": ["liabilities"],
    "equity": ["equity"],
    "operating_cash_flow": ["operatingactivities"],
    "capital_expenditures": [
        "propertyplant",
        "capitalexpend",
        "purchaseofproperty",
        "paymentstoacquire"
    ]
}
metrics = list(search_terms)
missing = df[df[metrics].isna().any(axis=1)]
catalog = []
candidates = []
os.makedirs("data/clean", exist_ok=True)
for company in df["company"].unique():
    with open(f"data/raw/{company}.json", "r", encoding="utf-8") as file:
        data = json.load(file)
    financials = data.get("facts", {})
    print(f"\n--- {company.upper()} ---")
    missing_years = missing[missing["company"] == company]
    for taxonomy, tags in financials.items():
        for tag, details in tags.items():
            facts = details.get("units", {}).get("USD", [])
            annual_facts = []
            for fact in facts:
                if fact.get("form") != "10-K":
                    continue
                if "end" not in fact or "val" not in fact:
                    continue
                if "start" in fact:
                    start = date.fromisoformat(fact["start"])
                    end = date.fromisoformat(fact["end"])
                    days = (end - start).days
                    if not 330 <= days <= 400:
                        continue
                annual_facts.append(fact)
            #shows the available reporting periods for each metric, and checks if there are any missing financial records for the company, 
            # and if so, it looks for possible matching tags in the company's data that could fill in the missing values
            dates = sorted({
                fact["end"]
                for fact in annual_facts
                if fact["end"] >= "2017-01-01"
            })
            catalog.append({
                "company": company,
                "taxonomy": taxonomy,
                "tag": tag,
                "label": details.get("label", ""),
                "description": details.get("description", ""),
                "available_dates": ", ".join(dates)
            })
            for _, row in missing_years.iterrows():
                year = int(row["year_ended"])
                end_date = row["fiscal_year_end"]
                for metric in metrics:
                    if pd.notna(row[metric]):
                        continue
                    words = search_terms[metric]
                    tag_text = (
                        tag + " "
                        + (details.get("label") or "") + " "
                        +(details.get("description") or "")
                    ).lower().replace(" ", "")
                    if not any(word in tag_text for word in words):
                        continue
                    matches = [
                        fact for fact in annual_facts
                        if fact["end"] == end_date
                        and (
                            ("start" in fact)
                            == (metric not in ["assets", "liabilities", "equity"])
                        )
                    ]
                    if not matches:
                        continue
                    latest = max(
                        matches,
                        key=lambda fact: (
                            fact.get("filed", ""),
                            fact.get("accn", "")
                        )
                    )
                    candidates.append({
                        "company": company,
                        "year_ended": year,
                        "missing_metric": metric,
                        "taxonomy": taxonomy,
                        "tag": tag,
                        "label": details.get("label", ""),
                        "matching_records": len(matches),
                        "possible_value": latest["val"],
                        "start_date": latest.get("start", ""),
                        "end_date": latest["end"],
                        "filed_date": latest.get("filed", ""),
                        "accession_number": latest.get("accn", "")
                    })
    company_candidates = [
        item for item in candidates
        if item["company"] == company
    ]
    print(f"Missing financial records: {len(missing_years)}")
    print(f"Possible matching tags: {len(company_candidates)}")
    for item in company_candidates:
        print(
            f"  {item['year_ended']} | "
            f"{item['missing_metric']} | "
            f"{item['taxonomy']}:{item['tag']}"
        )
print("\nAVAILABLE REPORTING PERIODS")
catalog_df = pd.DataFrame(catalog)
candidates_df = pd.DataFrame(candidates)
catalog_df.to_csv(
    "data/clean/accounting_tag_catalog.csv",
    index=False
)
candidates_df.to_csv(
    "data/clean/missing_tag_candidates.csv",
    index=False
)
print("Accounting tag catalog saved!")
print("Missing tag candidates saved!")
print(f"Total possible matches: {len(candidates)}")
