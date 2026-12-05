# Sources of the raw dictionaries

Downloaded 2026-12-05 from raw.githubusercontent.com (pinned to the commit shown). No personal details were sent. The files are treated as untrusted data: they are only parsed, never executed.

## Application A: Banking CRM (Microsoft Common Data Model, banking accelerator)

- Repository: https://github.com/microsoft/CDM
- Folder: `schemaDocuments/core/applicationCommon/foundationCommon/crmCommon/accelerators/financialServices/banking`
- Files taken: the 24 unversioned files matching `^[A-Za-z0-9]+\.cdm\.json$` (stored in `app_a_cdm_banking/`)
- Commit: `dd21d715e05ebf740a11356c80b5c3b4c38a89c2` (branch master at download time)
- Licence: CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/)
- Attribution (required by CC-BY): "Common Data Model" schema documents, (c) Microsoft Corporation, https://github.com/microsoft/CDM, licensed CC BY 4.0. Changes made: attribute names, display names and descriptions were read out of the JSON and re-arranged into CSV and JSON tables; no endorsement by Microsoft is implied.

## Application B: Loan Servicing (Apache Fineract)

- Repository: https://github.com/apache/fineract
- File: `fineract-provider/src/main/resources/db/changelog/tenant/parts/0001_initial_schema.xml` (stored in `app_b_fineract/`)
- Commit: `23c0f7f3b8b5536b3f620984faf4a83f32c16943` (branch develop at download time)
- Licence: Apache-2.0 (https://www.apache.org/licenses/LICENSE-2.0)
- Attribution: Apache Fineract, (c) The Apache Software Foundation. Only table names, column names, types and foreign keys were extracted; the file has essentially no descriptions.

## Not real

The data flows between the two applications (`flows.csv`) are invented for this test and marked "MOCK - invented for the test". The term matches are inferred by rules in `build.py`, not confirmed by anyone.
