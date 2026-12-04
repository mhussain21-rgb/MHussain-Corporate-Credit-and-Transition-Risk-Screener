# Corporate Credit & Climate Transition Risk Screener
**Author:** Marzook Hussain | **Tools:** Python (`pandas`, `requests`, `numpy`), SEC EDGAR XBRL API, Standardized GHG Disclosures

---

## 1. Executive Summary
This project is an automated fixed-income credit and climate transition risk screening pipeline designed to evaluate **28 major U.S. corporate bond issuers** across five sectors: **Industrials and Materials** (8), **Energy** (6), **Technology** (5), **Electric Utilities** (5), and **Healthcare** (4). 

Built with a **long-duration institutional fixed-income perspective**, the model combines fundamental balance-sheet and cash-flow solvency metrics extracted from SEC 10-K filings with operational greenhouse gas (GHG) intensity, governance/target rigor, and a **$100/tCO2e carbon-pricing shock**. Weighting **Transition Readiness at 55%** and **Credit Strength at 45%** surfaces issuers with durable cash flows and low policy-shock sensitivity while flagging high-emitting issuers vulnerable to carbon-driven margin compression and credit-spread widening.

---

## 2. Data Pipeline & Methodology

### A. Automated Financial Extraction (`fetch_edgar.py`)
* **Source:** SEC EDGAR Company Facts XBRL API (`data.sec.gov`).
* **Tag Normalization:** Maps issuer-specific US-GAAP reporting tag variations (e.g., alternative revenue, debt, and operating cash flow tags) into standardized fields (`Revenue`, `EBITDA`, `Total_Debt`, `Net_Debt`, `FCF`).
* **Fundamental Ratios:**
  * $\text{Net Debt / EBITDA} = \frac{\text{Total Debt} - \text{Cash}}{\text{Operating Income} + \text{D\&A}}$ *(Leverage; lower is safer)*
  * $\text{FCF / Debt} = \frac{\text{Operating Cash Flow} - \text{CapEx}}{\text{Total Debt}}$ *(Cash flow coverage; higher is safer)*

### B. Sustainability Data Governance (`esg_data.csv`)
* **Emissions Standardization:** Pairs Scope 1 direct emissions with **location-based Scope 2** emissions (`Total_Emissions_tCO2e`) to maintain a uniform physical grid-exposure baseline across all 28 issuers. Where a company reported only market-based Scope 2 or an undisclosed calculation method (`PSX`, `COP`, `AMZN`), Scope 2 was left `NaN` rather than mixing accounting conventions.
* **Carbon Intensity:** $\text{Carbon Intensity} = \frac{\text{Total Emissions (tCO}_2\text{e)}}{\text{Revenue (\$ Millions)}}$
* **Tightened `0–2` Qualitative Rubric:**
  * `TCFD_Aligned`: `2` = formal TCFD/IFRS S2 alignment with quantified scenario analysis or financial risk modeling; `1` = governance/narrative disclosure only; `0` = minimal/none.
  * `CDP_Or_Target_Score`: `2` = SBTi-validated or time-bound near-term absolute reduction target (or CDP `A`/`A-`); `1` = distant 2050 pledge or mid-tier CDP rating; `0` = no clear target.

### C. Carbon-Pricing Stress Test & Composite Scoring (`score_screener.py`)
* **Policy Shock Scenario ($100/tCO2e):**
  $$\text{Carbon Shock (\$)} = \text{Total Emissions (tCO}_2\text{e)} \times \$100$$
  $$\text{Stressed EBITDA} = \text{EBITDA} - \text{Carbon Shock (\$)}$$
  $$\text{Stressed Net Debt / EBITDA} = \frac{\text{Net Debt}}{\text{Stressed EBITDA}} \quad (\text{when Stressed EBITDA} > 0)$$
* **Composite Weighting (`0–100` Percentile-Ranked Scale):**
  * **Credit Score (`45%` weight):** Equal-weighted average (`50/50`) of inverse `Net Debt / EBITDA` percentile rank and `FCF / Debt` percentile rank.
  * **Transition Score (`55%` weight):** `70%` inverse `Carbon Intensity` percentile rank + `30%` `Disclosure Score` (`(TCFD_Aligned + CDP_Or_Target_Score) / 4 × 100`).

---

## 3. Key Analytical Findings

### Top 5 Ranked Issuers (Transition-Tilted Composite)
| Rank | Ticker | Company | Sector | Net Debt / EBITDA | FCF / Debt | Carbon Intensity (tCO2e/$M) | Credit Score | Transition Score | Composite Score |
| :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | **AMZN** | Amazon.com, Inc. | Technology | -0.13x | 1.65x | 0.52 | 90.74 | 92.50 | **91.71** |
| **2** | **GE** | General Electric Co. | Industrials & Materials | -0.83x | 0.35x | 15.30 | 79.37 | 83.85 | **81.83** |
| **3** | **MSFT** | Microsoft Corp. | Technology | 0.10x | 1.66x | 30.43 | 87.47 | 70.38 | **78.07** |
| **4** | **JNJ** | Johnson & Johnson | Healthcare | 0.75x | 0.48x | 8.23 | 67.58 | 84.42 | **76.84** |
| **5** | **GOOGL** | Alphabet Inc. | Technology | 0.12x | 1.51x | 37.82 | 80.84 | 65.00 | **72.13** |

### Sector-Level Divergence & Carbon Shock Sensitivity
* **Low-Carbon Compounders Lead:** **Technology** (`74.46` mean composite score) and **Healthcare** (`68.08`) combine low operational carbon intensity (`24.57` and `7.03` $\text{tCO}_2\text{e}/\$1\text{M}$, respectively) with strong balance sheets, experiencing virtually zero leverage drift under a $\$100/\text{ton}$ carbon price.
* **Severe Utility Stress Under Carbon Pricing:** **Electric Utilities** carry the highest sector carbon intensity (`1,943.43` $\text{tCO}_2\text{e}/\$1\text{M}$) and lowest average composite score (`34.32`). Under a $\$100/\text{tCO}_2\text{e}$ shock:
  * **Duke Energy (`DUK`):** Net Debt / EBITDA jumps from **5.33x to 10.37x** (`+5.04x` leverage surge).
  * **NextEra Energy (`NEE`):** Net Debt / EBITDA rises from **6.07x to 8.58x** (`+2.51x`).
  * **Consolidated Edison (`ED`):** Net Debt / EBITDA increases modestly from **4.60x to 4.94x** (`+0.34x`) due to lower generation emissions intensity (`211.16` $\text{tCO}_2\text{e}/\$1\text{M}$).
  * **Southern Co (`SO`) & Xcel Energy (`XEL`):** Hypothetical carbon cost exceeds unadjusted EBITDA (`Stressed EBITDA <= 0`), highlighting acute cash-flow sensitivity absent regulatory cost pass-through.

---

## 4. Data Limitations & Planned Enhancements
* **XBRL Tag Coverage Gaps:** Automated XBRL extraction left `EBITDA` unpopulated for six issuers (`PSX`, `PFE`, `CVX`, `COP`, `OXY`, `DOW`), `EBITDA` and `FCF_to_Debt` missing for `TXT`, and core financial fields missing for `XOM` and `ENB` (currently assigned a `0.00` fallback score). Next iteration separates incomplete rows (`NaN` composite score with an explicit `Screener_Status` flag) from scored issuers and expands XBRL tag fallbacks for Energy/Industrial filers.
* **Regulatory Cost Pass-Through:** The $\$100/\text{tCO}_2\text{e}$ stress test models an unmitigated 100% direct cost hit to EBITDA; in practice, regulated utilities partially pass compliance costs to ratepayers, making `Leverage_Jump_x` a worst-case margin-compression benchmark.
* **SQL & Portfolio Expansion:** Export `screener_scored.csv` to a relational SQLite database (`screener.db`) for portfolio-level SQL filtering and incorporate Scope 3 product-use intensity for Energy and Industrials.