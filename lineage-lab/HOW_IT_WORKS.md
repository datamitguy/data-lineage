# How the Lineage Lab works

Document for data analysts and security reviewers. Describes `build.py`, `template.html` and the files they produce, as of the build dated 2026-12-05.

## 1. Purpose and scope

The lab tests one idea: take the data dictionaries of application systems, map them to one group data dictionary, and show lineage visually, in the style of the UBS lineage tool described on the Neo4j blog ("Real-time data lineage at UBS"). The model reproduced is three asset types: Applications (systems that data flows through), Concepts (business groupings such as Customer or Loan) and Elements (physical columns), with data flows between applications and a breadth-first walk upstream and downstream, optionally limited to one concept.

Scope limits:

- The test uses two public data dictionaries only. No bank data of any kind is involved.
- The data flows between the two applications are **mock**: invented, hand-written in `build.py` (`FLOWS`), and labelled "MOCK - invented for the test" in `flows.csv` and in the page. Two unrelated public systems have no real flows.
- Term matches are **inferred** by name rules, not verified. A person can confirm or reject each match in the page (section 5).
- Only the dictionaries are **real**.

## 2. Inputs

| | Application A: Banking CRM | Application B: Loan Servicing |
|---|---|---|
| Source | Microsoft Common Data Model, banking accelerator | Apache Fineract |
| Repository | github.com/microsoft/CDM | github.com/apache/fineract |
| Location | `schemaDocuments/core/applicationCommon/foundationCommon/crmCommon/accelerators/financialServices/banking` | `fineract-provider/src/main/resources/db/changelog/tenant/parts/0001_initial_schema.xml` |
| Files used | 24 files named `<Name>.cdm.json` (versioned variants excluded) | 1 Liquibase XML file (about 540 KB) |
| Content | One entity per file: entity name, and per attribute a name, display name, data type and description | `createTable` elements with columns (name, type, primary-key flag) and `addForeignKeyConstraint` elements; no descriptions except six `remarks` attributes |
| Licence | CC-BY-4.0 (attribution required) | Apache-2.0 |
| Commit | `dd21d715e05ebf740a11356c80b5c3b4c38a89c2` | `23c0f7f3b8b5536b3f620984faf4a83f32c16943` |

Download: on 2026-12-05 with `gh api` (file listing) and `curl` against raw.githubusercontent.com, pinned to the commit shown. No personal data was sent. The files are stored under `raw/` and are only parsed, never executed. URLs, licences, commits and the CC-BY attribution text are in `raw/SOURCES.md`.

## 3. Processing, in the order `build.py` runs

1. **Parse the CDM JSON** (`parse_cdm`). Each file is read with `json.loads`. For each entity the attributes are read from the `attributeGroupReference` members. A member with a data type yields one element: column = `name`, type = `dataType` (or its `dataTypeReference` when it is an object), description = `description`. A member that links to another entity (`entity` key) yields one foreign-key element named after its `foreignKeyAttribute` (for example `bankId`, type `entityId`), with the referenced entity as `references_table` and the `explanation` text as description. A column is marked as key when its name equals the entity name plus `Id`. Two bare string members (`customerIdAttribute`) carry no definition and are skipped. 501 elements result.
2. **Parse the Liquibase XML** (`parse_fineract`). The file is rejected if it contains a `DOCTYPE` or `ENTITY` declaration (guard against XML entity tricks), then parsed with `xml.etree.ElementTree`. Each `createTable` gives a table and its columns; a column is a key when its constraint has `primaryKey="true"`; `addForeignKeyConstraint` entries fill `references_table`. 220 tables and 2,062 elements result.
3. **Name normalisation** (`normalise`). The candidate business term of a column is derived as follows: strip one leading prefix (`msfsi_`, `msdyn_`, `mshied_`, `m_`, `x_`, `c_`, `r_`); split on underscores and camelCase; lower-case; expand a short list of joined words (`firstname` to `first name`, `mobileno` to `mobile number`, and similar); replace words using the synonym map (`client`, `contact`, `borrower` to `customer`; `amt` to `amount`; `no`, `num`, `nbr` to `number`; `telephone`, `mobile` to `phone`; and similar). Worked examples from the data:
   - `KYC.firstName` (A) and `m_client.firstname` (B) both become `first name`.
   - `Branch.telephoneNo` (A) becomes `telephone no`, then `phone number`; `m_staff.mobile_no` (B) becomes `mobile no`, then `phone number`. They match exactly in the concept Organisation.
   - `m_client.client_type_cv_id` (B) becomes `customer type cv id`.
4. **Concept assignment** (`table_concept`). Application A tables with unclear names are assigned from an explicit table (`TABLE_OVERRIDES`, for example Account to Customer, Lead to Loan application). Otherwise the table name is split into words and compared with an ordered rule list (`RULES`); the first rule with a matching word wins. A rule stem matches a word exactly, or as a word start when the stem is longer than three letters. Order: Platform, Accounting, Collateral, Loan application, Limit and facility, Charge and fee, Repayment and transaction, Product, Deposit account, Loan, Customer, Organisation, Reference and configuration; no match gives Other. A **column** is moved to the concept Platform when its name (letters and digits only) contains a marker such as `created`, `modif`, `owner`, `version`, `timezone`, `statecode`, `statuscode`, `exchangerate`, `deprecated` (`PLATFORM_RE`). Platform columns are kept out of the business views and are never matched.
5. **Definition status** (`definition_status`), per element: **Missing** when the description is blank; **Inadequate** when shorter than 20 characters, or when its words (ignoring a short stop-word list) are all contained in the words of the column name or display name; otherwise **Defined**. A term takes the status of its best element: the longest Defined description, else the longest Inadequate one, else Missing; the definition text is that description.
6. **Terms and exact matching.** One term exists per (concept, normalised name). Platform terms are kept separate per application. A term that has elements in both applications is an **exact** match, confidence high. 17 such terms exist.
7. **Automatic similar matching.** A term seen only in A and one seen only in B in the same concept are merged when `difflib.SequenceMatcher` ratio is at least 0.88, one-to-one, best pair first (confidence medium). In this data no pair reaches 0.88, so none are merged.
8. **Suggested matching.** For every pair of an A-only term and a B-only term in the same concept (Platform excluded), `score = max(difflib ratio of the two term strings, Jaccard overlap of their word sets)`. Pairs scoring from 0.60 up to, not including, 0.88 are candidates. Candidates are sorted by score (then names) and the best 150 are kept. This build lists 129. Each match gets a stable id, `M` plus the first 8 hex characters of the SHA-1 of `concept|term A|term B`, so the same pair keeps its id across builds. Examples and scores are in `matches.csv`. Suggestions are guesses by similar spelling: the score says nothing about meaning.
9. **Reviewer decisions** (`read_decisions`). If `review/decisions.csv` has rows (`match_id, decision, decided_on`, decision being `confirmed` or `rejected`), they are applied: a confirmed suggested match merges the two terms into one term found in both applications (method "confirmed by reviewer", confidence high); a rejected exact match splits its term in two, one per application; a rejected suggested match is removed from the pool and never suggested again; a confirmed suggestion outside the top 150 is still kept. Decisions that match nothing produce a warning. The same logic runs in the page, so the page and the CSV files agree.
10. **Mock flows.** The hand-written `FLOWS` list (Customer, Loan application, Collateral, Limit and facility from A to B; Loan, Repayment and transaction, Charge and fee from B to A) is written to `flows.csv`. The list is meant to be edited by hand.
11. **Writing outputs.** The CSV files, `data.json` and the two pages are written (section 6). The summary printed at the end gives the counts shown in the page header.

## 4. Libraries

Python standard library only; run as `python3 -I build.py` (isolated mode: the current directory and user site are not searched for modules). Modules imported by `build.py`:

| Module | Use |
|---|---|
| `csv` | Write the CSV outputs; read `review/decisions.csv` |
| `datetime` | Date stamp in `data.json` |
| `difflib` | Similarity ratio for automatic and suggested matching |
| `hashlib` | SHA-1 of the match key, to make stable match ids (not used for security) |
| `json` | Read the CDM files; write `data.json` and the inlined page data |
| `re` | Name splitting, file-name filter, platform markers, escaping of non-ASCII characters in the page |
| `sys` | Exit with a message if the XML contains a `DOCTYPE` or `ENTITY` |
| `xml.etree.ElementTree` | Parse the Liquibase XML |
| `collections` | `Counter`, `defaultdict` |
| `pathlib` | File paths |

No third-party Python package is installed or imported. No JavaScript library is used: the page is hand-written HTML, CSS, SVG and DOM calls, loads no external resource (no CDN, font file or image), and uses only the system font stack.

What would improve matching, and what each option needs:

| Option | What it improves | What it needs in a restricted environment |
|---|---|---|
| scikit-learn term-frequency (TF-IDF) similarity on names and descriptions | Better ranking of suggestions; weights rare words above common ones | Approval to install a third-party package (scikit-learn, NumPy, SciPy) from an internal mirror |
| sentence-transformers embeddings | Matches by meaning rather than spelling (for example `principal` and `loan amount`); uses descriptions | Approval of a model download or an internal model repository, the package and its dependencies (PyTorch), plus model licence review; compute capacity |
| Hosted language-model service | Same, with explanations | Data-sharing approval: dictionary text would leave the environment |
| A curated bank synonym list | Cheapest gain; extends `SYNONYMS` | Only content owners' time; no software approval |

## 5. The web page

Four tabs:

1. **Lineage**: two application boxes, one arrow per mock flow labelled with its concept. Choosing a concept highlights its arrows and lists, under each application, the tables that carry it. Choosing an application shows what is downstream and upstream of it, found by a breadth-first walk along the flows, restricted to the chosen concept if one is set.
2. **Bridge**: for one concept, Application A columns, group dictionary terms and Application B columns in three columns, joined by lines. Boxes are coloured by definition status (Defined, Inadequate, Missing; each also labelled in words). A box shows its details on click. A switch limits the view to terms found in both applications.
3. **Coverage**: per application and concept, the number of elements and the share Defined, Inadequate and Missing; and the list of terms found in both applications.
4. **Review matches**: one row per match with Confirm, Reject and Undo, filters (concept, method, not yet reviewed) and counters. Confirmed suggestions appear as links in the Bridge and in the header counts; rejected exact matches disappear from the Bridge; unreviewed exact matches stay shown; unreviewed suggestions are not drawn.

A search box finds a term or a column and jumps to it in the Bridge.

**How the data gets in.** `lineage.html` loads `data.json` with `fetch`, for web hosting. `lineage-standalone.html` contains the same data inline and works by double-click from disk, where `fetch` of a local file is normally blocked. Both pages are fragments without `html`, `head` or `body` tags.

**Where decisions are stored.** Decisions made in the page are kept in the browser's `localStorage` (key `lineage-lab-decisions-v1`), on that computer and that browser only. If storage is unavailable the page still works, and a notice says decisions will be lost on closing. To make decisions permanent, the panel "Save decisions for the next build" shows them as CSV text with a Copy button; the text is pasted into `review/decisions.csv` and `build.py` is run again (see `review/README.md`). Decisions already in `decisions.csv` are baked into the page at build time; a local Undo can still take them back in that browser.

## 6. Outputs

| File | Content |
|---|---|
| `raw/` | Downloaded sources and `SOURCES.md` |
| `dictionaries/app_a_dictionary.csv`, `app_b_dictionary.csv` | One row per element: application, table, column, data_type, description, is_key, references_table |
| `group_dictionary.csv` | One row per term: term_id, term, concept, definition, definition_status (decisions applied) |
| `mapping.csv` | Element to term: application, table, column, term_id, term, concept, method, confidence (decisions applied) |
| `matches.csv` | Exact and suggested matches: match_id, concept, term_a, term_b, example_a, example_b, score, method, decision |
| `flows.csv` | Mock flows: source_app, target_app, concept, basis |
| `review/decisions.csv`, `review/README.md` | Reviewer decisions read by the build; instructions |
| `data.json` | Everything the page needs, before decisions are applied, plus the decisions to start from |
| `lineage.html`, `lineage-standalone.html` | The page (fetch version and inline version) |
| `template.html` | Page source filled in by `build.py` |

## 7. Re-running, and swapping in a real dictionary

Run `python3 -I build.py` in the project folder. No other step is needed; all outputs are overwritten.

`build.py` reads the raw source files, not the two dictionary CSVs; the CSVs are outputs. To use a real dictionary export, replace `parse_cdm` or `parse_fineract` with a function that returns one dictionary per element with the keys `table`, `column`, `data_type`, `description`, `is_key` (`yes` or `no`), `references_table` and `display` (display name, may be empty). Those correspond to the columns the dictionary CSV needs: application, table, column, data_type, description, is_key, references_table. Then edit `APPS`, `FLOWS`, the concept rules (`TABLE_OVERRIDES`, `RULES`) and the synonym map for the bank's vocabulary.

## 8. Known limits

- Matching is by name spelling only. Descriptions are not used to match, and Application B has almost none.
- Counts of this build: 244 tables (24 + 220), 2,563 elements (501 + 2,062), 1,566 terms, 17 exact matches, 0 automatic similar matches, 129 suggested matches (cap 150), none confirmed yet. Definition status: Application A 472 Defined, 14 Inadequate, 15 Missing; Application B 6 Defined, 0 Inadequate, 2,056 Missing.
- The 17 exact matches include generic or weak ones (for example `name` and `description` in Collateral, `phone number` in Organisation); review is intended to catch these. Suggestions are noisy by design (for example `interest amount` against `capital amount`).
- Concepts come from keyword rules on table names; some tables fall under Other (34 of 244) or an arguable concept. Concepts such as Loan application have tables in A only, so the matching mock flows have nothing to show on the B side.
- Terms are scoped to a concept: the same word under two concepts is two terms.
- Flows are mock, and the lineage walk is trivial with two applications.
- The page was checked in one browser engine; clipboard copy falls back to selecting the text when the browser blocks the clipboard call.
- Decisions kept in `localStorage` are per browser and are not shared between reviewers.
