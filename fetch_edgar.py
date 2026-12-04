import time
import requests
import pandas as pd

# 1. SEC EDGAR requires a declared User-Agent (Name + Email)
HEADERS = {
    "User-Agent": "MarzookHussain mhussain2@tulane.edu"
}

# 2. YOUR INPUT: Add your target tickers and sectors here
TICKER_UNIVERSE = {
    "NEE": "Electric Utilities",
    "XEL": "Electric Utilities",
    "DUK": "Electric Utilities",
    "SO": "Electric Utilities",
    "ED": "Electric Utilities",
    "MMM": "Industrials and Materials",
    "GE": "Industrials and Materials",
    "LMT": "Industrials and Materials",
    "BA": "Industrials and Materials",
    "CAT": "Industrials and Materials",
    "TXT": "Industrials and Materials",
    "HON": "Industrials and Materials",
    "DOW": "Industrials and Materials",
    "XOM": "Energy",
    "CVX": "Energy",
    "OXY": "Energy",
    "PSX": "Energy",
    "COP": "Energy",
    "ENB": "Energy",
    "AMZN": "Technology",
    "GOOGL": "Technology",
    "ORCL": "Technology",
    "META": "Technology",
    "MSFT": "Technology",
    "JNJ": "Healthcare", 
    "PFE": "Healthcare", 
    "CVS": "Healthcare", 
    "UNH": "Healthcare" 
}

# 3. YOUR INPUT: Priority lists of US-GAAP XBRL tags for each metric
# The script checks each tag in order and grabs the first valid 10-K value
METRIC_TAGS = {
    "Revenue": [
    "OperatingRevenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "RegulatedOperatingRevenue",
    "ElectricUtilityRevenue",
    "Revenues",
    "SalesRevenueNet"
],
    "Operating_Income": [
        "OperatingIncomeLoss"
    ],
    "Depreciation_Amortization": [
        "DepreciationDepletionAndAmortization",
        "DepreciationAndAmortization",
        "Depreciation",
        "DepreciationExpense"
    ],
    "Interest_Expense": [
        "InterestExpense",
        "InterestExpenseDebt",
        "InterestAndDebtExpense",
        "InterestExpenseNonoperating",
        "InterestExpenseOperating"
    ],
    "Long_Term_Debt": [
        "LongTermDebtNoncurrent",
        "LongTermDebt"
    ],
    "Short_Term_Debt": [
        "LongTermDebtCurrent",
        "ShortTermBorrowings",
        "DebtCurrent"
    ],
    "Cash": [
        "CashAndCashEquivalentsAtCarryingValue"
    ],
    "Operating_Cash_Flow": [
        "NetCashProvidedByUsedInOperatingActivities"
    ],
    "CapEx": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquirePropertyPlantAndEquipmentAndOtherPropertyPlantAndEquipment",
        "CapitalExpendituresIncurredButNotYetPaid"
    ]
}


def get_cik_map():
    """Fetches SEC's official ticker-to-10-digit-CIK mapping."""
    url = "https://www.sec.gov/files/company_tickers.json"
    res = requests.get(url, headers=HEADERS, timeout=15)
    res.raise_for_status()
    raw = res.json()
    return {
        item["ticker"].upper(): str(item["cik_str"]).zfill(10)
        for item in raw.values()
    }


def extract_latest_10k_value(us_gaap, tag_list, is_flow=True):
    """Finds the most recent annual 10-K value across all candidate XBRL tags."""
    candidates = []

    for priority, tag in enumerate(tag_list):
        if tag not in us_gaap:
            continue
        units = us_gaap[tag].get("units", {})
        if "USD" not in units:
            continue

        df = pd.DataFrame(units["USD"])
        df_10k = df[df["form"] == "10-K"].copy()
        if df_10k.empty:
            continue

        df_10k["end_dt"] = pd.to_datetime(df_10k["end"], errors="coerce")

        if is_flow and "start" in df_10k.columns:
            df_10k["start_dt"] = pd.to_datetime(df_10k["start"], errors="coerce")
            days = (df_10k["end_dt"] - df_10k["start_dt"]).dt.days
            df_annual = df_10k[(days >= 350) & (days <= 380)]
            if not df_annual.empty:
                df_10k = df_annual

        df_10k["filed_dt"] = pd.to_datetime(df_10k["filed"], errors="coerce")
        df_10k = df_10k.sort_values(by=["end_dt", "filed_dt"])
        latest_row = df_10k.iloc[-1]
        candidates.append((latest_row["end_dt"], -priority, latest_row["val"], latest_row["end"], tag))

    if not candidates:
        return None, None, None

    # Pick the candidate with the newest period end date (and highest tag priority on ties)
    candidates.sort(reverse=True)
    _, _, val, end_str, matched_tag = candidates[0]
    return val, end_str, matched_tag

def fetch_company_metrics(ticker, sector, cik):
    """Pulls all configured metrics for one company from SEC Company Facts."""
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    res = requests.get(url, headers=HEADERS, timeout=20)
    res.raise_for_status()
    data = res.json()

    us_gaap = data.get("facts", {}).get("us-gaap", {})
    row = {
        "Ticker": ticker,
        "Entity_Name": data.get("entityName"),
        "Sector": sector,
        "CIK": cik
    }

    balance_sheet_metrics = {"Long_Term_Debt", "Short_Term_Debt", "Cash"}
    for metric_name, tag_list in METRIC_TAGS.items():
        val, period_end, matched_tag = extract_latest_10k_value(us_gaap, tag_list, is_flow=(metric_name not in balance_sheet_metrics))
        row[metric_name] = val
        row[f"{metric_name}_PeriodEnd"] = period_end
        row[f"{metric_name}_Tag"] = matched_tag

    return row


def main():
    print("Fetching SEC CIK directory...")
    cik_map = get_cik_map()
    time.sleep(0.2)

    results = []
    for ticker, sector in TICKER_UNIVERSE.items():
        cik = cik_map.get(ticker.upper())
        if not cik:
            print(f"[WARNING] CIK not found for {ticker}")
            continue

        print(f"Pulling 10-K data for {ticker} (CIK: {cik})...")
        try:
            company_row = fetch_company_metrics(ticker, sector, cik)
            results.append(company_row)
        except Exception as e:
            print(f"[ERROR] Failed on {ticker}: {e}")

        # Respect SEC's 10 requests/second rate limit
        time.sleep(0.2)

    df_out = pd.DataFrame(results)

    # --- YOUR RATIO SECTION: Type your credit ratios below after testing ---
    # Example:
    df_out["EBITDA"] = df_out["Operating_Income"] + df_out["Depreciation_Amortization"].fillna(0)
    df_out["Total_Debt"] = df_out["Long_Term_Debt"].fillna(0) + df_out["Short_Term_Debt"].fillna(0)
    df_out["Net_Debt"] = df_out["Total_Debt"] - df_out["Cash"].fillna(0)

    df_out["Net_Debt_to_EBITDA"] = df_out.apply(
        lambda r: r["Net_Debt"] / r["EBITDA"]
        if pd.notna(r["EBITDA"]) and r["EBITDA"] > 0
        else pd.NA,
        axis=1,
        )

    df_out["FCF"] = df_out["Operating_Cash_Flow"] - df_out["CapEx"].fillna(0)
    df_out["FCF_to_Debt"] = df_out["FCF"] / df_out["Total_Debt"].replace(0, pd.NA)


    output_file = "edgar_financials_test.csv"
    df_out.to_csv(output_file, index=False)
    print(f"\nDone! Saved {len(df_out)} companies to {output_file}")


if __name__ == "__main__":
    main()