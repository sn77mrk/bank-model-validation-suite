# Real data: how to get it

Nothing under `data/raw/` is committed. Download the files yourself and put them in the folders below.

## Freddie Mac Single-Family Loan-Level Dataset (sample files)
- Register and sign in at Freddie Mac Clarity Data Intelligence, then download the **sample** files for vintages 1999-2012.
- Unzip into `data/raw/freddie/`. Expected names: `sample_orig_YYYY.txt`, `sample_svcg_YYYY.txt` (pipe-delimited, no header).
- Put the user guide PDF next to them; the parser cites the guide version it follows.
- Terms: free for non-commercial / academic / research use; redistribution requires a licence. Loan-level rows and
  loan-level derived tables are not committed.

## Index returns (S&P 500, WIG20)
- Daily closes, at least 10 years including 2008, 2020 and 2022, into `data/raw/market/` as CSV (`Date`, `Close`).
- Source and download date: TBD (record here when downloaded).

## Liquidity (Pillar 3, KNF)
- One bank's latest Pillar 3 disclosure (LCR template and IRRBB template) and, if available, the latest KNF monthly
  banking-sector file, into `data/raw/alm/`.
- Source and date: TBD.
