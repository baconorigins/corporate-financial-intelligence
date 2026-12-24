import requests
import json
import os
import time
import re
import pandas as pd
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from functools import lru_cache
from dotenv import load_dotenv
load_dotenv()

#Downloads historical financial data for selected publicly traded companies using the SEC EDGAR Company Facts API. 
#Retrieves supplemental financial statement data to recover missing values and company-specific XBRL tags. 
#Stores raw data and caches supplemental records for efficient reuse.
#It includes functions to download the data, normalize text, determine reporting dates, read statement tables from the SEC data sets, and recover missing values for the specified metrics. 
#The downloaded data is saved in JSON format in the "data/raw" folder, and any recovered values are printed to the console.
#More details will be added in the README perhaps


#YOU CAN PUT YOUR OWN COMPANIES AND THEIR CIKS HERE
companies = {
    "visa": "1403161",
    "mastercard": "1141391",
    "apple": "320193",
    "microsoft": "789019",
    "walmart": "104169",
    "target": "27419",
    "nvidia": "1045810",
    "amd": "2488",
    "tesla": "1318605",
    "general_motors": "1467858"
}

#statement_labels is a dictionary that maps company names to their respective financial metrics and the corresponding SEC tags used to identify those metrics in the SEC statement data sets.
#This was mainly added to recover some missing values for certain comapnies, as some companies may use different tags for the same metric, and this allows for more accurate recovery of missing values.
#I had to manually look at the statement data sets for each company to find the correct tags for the metrics I wanted to recover, and then added them to this dictionary.

statement_labels = {
    "target": {
        "net_income": (
            "IS", [
                "Net earnings",
                "Net earnings (loss)",
                "Net (loss) earnings",
                "Net loss",
                "Net income",
                "Net income (loss)"
            ]
        ),
        "operating_income": (
            "IS", [
                "Operating income",
                "Operating income (loss)"
            ]
        )
    },
    "nvidia": {
        "capital_expenditures": (
            "CF", [
                "Purchases of property and equipment and intangible assets",
                "Purchases related to property and equipment and intangible assets"
            ]
        )
    }
}


def download_data():
    # SEC requires this... Please refer to the .env file to change the email (or I guess you could just set it here if you really wanted)
    headers = {
        "User-Agent": "Financial Research " + os.environ["SEC_EMAIL"]
    }

    #checks if the folder exists, if not it creates it, then loops through the companies and downloads their data from the SEC API, saving it to a JSON file in the data/raw folder
    os.makedirs("data/raw", exist_ok=True)
    for company, cik in companies.items():
        padded_cik = cik.zfill(10)
        url = (
            "https://data.sec.gov/api/xbrl/companyfacts/"
            f"CIK{padded_cik}.json"
        )
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            filename = f"data/raw/{company}.json"
            with open(filename, "w", encoding="utf-8") as file:
                json.dump(data, file)
            print(f"Downloaded: {company}")
        except requests.RequestException as error:
            print(f"Failed: {company} - {error}")
        time.sleep(1)
    print("\nDownload complete.")

def normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())

def reporting_date(end_date):
    end = pd.Timestamp(end_date)
    previous = end.replace(day=1) - pd.Timedelta(days=1)
    current = end + pd.offsets.MonthEnd(0)
    nearest = min(
        [previous, current],
        key=lambda item: abs(item - end)
    )
    return nearest.strftime("%Y%m%d")
def read_statement_table(archive, filename, accessions):
    results = []
    with archive.open(filename) as file:
        for chunk in pd.read_csv(
            file,
            sep="\t",
            dtype=str,
            keep_default_na=False,
            chunksize=100000
        ):
            results.append(
                chunk[chunk["adsh"].isin(accessions)]
            )
    return pd.concat(results, ignore_index=True)
@lru_cache(maxsize=None)

def download_statement_data(year):
    os.makedirs("data/raw", exist_ok=True)
    filename = "data/raw/sec_statement_cache.json"
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as file:
            cache = json.load(file)
    else:
        cache = {}
    if str(year) in cache:
        return cache[str(year)]
    headers = {
        "User-Agent": "Financial Research " + os.environ["SEC_EMAIL"]
    }
    url = (
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-data-sets/"
        f"{year}q1.zip"
    )
    print(f"Downloading supplemental SEC data: {year} Q1")
    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=180
        )
        response.raise_for_status()
        time.sleep(1)
        with ZipFile(BytesIO(response.content)) as archive:
            with archive.open("sub.txt") as file:
                submissions = pd.read_csv(
                    file,
                    sep="\t",
                    dtype=str,
                    keep_default_na=False
                )
            company_ciks = [
                companies[company]
                for company in statement_labels
                if company in companies
            ]
            filings = submissions[
                (submissions["form"] == "10-K")
                & submissions["cik"].str.lstrip("0").isin(company_ciks)
            ]
            accessions = filings["adsh"].tolist()
            presentation = read_statement_table(
                archive, "pre.txt", accessions
            )
            numbers = read_statement_table(
                archive, "num.txt", accessions
            )
            numbers = numbers[
                (numbers["qtrs"] == "4")
                & (numbers["uom"] == "USD")
                & (numbers["coreg"] == "")
                & (numbers["value"] != "")
            ]
            if "segments" in numbers.columns:
                numbers = numbers[
                    numbers["segments"] == ""
                ]
            results = []
            for company, metric_labels in statement_labels.items():

                if company not in companies:
                    continue
                company_filings = filings[
                    filings["cik"].str.lstrip("0") == companies[company]
                ]
                for _, filing in company_filings.iterrows():
                    accession = filing["adsh"]
                    period = filing["period"]
                    for metric, (statement, labels) in metric_labels.items():
                        approved_labels = [
                            normalize(label) for label in labels
                        ]
                        matches = presentation[
                            (presentation["adsh"] == accession)
                            & (presentation["stmt"] == statement)
                            & (presentation["inpth"] == "0")
                            & presentation["plabel"].apply(
                                normalize
                            ).isin(approved_labels)
                        ]
                        values = numbers[
                            (numbers["adsh"] == accession)
                            & (numbers["ddate"] == period)
                        ]
                        matches = matches.merge(
                            values,
                            on=["adsh", "tag", "version"]
                        )
                        matches = matches.drop_duplicates(
                            subset=[
                                "tag",
                                "version",
                                "value",
                                "negating"
                            ]
                        )
                        if len(matches) != 1:
                            continue
                        match = matches.iloc[0]
                        value = float(match["value"])
                        if match["negating"] == "1":
                            value = -value
                        if metric == "capital_expenditures":
                            value = abs(value)
                        if not pd.notna(value):
                            continue
                        results.append({
                            "company": company,
                            "metric": metric,
                            "period": period,
                            "tag": match["tag"],
                            "version": match["version"],
                            "label": match["plabel"],
                            "value": value,
                            "filed": filing["filed"],
                            "accession_number": accession,
                            "source_url": (
                                "https://www.sec.gov/Archives/edgar/data/"
                                f"{int(companies[company])}/"
                                f"{accession.replace('-', '')}/"
                                f"{accession}-index.htm"
                            )
                        })
        cache[str(year)] = results
        with open(filename, "w", encoding="utf-8") as file:
            json.dump(cache, file, indent=4)
        return results
    except (
        requests.RequestException,
        BadZipFile,
        KeyError,
        ValueError,
        OSError,
        pd.errors.ParserError
    ) as error:
        print(f"Supplemental download failed: {year} - {error}")
        return []

def recover_missing_values(row):
    company = row["company"]
    if company not in statement_labels:
        return
    for metric in statement_labels[company]:
        if row[metric] is not None:
            continue
        year = row["year_ended"]
        period = reporting_date(row["fiscal_year_end"])
        records = download_statement_data(year)
        matches = [
            record for record in records
            if record["company"] == company
            and record["metric"] == metric
            and record["period"] == period
        ]
        if not matches:
            continue
        latest = max(
            matches,
            key=lambda record: record["filed"]
        )
        row[metric] = round(
            latest["value"] / 1_000_000, 2
        )
        print(
            f"Recovered: {company} | {year} | "
            f"{metric}: {row[metric]}"
        )
        print(f"SEC Tag: {latest['tag']}")

if __name__ == "__main__":
    download_data()
