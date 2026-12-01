# Data sources and licences

| Asset | Source | Licence / terms | Notes |
|---|---|---|---|
| `data/raw/SaaS-Sales.csv` → `saas_sales` | Kaggle "AWS SaaS Sales" dataset (fictional SaaS company, published by AWS) | As stated on the Kaggle dataset page — **confirm before redistributing** | The raw CSV is not included; the derived Parquet tables in `data/out/` are. Customer and contact names are part of the dataset and are masked by the app. |
| `product_pricing` | Derived by `data/build_tables.py` from `saas_sales` | Same as above | Median list unit price = sales ÷ (1 − discount) ÷ quantity; column `derived = true`. |
| `discount_tiers` | Authored for this project (`data/build_tables.py`) | Project-owned | 12 rules (segment × deal size); checked against observed discounts at build time. |
| `data/expected_answers.json` | Computed with pandas from `saas_sales` / `product_pricing` | Project-owned | Golden answers for SQL evaluation. |
| 8 Northbeam documents in `data/docs/src/` (3 product specs, 2 security whitepapers, 3 RFP responses) | Authored for this project | Project-owned | Fictional vendor "Northbeam Cloud" and fictional customers; product names come from the Kaggle dataset. Every page is labelled "Sample document – fictional vendor". ISO/IEC 27001 and SOC 2 are named only; no text is copied. |
| `compliance-baseline` | Authored for this project; quotes listed below | Project-owned text + quotes | Quotes only GDPR and NIST. ISO/IEC 27001, SOC 2 and PCI DSS are named only. |
| GDPR quotes: Art. 32(1)(a)–(c), Art. 33(1), Art. 33(2); Chapter V referenced | Regulation (EU) 2016/679, EUR-Lex: https://eur-lex.europa.eu/eli/reg/2016/679/oj | © European Union; reuse authorised under Commission Decision 2011/833/EU, with attribution | Attribution included in the document's Sources section. |
| NIST SP 800-53 Rev. 5 quotes: SC-28, SC-8, IA-2(1), AC-6; controls AU-2/6/9/11, CP-9/10, IR-6 named | https://doi.org/10.6028/NIST.SP.800-53r5 | US Government work, not subject to US copyright | — |
| NIST CSF 2.0: PR.DS-01, PR.DS-02 referenced | https://doi.org/10.6028/NIST.CSWP.29 | US Government work, not subject to US copyright | — |

Quote wording was written from the published texts. Check it word-for-word against EUR-Lex / NIST before the presentation.
