# Sources of the raw dictionaries

Downloaded 2026-12-05 from raw.githubusercontent.com, pinned to the commit shown. No personal details were sent. The files are treated as untrusted data: they are only parsed, never executed.

**The files under `app_a_cdm_banking/*.cdm.json` and `app_b_fineract/0001_initial_schema.xml` are unmodified copies.** On 2026-12-05 the SHA-1 of each file (computed as a Git blob hash) was compared with the hash GitHub reports for that path at the pinned commit; all 24 CDM files and the Fineract file matched. All processing happens in `build.py`, which only reads them.

## Application A: Banking CRM (Microsoft Common Data Model, banking accelerator)

- Repository: https://github.com/microsoft/CDM
- Folder: `schemaDocuments/core/applicationCommon/foundationCommon/crmCommon/accelerators/financialServices/banking`
- Files taken: the 24 unversioned files matching `^[A-Za-z0-9]+\.cdm\.json$`, stored in `app_a_cdm_banking/`
- Commit: `dd21d715e05ebf740a11356c80b5c3b4c38a89c2` (branch master at download time)
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/ ; the licence text from the repository is stored as `app_a_cdm_banking/LICENSE` (the repository's code licence, `LICENSE-CODE`, is not needed because no code is used).
- Attribution (required by CC BY 4.0): "Common Data Model" schema documents, copyright Microsoft Corporation, https://github.com/microsoft/CDM, licensed under CC BY 4.0. The source files are used as published, without change. Derived files in this project (the CSV and JSON tables, the page) rearrange names, display names and descriptions read from them; they are adaptations made by this project, not by Microsoft, and no endorsement by Microsoft is implied.

## Application B: Loan Servicing (Apache Fineract)

- Repository: https://github.com/apache/fineract
- File: `fineract-provider/src/main/resources/db/changelog/tenant/parts/0001_initial_schema.xml`, stored in `app_b_fineract/`
- Commit: `23c0f7f3b8b5536b3f620984faf4a83f32c16943` (branch develop at download time)
- Licence: Apache License 2.0, https://www.apache.org/licenses/LICENSE-2.0 ; the repository's licence file `LICENSE_SOURCE` and notice file `NOTICE_SOURCE` are stored beside the file in `app_b_fineract/`.
- Attribution: Apache Fineract, copyright The Apache Software Foundation. The file is used unmodified. Only table names, column names, types and foreign keys were extracted from it.

## Not real

The data flows between the two applications (`flows.csv`) are invented for this test and marked "MOCK - invented for the test". The term matches are inferred by rules in `build.py`; only matches a person has confirmed in `review/decisions.csv` are human-checked.
