import numpy as np
import pandas as pd

FINANCIALS_FILE = "edgar_financials_test.csv"  # Update if you rename your financials file
ESG_FILE = "esg_data.csv"
OUTPUT_FILE = "screener_scored.csv"
CARBON_PRICE_PER_TON = 100  # Policy shock scenario: $100 / tCO2e


def main():
    df_fin = pd.read_csv(FINANCIALS_FILE)
    df_esg = pd.read_csv(ESG_FILE)

    # Keep only valid ESG columns (ignores any trailing Unnamed columns from Excel)
    esg_keep_cols = [
        "Ticker",
        "Scope1_tCO2e",
        "Scope2_tCO2e",
        "TCFD_Aligned",
        "CDP_Or_Target_Score",
        "Report_Year",
    ]
    df_esg = df_esg[[c for c in esg_keep_cols if c in df_esg.columns]].copy()

    # Normalize Ticker formatting before joining
    df_fin["Ticker"] = df_fin["Ticker"].astype(str).str.strip().str.upper()
    df_esg["Ticker"] = df_esg["Ticker"].astype(str).str.strip().str.upper()

    # Left join keeps all 28 issuers from the financials table
    df = pd.merge(df_fin, df_esg, on="Ticker", how="left")

    # --- 1. Transition Risk & Carbon-Pricing Market Shock ---
    has_emissions = df["Scope1_tCO2e"].notna() | df["Scope2_tCO2e"].notna()
    df["Total_Emissions_tCO2e"] = np.where(
        has_emissions,
        df["Scope1_tCO2e"].fillna(0) + df["Scope2_tCO2e"].fillna(0),
        np.nan,
    )

    revenue_millions = df["Revenue"] / 1_000_000
    valid_rev = revenue_millions.notna() & (revenue_millions > 0)
    df["Carbon_Intensity_tCO2e_per_M"] = np.where(
        valid_rev & df["Total_Emissions_tCO2e"].notna(),
        df["Total_Emissions_tCO2e"] / revenue_millions,
        np.nan,
    )

    # Policy shock: EBITDA and Leverage under a $100/ton carbon price
    df["Carbon_Shock_USD"] = df["Total_Emissions_tCO2e"] * CARBON_PRICE_PER_TON
    df["Stressed_EBITDA"] = df["EBITDA"] - df["Carbon_Shock_USD"]
    df["Stressed_Net_Debt_to_EBITDA"] = np.where(
        df["Stressed_EBITDA"].notna() & (df["Stressed_EBITDA"] > 0),
        df["Net_Debt"] / df["Stressed_EBITDA"],
        np.nan,
    )
    df["Leverage_Jump_x"] = df["Stressed_Net_Debt_to_EBITDA"] - df["Net_Debt_to_EBITDA"]

    # --- 2. Component Scores (0 to 100 scale) ---
    df["Leverage_Score"] = df["Net_Debt_to_EBITDA"].rank(pct=True, ascending=False) * 100
    df["CashFlow_Score"] = df["FCF_to_Debt"].rank(pct=True, ascending=True) * 100
    df["Credit_Score"] = df[["Leverage_Score", "CashFlow_Score"]].mean(axis=1, skipna=True)

    # Transition score blends Carbon Intensity (70%) + Governance/Target readiness (30%)
    df["Intensity_Score"] = (
        df["Carbon_Intensity_tCO2e_per_M"].rank(pct=True, ascending=False) * 100
    )
    df["Disclosure_Score"] = (
        (df["TCFD_Aligned"].fillna(0) + df["CDP_Or_Target_Score"].fillna(0)) / 4.0
    ) * 100
    df["Transition_Score"] = 0.70 * df["Intensity_Score"] + 0.30 * df["Disclosure_Score"]

    # Transition-tilted Composite Score (55% Transition Risk / 45% Credit Strength)
    df["Composite_Score"] = (
        0.55 * df["Transition_Score"].fillna(0) + 0.45 * df["Credit_Score"].fillna(0)
    )

    # Track data completeness so gaps are easy to audit
    key_fields = ["Revenue", "EBITDA", "Total_Debt", "FCF", "Total_Emissions_tCO2e"]
    df["Missing_Key_Inputs"] = df[key_fields].isna().sum(axis=1)

    df = df.sort_values(by="Composite_Score", ascending=False)
    df.to_csv(OUTPUT_FILE, index=False)

    print(f"Saved {len(df)} rows to {OUTPUT_FILE}\n")
    preview_cols = [
        "Ticker",
        "Sector",
        "Net_Debt_to_EBITDA",
        "Stressed_Net_Debt_to_EBITDA",
        "Carbon_Intensity_tCO2e_per_M",
        "Credit_Score",
        "Transition_Score",
        "Composite_Score",
    ]
    print(df[preview_cols].round(2).to_string(index=False))


if __name__ == "__main__":
    main()