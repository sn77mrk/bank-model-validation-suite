# Real data: how to get it

Nothing under `data/raw/` is committed (it is git-ignored). Download the files yourself, put them in the folders below,
record the version and download date in the table at the end, then run `./run_real_mac.sh`.
No account is created and no key is stored by the code: the Stooq key, if you use one, is only for your own download.

```
data/raw/
  freddie/   sample_orig_1999.txt ... sample_orig_2012.txt
             sample_perf_1999.txt ... sample_perf_2012.txt   (older releases: sample_svcg_YYYY.txt, also accepted)
             the user guide PDF
  macro/     UNRATE.csv
  market/    sp500.csv  wig20.csv
  alm/       liq1.csv  irrbb1.csv (optional)  knf_lcr.csv (optional)
```

## 1. Freddie Mac Single-Family Loan-Level Dataset (sample files)

1. Register and sign in at Freddie Mac Clarity Data Intelligence (Single-Family Loan-Level Dataset).
2. Download the **sample** archives `sample_YYYY.zip` for vintages 1999 to 2012 and the general user guide PDF.
3. Unzip into `data/raw/freddie/`. Each archive holds `sample_orig_YYYY.txt` (origination) and `sample_perf_YYYY.txt`
   (monthly performance): pipe-delimited, no header.
4. The parser (`bmv/data/freddie.py`) reads fields by position as listed in the general user guide, July 2026 edition,
   and accepts the 31/32-field origination and 32/35-field performance layouts. Any other layout stops the run with a
   message. Check that your guide's field order matches `ORIG_FIELDS` / `PERF_FIELDS` and note its version below.
5. Terms: free for non-commercial, academic and research use; redistribution requires a licence. Do not commit the files
   or any loan-level table derived from them. Re-read the current terms before publishing results.

## 2. Credit-cycle proxy (FRED)

`UNRATE` (US unemployment rate, monthly), downloaded as CSV from FRED, saved as `data/raw/macro/UNRATE.csv`
(columns `observation_date,UNRATE`). Optional: without it the LGD challenger has no downturn regressor.

## 3. Index returns (S&P 500, WIG20)

Daily closes, at least 10 years including 2008, 2020 and 2022, one CSV per index in `data/raw/market/`:
`sp500.csv` and `wig20.csv`. Accepted layouts (detected from the header):

- Stooq: `Date,Open,High,Low,Close,Volume` (or the Polish header `Data,...,Zamkniecie,...`)
- Yahoo Finance: `Date,Open,High,Low,Close,Adj Close,Volume`
- FRED: `observation_date,SP500` (FRED keeps only about 10 years of the S&P 500 and has no WIG20)

Holidays and empty rows are dropped and counted, never filled.

## 4. Liquidity and interest-rate risk (Pillar 3, KNF)

The PDFs are transcribed by hand, so each figure can be checked against the template's own totals.

`data/raw/alm/liq1.csv`, from the bank's EU LIQ1 template (quantitative LCR information), latest quarter:

```
row,item,unweighted,weighted
1,Total high-quality liquid assets (HQLA),,<value>
2,Retail deposits and deposits from small business customers,<value>,<value>
3,Stable deposits,<value>,<value>
...
EU-19a,...,,<value>
EU-19b,...,,<value>
20,Total cash inflows,<value>,<value>
21,Liquidity buffer,,<value>
22,Total net cash outflows,,<value>
23,Liquidity coverage ratio (%),,<value>
```

Rows 1-23 as numbered in the template (EU-19a / EU-19b where present); leave a cell empty where the template has none.
Use one currency unit throughout (as published, e.g. PLN million).

`data/raw/alm/irrbb1.csv`, from EU IRRBB1 (optional): `scenario,delta_eve,delta_nii`, one row per supervisory shock
scenario, negative = loss, plus a row `tier1,<Tier 1 capital>,` in the same unit.

`data/raw/alm/knf_lcr.csv` (optional): `date,lcr_percent` for the banking sector from the KNF monthly data.

Set `alm.source` in `data/config.yml` to the bank, document and reference date.

## Versions and download dates

| file(s) | source | version | downloaded |
|---|---|---|---|
| Freddie Mac sample 1999-2012 | Clarity Data Intelligence | files dated 2026-10-20 (31 / 35 fields) | 2026-12-08 |
| user guide | Freddie Mac (general user guide, July 2026, read online; PDF not in the download) | July 2026 | n/a |
| UNRATE.csv | FRED | to 2026-11 | 2026-12-25 |
| sp500.csv | Yahoo Finance chart API (^GSPC), converted to Date,Close | 2005-01-03 to 2026-12-24 | 2026-12-25 |
| wig20.csv | Stooq (Yahoo has no WIG20 history) | pending | pending |
| liq1.csv, irrbb1.csv | TBD bank, Pillar 3 as at TBD | n/a | TBD |
| knf_lcr.csv | KNF | n/a | TBD |
