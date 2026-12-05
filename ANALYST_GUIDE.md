# Data lineage build: procedure for the data analyst

This guide gives the order of work for building the lineage model described in [LINEAGE_WHITE_PAPER.md](LINEAGE_WHITE_PAPER.md). Follow the steps in sequence. Each step states what goes in, what to do, what file comes out, and what to check before moving on.

Read sections 4 to 9 of the white paper first. This guide does not repeat the reasoning.

Nothing in this guide has been run against a real export yet. Where a file layout or field name is expected but not confirmed, it is marked **confirm on first file**.

## How the work is organised

Do the whole procedure twice.

1. **Pilot.** Two or three strategic applications and one subject area. The aim is a working script and a first set of views, not coverage.
2. **Full build.** All strategic applications, then the non-strategic ones.

Do not start the full build until the pilot has passed the check in step 12.

| Step | What it produces |
| --- | --- |
| 0. Request the inputs | The files from IT |
| 1. Set up the workspace | Folders, Python environment, offline model |
| 2. Check the inputs | A completeness note |
| 3. Build the inventory | `tables.csv`, `columns.csv`, `relationships.csv`, `actors.csv` |
| 4. Reconcile with the dictionary | `reconciliation.csv` |
| 5. Extract usage from applications | `usage.csv` (application rows) |
| 6. Extract usage from flows | `usage.csv` (flow rows) |
| 7. Add external systems | `usage.csv` (external rows) |
| 8. Triage the tables | `triage` column on `tables.csv` |
| 9. Derive subject areas | `classification.csv` |
| 10. Assemble the graph | `graph.gexf`, `graph.json` |
| 11. Propose golden sources and run the checks | `ownership_matrix.csv`, `golden_sources.csv`, `findings.csv`, `exceptions.csv` |
| 12. Review and sample | Signed-off review files |
| 13. Publish the views | HTML views, Gephi file |
| 14. Assemble the verification pack | One folder for IT |
| 15. Re-run monthly | `drift_report.csv` |

## Step 0. Request the inputs

Send IT one request. Every item is structure only. No customer or business records are needed.

| # | Item | Why it is needed |
| --- | --- | --- |
| 1 | Every table and column, with logical name, display name, description, data type, custom or built-in flag, creation date and publisher prefix, for every environment | The inventory |
| 2 | Every relationship between tables | Structural grouping in step 9 |
| 3 | The exported package of every canvas application (`.msapp` files, or solution exports that contain them), strategic and non-strategic | Read and write evidence. Without these there is no lineage |
| 4 | The definition of every Power Automate flow (inside solution exports, as JSON) | Read and write evidence between applications |
| 5 | The application inventory: name, environment, owner or maker, created date, last modified date, last launched date where recorded | To find untraced applications |
| 6 | The list of integrations: each API or data platform that connects to Dataverse, the account it uses, and the tables that account may read or write | External systems. A placeholder is acceptable at first |
| 7 | The list of strategic applications | Defines the core scope |

Also ask two questions and record the answers:

- Does the table count include Microsoft's built-in tables?
- Is Dataverse auditing or activity logging enabled in production?

**Check before moving on:** items 1 to 5 and 7 have arrived. Items 3 and 4 are the ones most likely to be missing. Do not proceed on table and column lists alone.

## Step 1. Set up the workspace

Work on the approved local machine. Nothing is uploaded anywhere.

Folder layout:

```
lineage/
  inputs/        files from IT, never edited
    metadata/
    apps/
    flows/
    dictionary/
  work/          intermediate files, one per step
  review/        files a person edits
  outputs/       views and the verification pack
  scripts/       one script per step, numbered
  config/        metamodel.yaml, reference_areas.csv, strategic_apps.csv
```

Create a Python environment and install the libraries. This needs internet access once.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install pandas openpyxl pyyaml networkx python-igraph leidenalg sentence-transformers scikit-learn rapidfuzz pydantic pytest
```

Download the embedding model while online, so later runs work offline. Any general sentence embedding model is suitable; `all-MiniLM-L6-v2` is a small, common choice.

Install Gephi and Graphviz as separate programs if they are permitted on the machine.

Write `config/metamodel.yaml` listing the seven entity types and seven relationship types from section 4 of the white paper. Every later script validates against it.

**Check before moving on:** `python -c "import pandas, networkx, igraph, leidenalg, sentence_transformers, rapidfuzz"` runs with no error, with the network disconnected.

## Step 2. Check the inputs

Before any analysis, establish that the export is complete.

1. Count tables and columns per environment. Compare with the figures IT quoted.
2. Count application packages. Compare with the application inventory (item 5). List every application in the inventory that has no package.
3. Open three application packages by hand. An `.msapp` file is a zip archive. Confirm it contains a `Src` folder with `.pa.yaml` files.
4. Applications saved before the current source format lack the `Src` folder. List them. They must be opened and re-saved in Power Apps Studio by IT before they can be read.
5. Open three flow definitions and confirm they are readable JSON.

Output: `work/02_input_check.md`, a short note with the counts and the two lists (applications with no package; packages with no `Src` folder).

**Check before moving on:** every strategic application has a package with a `Src` folder. Gaps in non-strategic applications are recorded, not fixed now.

## Step 3. Build the inventory

Load the metadata into four flat files. These are the nodes of the graph.

| File | One row per | Columns |
| --- | --- | --- |
| `tables.csv` | Table | `table_id` (logical name), `display_name`, `description`, `is_custom`, `created_on`, `prefix`, `environment` |
| `columns.csv` | Column | `column_id` (`table.column`), `table_id`, `display_name`, `description`, `data_type`, `is_custom`, `created_on` |
| `relationships.csv` | Declared relationship | `from_table`, `to_table`, `relationship_name` |
| `actors.csv` | Application, flow or external system | `actor_id`, `name`, `kind` (`application`, `flow`, `external`), `is_strategic`, `owner`, `environment`, `last_modified`, `last_used` |

Rules:

- Keep built-in tables in `tables.csv` with `is_custom = False`. They are excluded later, not deleted, because custom tables reference them.
- Take `prefix` as the part of the logical name before the first underscore.
- Set `is_strategic` from `config/strategic_apps.csv`.

**Check before moving on:** row counts match step 2. No `table_id` or `column_id` is duplicated within an environment. Every column's `table_id` exists in `tables.csv`.

## Step 4. Reconcile with the dictionary

Match the data dictionary to the inventory by table and column name.

Output: `work/04_reconciliation.csv`, one row per column, with `status`:

| Status | Meaning | Action |
| --- | --- | --- |
| `both` | In the dictionary and in Dataverse | Carry the dictionary description into `columns.csv` where the Dataverse description is empty |
| `dataverse_only` | Exists but undocumented | Report the count. This is the measure of uncontrolled growth |
| `dictionary_only` | Documented but no longer exists | Report. No further action |

Use exact matching on logical names first. Use `rapidfuzz` only to suggest matches for the remainder, and do not accept a fuzzy match without looking at it.

**Check before moving on:** the three counts add up to the union of both sources. Record the share that is `dataverse_only`.

## Step 5. Extract usage from applications

This is the core of the work and the least certain step. Do it for the pilot applications first.

Goal: one row in `usage.csv` for each place an application reads or writes a table.

| Column | Content |
| --- | --- |
| `actor_id` | The application |
| `table_id` | The Dataverse table |
| `column_id` | The column, where it can be determined; otherwise blank |
| `mode` | `read` or `write` |
| `dependency` | `direct` if the value is taken or stored; `indirect` if the table is only used in a filter or lookup condition |
| `evidence` | Application, screen, control, property, and the formula text |
| `confidence` | `high`, `medium` or `low` |
| `method` | `formula`, `form_binding`, `gallery_binding`, `manual` |

Procedure for each application package:

1. **Unzip** the `.msapp` to a working folder.
2. **List the data sources.** The package holds a list of the data sources the application connects to. *Expected location: `References/DataSources.json`. Confirm on first file.* Keep only Dataverse tables, and map each data source name to its `table_id`. This list is the application's vocabulary: a name in a formula is a table only if it appears here.
3. **Read the formulas.** Load each `.pa.yaml` file in `Src`. Walk every control and every property. Each property value that starts with `=` is a Power Fx formula.
4. **Find writes.** Search each formula for the functions that change data: `Patch`, `Collect`, `Remove`, `RemoveIf`, `UpdateIf`, `Update`. The first argument is the target. Record a write only if the target is in the data source list from step 2.
5. **Find reads.** Search for `Filter`, `LookUp`, `Search`, `First`, `Sort`, `SortByColumns`, `CountRows`, and any bare reference to a data source name. Record a read for each data source named.
6. **Resolve bindings.** A gallery's `Items` property that names a data source is a read. A form's `DataSource` property names the table, and `SubmitForm(FormName)` elsewhere is a write to that table. Record these with method `form_binding` or `gallery_binding`.
7. **Find columns where possible.** In `Patch(Table, record, {Column: value})`, the field names in the record are columns written. In a form, the data cards name the columns. Elsewhere, leave `column_id` blank.

Pitfalls to handle explicitly:

- **Collections are not tables.** `Collect(colOrders, ...)` writes to an in-memory collection. It is a write only when the target is a data source. The inner expression may still read a table.
- **Whole-record saves.** A form submit writes every column on the form. Record table-level write with confidence `high` and column-level with `medium`.
- **Run-time choice of table.** Where the target is chosen by a variable or `Switch`, record every candidate with confidence `low` and add a row to `exceptions.csv`.
- **Text matching is approximate.** A data source name inside a text string or comment will produce a false match. Strip comments and string literals before searching.

Set `confidence` as follows: `high` for a write or read found in a formula with a literal data source name; `medium` for column-level detail inferred from forms or naming; `low` for anything involving run-time choice.

Before writing a parser from scratch, look at PowerDocu (open source, MIT licence), which already reads application packages and lists the data sources each one uses. It may save time on steps 1 to 3. The Power Fx compiler is also open source and may allow proper parsing in place of text matching. Neither has been tested for this purpose here.

**Check before moving on:** for two pilot applications, open the application in Power Apps Studio with its owner and compare by hand. Every table the owner says the application writes must appear as a write. Record what was missed and fix the rule, not the row.

## Step 6. Extract usage from flows

Flows are frequently the hidden mover of data between applications.

For each flow definition:

1. Load the JSON and walk every action, including actions nested in conditions and loops.
2. Keep actions that use the Dataverse connector.
3. Map the operation to a mode. *Expected operation names, confirm on first file:* list rows and get a row are reads; add a new row, update a row and delete a row are writes.
4. Take the table from the action's parameters.
5. Append to `usage.csv` with `actor_id` set to the flow, `method` set to `flow_action`, and the action name as evidence.

Then detect movement: where one flow reads table A and writes table B, add a candidate row to `work/06_derivations.csv` (`from_table`, `to_table`, `via`). These are confirmed in step 11.

**Check before moving on:** every flow in `actors.csv` has at least one usage row or is listed as using no Dataverse table.

## Step 7. Add external systems

Until IT supplies the integration list, add a single placeholder actor named `External systems (unspecified)` with no usage rows, so the views show that the gap exists.

When the list arrives, for each system:

1. Add a row to `actors.csv` with `kind = external`.
2. For each table its account may read or write, add a row to `usage.csv` with `method = permission` and `confidence = medium`.

Permission shows what a system may do, not what it does. Keep these at `medium` until the system's owner confirms, or until audit logs corroborate.

## Step 8. Triage the tables

Assign every table to one category. This decides where review effort goes.

| Category | Rule |
| --- | --- |
| `platform` | `is_custom = False` |
| `core` | Custom, and used by at least one strategic application, a flow belonging to one, or an external system |
| `peripheral` | Custom, used only by non-strategic applications |
| `unused` | Custom, with no row in `usage.csv` |

Write the category to a `triage` column on `tables.csv`.

**Check before moving on:** report the four counts. If `unused` is very large, check that step 5 covered every application before believing it. A table can look unused only because its application had no readable package.

From here on, steps 9, 11 and 12 apply to `core` tables first.

## Step 9. Derive subject areas

Produce a subject area and a business term for every core table and column, with a confidence level. Follow section 5 of the white paper.

1. **Structural grouping.** Build a graph of core tables from `relationships.csv`. Run the Leiden algorithm (`leidenalg`). Record the community of each table.
2. **Semantic grouping.** For each table, build one text: display name, description, and its column display names. Embed the texts with the sentence embedding model. Cluster them (`scikit-learn`, agglomerative clustering is a reasonable start).
3. **Reconcile.** Where a table's structural community and semantic cluster correspond, mark it `firm`. Where they do not, mark it `review`.
4. **Name.** Match each group to `config/reference_areas.csv` (start from the list in section 5.4 of the white paper) by comparing the group's most frequent terms with the reference names and descriptions. Unmatched groups get a provisional name and the flag `new`.
5. **Place columns.** Each column inherits its table's subject area. Then compare each column's own text with the reference areas. Where it matches a different area strongly, place it there and flag it `possible_copy`.
6. **Assign business terms.** Within a subject area, group columns that mean the same thing under one business term name.

Output: `work/09_classification.csv` with `column_id`, `table_id`, `subject_area`, `business_term`, `confidence`, `flags`.

Tune by looking, not by metric alone. Load the structural graph into Gephi, colour by community, and see whether the groups make business sense. Adjust the Leiden resolution setting until they do.

If a language model is permitted locally, use it only to propose business term names where descriptions are weak. Every proposal goes to review.

**Check before moving on:** every core column has exactly one subject area and one business term. `Unclassified` is allowed and is counted.

## Step 10. Assemble the graph

Load everything into one `networkx` graph.

- Nodes: subject areas, business terms, actors, tables, columns. Each has a `type` attribute from the metamodel.
- Edges: `belongs_to`, `means`, `reads`, `writes`, `references`, `derived_from`, `golden_source_of`. Each `reads`, `writes` and `derived_from` edge carries `evidence`, `confidence` and `dependency`.

Validate every node and edge against `config/metamodel.yaml` with `pydantic`. The build must fail if anything does not conform.

Write two files:

- `outputs/graph.gexf` for Gephi. Include tables and actors only. Leave columns out.
- `outputs/graph.json` for the HTML views.

**Check before moving on:** node counts by type equal the row counts of the source files. No edge points at a missing node.

## Step 11. Propose golden sources and run the checks

1. **Ownership matrix.** For each actor and business term, record whether the actor creates, reads, updates or deletes. Where the extraction cannot separate create from update, record `W`. Write `outputs/ownership_matrix.csv`.
2. **Propose a golden source** for each business term:
   - exactly one writer: that actor, confidence `high`;
   - several writers: the actor whose publisher prefix matches the table, else the actor with the most write evidence, confidence `medium`;
   - no writer: none.
   Write `review/golden_sources.csv` with a blank `confirmed_by` column.
3. **Confirm derivations.** For each candidate in `work/06_derivations.csv`, keep it where source and target columns share a business term or where the application owner confirms the hand-over. Remember that two values with similar names at different lifecycle stages are two business terms.
4. **Run the six control checks** from section 6.4 of the white paper. Write `outputs/findings.csv` with `check`, `table_id`, `business_term`, `actors`, `evidence`, `severity`.
5. **Collect exceptions.** Everything the extraction could not settle goes in `outputs/exceptions.csv` with the reason.

Write each check as a `pytest` test as well, so the checks run on every build.

**Check before moving on:** every finding can be opened and traced to its evidence in under a minute. If it cannot, the evidence field is too thin; go back to step 5.

## Step 12. Review and sample

This is the only step that depends on judgement.

1. **Subject area names.** Review every group flagged `new` or `review` in `work/09_classification.csv`. Confirm or correct. Do not hand-edit `firm` rows; if they look wrong, change the rule in step 9 and re-run.
2. **Medium and low confidence usage.** Review each with the application owner where possible. Mark `confirmed`, `rejected` or `unknown`.
3. **Golden sources.** Walk `review/golden_sources.csv` with each application owner. Ownership is held at application level, so the application owner confirms. Fill `confirmed_by`.
4. **Sample the high confidence rows.** Draw a random sample of at least 50 high confidence usage rows. Check each against its evidence. Record the error count.

Keep every correction in the `review/` folder as an override file that the scripts read. Never edit a file in `work/` or `outputs/` by hand, or the next run will lose the change.

**Check before moving on (pilot gate):** the sample error rate is low enough that IT would accept it. If more than two or three rows in fifty are wrong, find the rule responsible, fix it, and re-run from step 5. Only then begin the full build.

## Step 13. Publish the views

Generate the views from `outputs/graph.json`. Never draw one by hand.

| View | Content | Tool |
| --- | --- | --- |
| Application map | Strategic applications, with non-strategic applications and external systems each as one aggregate; line weight is the number of shared tables | HTML |
| Application swimlanes | One lane per application; core tables in the lane of their golden source, grouped by subject area | HTML or Graphviz |
| Table view | One table: columns, readers, writers, derivations | HTML |
| Ownership matrix | Actors against business terms | HTML or the CSV |
| Control findings | The findings list | HTML or the CSV |
| Whole estate | All tables and actors | Gephi, for analysis only |

[lending-lineage-demo.html](lending-lineage-demo.html) shows the intended result on invented data. Its data sits in two arrays near the top of its script, `ACTORS` and `TABLES`. To reuse the page, write a script that generates those two arrays from the graph. Load core tables only: the page is not designed for thousands of tables on one screen. For a large estate, generate one page per application.

In Gephi, open `graph.gexf`, run the ForceAtlas 2 layout, and colour nodes by subject area. Use it to find isolated clusters and heavily shared tables. Do not present it to business users.

**Check before moving on:** pick three business terms and trace each from origin to last reader in the views. The trace must agree with what the application owners say.

## Step 14. Assemble the verification pack

Put five items in `outputs/verification_pack/` for IT.

| Item | Source |
| --- | --- |
| The metamodel | `config/metamodel.yaml`, with a one-page explanation |
| The inventory reconciliation | Counts per environment from steps 2 and 4 |
| The classification | `work/09_classification.csv`, with the sample result and all reviewed rows |
| The golden source register | `review/golden_sources.csv`, with `confirmed_by` filled |
| The exception register | `outputs/exceptions.csv`, each row explained or marked for acceptance |

Add a cover note stating what the model does and does not assert, taken from section 12.3 of the white paper.

## Step 15. Re-run monthly

Once the first build is approved:

1. Request a fresh export each month.
2. Run all scripts end to end. The `review/` overrides are re-applied automatically.
3. Compare with the last approved build and write `outputs/drift_report.csv`: new tables, removed tables, new writers, new findings, findings closed.
4. Review only the differences. Send the drift report to IT and to the affected application owners.

Report the number of new tables each month. It is the simplest measure of whether the controls on table creation are working.

## Checklist: what to confirm on real files

These points are stated from documentation or expectation and have not been tested on an export.

- [ ] The location and layout of the data source list inside an application package (step 5.2).
- [ ] That every strategic application has `.pa.yaml` source files, or has been re-saved (step 2).
- [ ] How a form's data source and data cards appear in `.pa.yaml`, for column-level writes (step 5.6).
- [ ] The exact operation names of Dataverse actions in flow JSON (step 6.3).
- [ ] Whether the metadata export includes the publisher prefix and custom flag, or whether they must be derived from names (step 3).
- [ ] Whether PowerDocu or the Power Fx compiler can replace part of step 5.
- [ ] How long the embedding and clustering in step 9 take on the full set of core tables.
- [ ] Whether Gephi and Graphviz may be installed on the working machine.

## What to escalate, and to whom

| Situation | Escalate to |
| --- | --- |
| Application packages or flow definitions missing from the export | IT |
| An application with no `Src` folder that must be re-saved | IT |
| Two application owners both claim a table | The platform lead, for a decision |
| A table used by an external system with no named owner | IT, then the platform lead |
| An application with no traceable owner | The platform lead, as a candidate for quarantine |
| A sample error rate that will not come down | Stop and review the extraction approach before continuing |
