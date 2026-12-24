



#This file can be archived, no longer needed, as the inspect_data.py file is more efficient and does the same thing, but better.

import json
import csv
import os
from SEC_data_downloader import companies





#Changable metrics, these are the most important
metrics = {
    "Revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet"
    ],
    "Operating Income": [
        "OperatingIncomeLoss"
    ],
    "Net Income": [
        "NetIncomeLoss"
    ],
    "Total Assets": [
        "Assets"
    ],
    "Total Liabilities": [
        "Liabilities"
    ],
    "Operating Cash Flow": [
        "NetCashProvidedByUsedInOperatingActivities"
    ],
    "Capital Expenditures": [
        "PaymentsToAcquirePropertyPlantAndEquipment"
    ]
}

def inspect_data():
    #Checking if the folder exists
    os.makedirs("data/clean", exist_ok=True)
    results = []
    
    #Looping through the companies and checking if the metrics are present in their data, saving the results to a CSV file in the data/clean folder
    for company in companies:
        filename = f"data/raw/{company}.json"
        if not os.path.exists(filename):
            print(f"Missing file: {company}")
            continue
        with open(filename, "r", encoding="utf-8") as file:
            data = json.load(file)
        financials = data.get("facts", {}).get("us-gaap", {})
        print(f"\nChecking: {company.upper()}")
        for metric, tags in metrics.items():
            found_tag = ""
            for tag in tags:
                if tag in financials:
                    found_tag = tag
                    break
            status = "Found" if found_tag else "Missing"
            print(f"  {metric}: {status}")
            results.append({
                "Company": company,
                "Metric": metric,
                "Status": status,
                "Accounting Tag": found_tag
            })
    output = "data/clean/metric_availability.csv"
    with open(output, "w", newline="", encoding="utf-8") as file:
        columns = [
            "Company",
            "Metric",             #sets the columns for the CSV file and writes the results to it
            "Status",
            "Accounting Tag"
        ]
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    print("\nDone")
    print(f"Results saved to: {output}")
if __name__ == "__main__":
    
    inspect_data()
