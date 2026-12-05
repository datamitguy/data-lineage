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

1. **Parse the CDM JSON** (`parse_cdm`). Each file is read with `json.loads`. For each entity the attributes are read from the `attributeGroupReference` members. A member with a data type yields one element: column = `name`, type = `dataType` (or its `dataTypeReference` when it is an object), description = `description`, display name kept for scoring. A member that links to another entity (`entity` key) yields one foreign-key element named after its `foreignKeyAttribute` (for example `bankId`, type `entityId`), with the referenced entity as `references_table` and the `explanation` text as description. A column is marked as key when its name equals the entity name plus `Id`. Two bare string members (`customerIdAttribute`) carry no definition and are skipped. 501 elements result.
2. **Parse the Liquibase XML** (`parse_fineract`). The file is rejected if it contains a `DOCTYPE` or `ENTITY` declaration, then parsed with `xml.etree.ElementTree`. Each `createTable` gives a table and its columns; a column is a key when its constraint has `primaryKey="true"`; `addForeignKeyConstraint` entries fill `references_table`. 220 tables and 2,062 elements result.
3. **Simple name normalisation** (`normalise`), used to make terms and exact matches. Strip one leading prefix (`msfsi_`, `msdyn_`, `mshied_`, `m_`, `x_`, `c_`, `r_`); split on underscores and camelCase; lower-case; expand a short list of joined words (`firstname` to `first name`); replace words with the synonym map (`client`, `contact`, `borrower` to `customer`; `no`, `num`, `nbr` to `number`; `telephone`, `mobile` to `phone`; and similar). Worked examples from the data:
   - `KYC.firstName` (A) and `m_client.firstname` (B) both become `first name`.
   - `Branch.telephoneNo` (A) becomes `phone number`; `m_staff.mobile_no` (B) becomes `phone number`. They match exactly in Organisation.
   - `m_client.client_type_cv_id` (B) becomes `customer type cv id`.
4. **Concept assignment** (`table_concept`). Application A tables with unclear names come from an explicit table (`TABLE_OVERRIDES`, for example Account to Customer). Otherwise the table name is split into words and compared with an ordered rule list (`RULES`); the first rule with a matching word wins (a stem matches a word exactly, or as a word start when longer than three letters). Order: Platform, Accounting, Collateral, Loan application, Limit and facility, Charge and fee, Repayment and transaction, Product, Deposit account, Loan, Customer, Organisation, Reference and configuration; no match gives Other. A **column** moves to the concept Platform when its name contains a marker such as `created`, `modif`, `owner`, `version`, `timezone`, `statecode`, `statuscode`, `exchangerate`, `deprecated`, `bpfduration` (`PLATFORM_RE`). Platform columns are kept out of the business views and never matched.
5. **Definition status** (`definition_status`), per element: **Missing** when the description is blank; **Inadequate** when shorter than 20 characters, or when its words (ignoring a short stop-word list) are all contained in the words of the column name or display name; otherwise **Defined**. A term takes the status of its best element (longest Defined description, else longest Inadequate, else Missing); the definition text is that description.
6. **Terms and exact matching.** One term exists per (concept, normalised name). A term with elements in both applications is an **exact** match (17 terms, unchanged from the first version of the lab; their match ids are unchanged). A bare generic name (`id`, `name`, `description`, `code`, `type`, `status`, `value`, `amount`, `number`, `date`, `key`, `count`, alone) that occurs in one application only is kept as one term per table, written `name (m_office)`, so that linking one table's `name` never pulls in every other table's `name`. This raises the term count from 1,566 to 1,801 and changes no exact match. Platform terms stay separate per application.
7. **Richer normalisation for scoring** (`tokens2`). This is used only to compare columns that are not already exact matches. Steps: the same prefix strip, split and joined-word expansion as above; singularise (`fees` to `fee`, `charges` to `charge`); expand abbreviations and synonyms (`amt`, `dt`, `no`/`num`, `acc`/`acct`, `desc`, `pct`, `org`, `addr`, `dob` to `birth date`, `tel` and `mobile` to `phone`, `ext` to `external`; `client`, `contact`, `party`, `applicant` to `customer`; `principal` to `loan amount`; `tenure`, `duration` to `term`; `office` to `branch`; `staff`, `officer` to `employee`; `charge` to `fee`); drop filler words (`of`, `the`, `for`, `and`, `to`, `in`, `on`, `at`, `with`, `or`) and the Fineract suffixes `enum`, `derived`, `cv`; drop pure numbers (`address1` becomes `address`); collapse repeated neighbouring words. The words of the column's own table are then removed from the column name, so `loan_status` in a loan table becomes `status` and `client_id` in `m_client` becomes `id`; if nothing is left, the full name is kept. Worked examples: `Branch.branchId` and `m_office.id` both become `id` once the table words are removed; `branchName` and `m_office.name` both become `name`; `Collateral.collateralValue` becomes `value`, equal to `m_loan_collateral.value`.
8. **Table matching** (`match_tables`, written to `table_matches.csv`). Each Application A table is compared with each Application B table of the same table concept (Platform tables excluded). Table words are the table name's words after `tokens2`, minus filler such as `financial`, `commercial`, `business`, `common`, `detail`, `mapping`. *Name score* = 0.6 x (share of A's table words found in B's table name) + 0.4 if the last word (the head noun) is the same. *Column overlap* = number of A columns (excluding bare `id`) that match a B column in the same table, exactly or with name similarity of at least 0.85, divided by the column count of the smaller table. *Table score* = 0.5 x name score + 0.5 x column overlap. A pair is **matched** when the score is at least 0.40 (and it shares at least one column, unless the names are fully contained and the head noun agrees), or the name score is at least 0.6 with two shared columns, or five columns are shared. 19 table pairs match in this build, for example Collateral / m_loan_collateral (0.83), Branch / m_office (0.60), Contact / m_client (0.55), KYC / m_client (0.40, by shared columns). Some matched pairs are look-alikes by name only (for example Account / glim_accounts); they only provide context and cannot link columns on their own.
9. **Column scoring** (`score_columns`). Only terms that exist in one application are candidates, and only within the same concept. For every Application A column and Application B column of such terms, the following parts are computed, and the best column pair represents the pair of terms.
   - *Name* (0 to 1): the larger of word overlap (Jaccard) and spelling ratio (`difflib`) of the two richer-normalised names. Same words in a different order count as 0.8.
   - *Description* (0 to 1): a hand-written TF-IDF cosine between B's column-name words and A's display name (weight 3) plus description (weight 1). The IDF table is computed over A's 501 columns. When B's column name has no usable word (a bare `id`), the words of B's table are used.
   - *Table context* (0 to 1): the table score of the two columns' tables when that pair is matched, else 0.
   - *Type check*: types are grouped into date, flag, number, text, id and choice. Date against number, flag or text, flag against text or number, and number against text are incompatible. This only lowers the score and never raises it.
   - *Key check*: a primary-key column against a non-key column lowers the score.
   - **Combined score** = 0.50 x name + 0.25 x description + 0.25 x table context, minus 0.30 if types are incompatible, minus 0.10 if key status differs.
   - Skipped before scoring: Application A columns that end in `Base` (currency-converted copies of another column); a bare `id` against a column that is not a bare `id`, unless the two tables have the same head noun; pairs with name below 0.5 unless the tables are matched and the description score is at least 0.60; outside a matched table pair, pairs that share only a generic word such as `date` or `type`.
10. **Bands** (`band_pairs`, thresholds in the constants at the top of the matching block, chosen by reading real output and sampling it).
    - **Auto-linked**: combined score at least 0.73, name at least 0.65, the two tables matched and sharing columns, types not incompatible, keys agree, within 0.15 of the best score of its Application A term, and the best score of its Application B term; a bare `id` pair also needs the same table head noun. Auto-linked matches join the two terms immediately, with confidence high, and stay open to review.
    - **Suggested**: not auto-linked, combined score at least 0.55, at most 3 per A term and 2 per B term, best first, capped at 300 (34 found, so the cap does not bind). Suggestions need a person's Confirm before they link.
    - **Discarded**: everything else.
    Each match gets a stable id, `M` plus the first 8 characters of the SHA-1 of `concept|term A|term B`; a pair that is unchanged keeps its id. The `why` text records the table pair, the three scores and the type and key checks.
11. **Reviewer decisions** (`read_decisions`). If `review/decisions.csv` has rows (`match_id, decision, decided_on`; `confirmed` or `rejected`), they are applied: a confirmed suggestion, or a confirmed auto match, links the two terms (method "confirmed by reviewer"); a rejected auto match is not linked; a rejected exact match splits its term in two; a rejected suggested or auto match is removed and never proposed again. Decisions that match nothing give a warning. The same logic runs in the page.
12. **Mock flows.** The hand-written `FLOWS` list is written to `flows.csv`.
13. **Writing outputs.** The CSV files, `data.json` and both pages. The summary printed at the end gives the counts shown in the page header.

## 4. Libraries

Python standard library only; run as `python3 -I build.py` (isolated mode: the current directory and user site are not searched for modules). Modules imported by `build.py`:

| Module | Use |
|---|---|
| `csv` | Write the CSV outputs; read `review/decisions.csv` |
| `datetime` | Date stamp in `data.json` |
| `difflib` | Spelling similarity ratio for name scores and table column overlap |
| `hashlib` | SHA-1 of the match key, to make stable match ids (not used for security) |
| `math` | Logarithm and square root for the TF-IDF cosine |
| `json` | Read the CDM files; write `data.json` and the inlined page data |
| `re` | Name splitting, file-name filter, platform markers, escaping of non-ASCII characters in the page |
| `sys` | Exit with a message if the XML contains a `DOCTYPE` or `ENTITY` |
| `xml.etree.ElementTree` | Parse the Liquibase XML |
| `collections` | `Counter`, `defaultdict` (word counts for TF-IDF, grouping) |
| `pathlib` | File paths |

No third-party Python package is installed or imported. No JavaScript library is used: the page is hand-written HTML, CSS, SVG and DOM calls, loads no external resource (no CDN, font file or image), and uses only the system font stack.

What would improve matching, and what each option needs:

| Option | What it improves | What it needs in a restricted environment |
|---|---|---|
| scikit-learn TF-IDF similarity on names and descriptions | Faster and better-tuned version of what `desc_sim` already does by hand | Approval to install a third-party package (scikit-learn, NumPy, SciPy) from an internal mirror |
| sentence-transformers embeddings | Matches by meaning rather than spelling (for example `principal` and `loan amount`); uses descriptions | Approval of a model download or an internal model repository, the package and its dependencies (PyTorch), plus model licence review; compute capacity |
| Hosted language-model service | Same, with explanations | Data-sharing approval: dictionary text would leave the environment |
| A curated bank synonym list | Cheapest gain; extends `SYNONYMS` | Only content owners' time; no software approval |

## 5. The web page

Four tabs:

1. **Lineage**: two application boxes, one arrow per mock flow labelled with its concept. Choosing a concept highlights its arrows and lists, under each application, the tables that carry it. Choosing an application shows what is downstream and upstream of it, found by a breadth-first walk along the flows, restricted to the chosen concept if one is set.
2. **Bridge**: for one concept, Application A columns, group dictionary terms and Application B columns in three columns, joined by lines. Boxes are coloured by definition status (Defined, Inadequate, Missing; each also labelled in words). A box shows its details on click. A switch limits the view to terms found in both applications.
3. **Coverage**: per application and concept, the number of elements and the share Defined, Inadequate and Missing; the list of matched table pairs; and the list of terms found in both applications.
4. **Review matches**: one row per match (exact, auto-linked, suggested) with an Evidence column showing the score breakdown, and Confirm, Reject and Undo buttons; filters (concept, method, not yet reviewed) and counters. Confirmed suggestions appear as links in the Bridge and in the header counts; auto-linked matches are already links until rejected; rejected exact and auto-linked matches disappear from the Bridge; unreviewed exact matches stay shown; unreviewed suggestions are not drawn. The Bridge detail panel shows "Why linked" for linked terms.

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
| `matches.csv` | Exact, auto-linked and suggested matches: match_id, concept, term_a, term_b, example_a, example_b, score, method (exact / auto / suggested), decision, why (score breakdown) |
| `table_matches.csv` | Matched table pairs: app_a_table, app_b_table, concept, name_score, column_overlap, shared_columns, score |
| `review/sample_check.csv` | Hand check of the auto-linked band and of a random sample of the suggested band (section 8) |
| `flows.csv` | Mock flows: source_app, target_app, concept, basis |
| `review/decisions.csv`, `review/README.md` | Reviewer decisions read by the build; instructions |
| `data.json` | Everything the page needs, before decisions are applied, plus the decisions to start from |
| `lineage.html`, `lineage-standalone.html` | The page (fetch version and inline version) |
| `template.html` | Page source filled in by `build.py` |

## 7. Re-running, and swapping in a real dictionary

Run `python3 -I build.py` in the project folder. No other step is needed; all outputs are overwritten.

`build.py` reads the raw source files, not the two dictionary CSVs; the CSVs are outputs. To use a real dictionary export, replace `parse_cdm` or `parse_fineract` with a function that returns one dictionary per element with the keys `table`, `column`, `data_type`, `description`, `is_key` (`yes` or `no`), `references_table` and `display` (display name, may be empty). Those correspond to the columns the dictionary CSV needs: application, table, column, data_type, description, is_key, references_table. Then edit `APPS`, `FLOWS`, the concept rules (`TABLE_OVERRIDES`, `RULES`) and the synonym map for the bank's vocabulary.

## 8. Known limits

Counts of this build (no reviewer decisions): 244 tables (24 + 220), 2,563 elements (501 + 2,062), 1,801 terms. Linked terms: 17 exact, 4 auto-linked, 34 suggested. Columns in linked terms: Application A 27 (23 before the richer matching), Application B 40 (36 before). If every suggestion were confirmed more would link, but see the precision below.

**Sample check** (`review/sample_check.csv`; verdicts given by reading the two columns, their types and A's description, strictly: "unsure" is not counted as right).

| Band | Checked | Right | Unsure | Wrong |
|---|---|---|---|---|
| Auto-linked | 4 of 4 (fewer than the 30 asked for exist) | 4 | 0 | 0 |
| Suggested | 30 of 34, random (seed 20261205) | 3 | 3 | 24 |

Auto-linked precision is 4 of 4 on a very small band; this does not establish that the band is 90 percent precise in general. An earlier, looser setting (combined score at least 0.70 and no requirement that the tables share columns) gave 8 auto-linked matches of which 6 were right and 2 unsure (75 percent), so the thresholds were tightened to the current values. Suggested precision is about 10 percent right (20 percent counting unsure): the suggestions are a list of candidates to look at, not a list of likely links. Earlier looser settings gave 150 or more suggestions with a similar or worse hit rate.

Other limits:

- The two dictionaries overlap little: a CRM product and a loan-servicing product share few columns, and most real matches (names, dates of birth, phone numbers) were already exact. The richer matching adds only a handful of links on this pair of sources.
- Matching works at the level of terms. Linking an A term to a B term that occurs in several B tables brings all of that term's B columns along (the examples column shows "+N more"); the best column pair shown in the evidence is only one of them.
- Matching is within one concept. Concepts come from keyword rules on table names, so a table in the wrong concept cannot match its counterpart; some tables fall under Other (34 of 244).
- Some matched table pairs are look-alikes by name (Account / glim_accounts, Product / m_share_product); they add context score to columns whose names are already similar.
- The 17 exact matches include generic or weak ones (for example `name` and `description` in Collateral); review is meant to catch them.
- The type groups and the weights were set by hand and inspected on this one pair of sources; they are not tuned on a wider set.
- Concepts such as Loan application have tables in A only, so the matching mock flows have nothing to show on the B side. Flows are mock, and the lineage walk is trivial with two applications.
- The page was checked in one browser engine; clipboard copy falls back to selecting the text when the browser blocks it. Decisions kept in `localStorage` are per browser and are not shared between reviewers.
