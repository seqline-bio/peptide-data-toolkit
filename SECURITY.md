# Responsible reporting and data handling

Report security issues privately through SeqLine Bio's [official contact channels](https://seqline.bio/about#official-channels). Provide the software version, operating system and minimum fictional reproduction. Keep private data and working credentials out of issues and attachments.

The web app runs Python in a worker. Selected files are read locally. The service worker caches only the bundled public assets, including fictional examples and documentation. The host may log ordinary asset requests. Use a trusted local copy when working with confidential records.

Input spreadsheets should contain literal values only. The reader rejects formulas, macro-enabled workbook structures, unsupported masks, invalid cells and oversized documents. Keep originals. Use JSON for interchange when exact string preservation matters. Text that could trigger spreadsheet formulas is guarded when exporting CSV. Treat downloaded reports as sensitive, since they may contain source values and filenames.

The toolkit evaluates documentary consistency only. It cannot authenticate an issuer, establish sample custody, certify product compliance, or replace independent testing.
