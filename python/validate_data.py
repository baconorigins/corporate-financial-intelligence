
import pandas as pd
import os


#Performs financial data quality and accounting consistency checks - 
#Identifies missing values, duplicate records, invalid financial figures, calculation errors, and balance sheet discrepancies.
#Distinguishes documented accounting exceptions from unexplained errors and exports records requiring further review.
#I ran this one through codex a few times, so I dont understand alot of it, but it seems to work...

filename = "data/clean/annual_financials.csv"
df = pd.read_csv(filename)

print("Validating Data\n")
print("Companies:", df["company"].nunique())
print("Financial records:", len(df))

metrics = [
    "revenue",
    "operating_income",
    "net_income",
    "assets",
    "liabilities",
    "equity",
    "operating_cash_flow",
    "capital_expenditures"
]
#checks for missing values, duplicate records, and invalid financial values
print("\nMissing values by metric:")
print(df[metrics].isna().sum())
print("\nTotal missing values:", df[metrics].isna().sum().sum())

print("\nCompanies and years with missing values:")
missing_data = df[df[metrics].isna().any(axis=1)]
if missing_data.empty:
    print("No missing financial values found.")
else:
    for _, row in missing_data.iterrows():
        missing_metrics = [
            metric for metric in metrics
            if pd.isna(row[metric])
        ]
        print(
            f"{row['company']} ({row['year_ended']}): "
            f"{', '.join(missing_metrics)}"
        )
duplicates = df.duplicated(
    subset=["company", "year_ended"],
    keep=False
)
print("\nDuplicate company/year records:", duplicates.sum())

invalid_revenue = df["revenue"].notna() & (df["revenue"] <= 0)
invalid_assets = df["assets"].notna() & (df["assets"] < 0) #checks for nonpositive revenue and negative asset records
print("Nonpositive revenue records:", invalid_revenue.sum())
print("Negative asset records:", invalid_assets.sum())

expected_margin = (
    df["operating_income"] / df["revenue"].where(df["revenue"] != 0) * 100
)
margin_difference = (
    df["operating_margin"] - expected_margin
).abs()
invalid_margin = (
    (margin_difference > 0.02)
    | (df["operating_margin"].isna() != expected_margin.isna())
) #this checks for operating margin mismatches, allowing a small tolerance of 0.02% due to rounding
print("Operating margin mismatches:", invalid_margin.sum())

expected_fcf = (
    df["operating_cash_flow"] - df["capital_expenditures"]
)
fcf_difference = (
    df["free_cash_flow"] - expected_fcf
).abs()
invalid_fcf = (
    (fcf_difference > 0.02)
    | (df["free_cash_flow"].isna() != expected_fcf.isna())
) #this checks for free cash flow mismatches, allowing a small tolerance of 0.02% due to rounding
print("Free cash flow mismatches:", invalid_fcf.sum())
balance_difference = (
    df["assets"]
    - df["liabilities"]
    - df["equity"]
    - df["temporary_equity"].fillna(0)
)
invalid_balance = balance_difference.abs() > 0.02 + 1e-9
# The original GM filing reports these rounded figures; retain the difference in the report.
gm_rounding = (
    invalid_balance
    & df["company"].eq("general_motors")
    & df["fiscal_year_end"].eq("2022-12-31")
    & df["balance_sheet_filing"].eq("0001467858-24-000031")
    & df["assets"].eq(264037)
    & df["liabilities"].eq(191752)
    & df["equity"].eq(71927)
    & df["temporary_equity"].eq(357)
)
unexplained_balance = invalid_balance & ~gm_rounding
print("Balance sheet mismatches:", invalid_balance.sum())
print("Documented source rounding differences:", gm_rounding.sum())
print("Unexplained balance sheet differences:", unexplained_balance.sum())
derived_liabilities = (
    df["liabilities_derived"]
    .astype(str)
    .str.lower()
    .eq("true")
)
missing_balance_filing = df["balance_sheet_filing"].isna()

print(
    "Derived liabilities records:",
    derived_liabilities.sum()
)
print(
    "Liabilities calculated from reported subtotals:",
    df["liabilities_source"].eq("sum_reported_liability_subtotals").sum()
)
print(
    "Records without a shared balance sheet filing:",
    missing_balance_filing.sum()
)
issues = (
    df[metrics].isna().any(axis=1)
    | duplicates
    | invalid_revenue
    | invalid_assets
    | invalid_margin
    | invalid_fcf
    | unexplained_balance
    | missing_balance_filing
)
review = df[issues | gm_rounding | derived_liabilities].copy()
review["balance_difference"] = balance_difference.round(2)
review["unexplained_balance_difference"] = unexplained_balance
review["documented_rounding_difference"] = gm_rounding
review["requires_review"] = issues
os.makedirs("data/clean", exist_ok=True)
review.to_csv(
    "data/clean/validation_review.csv",
    index=False
)
print("\nRecords requiring review:", issues.sum())
print("Records retained in report (including documented/derived records):", len(review))
print("Validation report saved")
