# Data lineage on a low-code platform

How to recover data lineage and ownership on a low-code platform whose tables have grown without control, with Microsoft Power Platform as the reference implementation.

| File | What it is for |
| --- | --- |
| [LINEAGE_WHITE_PAPER.md](LINEAGE_WHITE_PAPER.md) | The white paper: a knowledge graph method for data lineage, golden sources and governance. Includes delivery through a Power BI report or a custom code component (section 10.3) and library governance in restricted environments (section 13.5). The two figures are in [figures/](figures/). |
| [ANALYST_GUIDE.md](ANALYST_GUIDE.md) | The procedure for the data analyst: sixteen steps in order, from requesting the inputs to the monthly re-run. |
| [lending-lineage-demo.html](lending-lineage-demo.html) | A single-file demo of the views the paper describes, on invented data. Download it and open it in a browser. |
| [lineage-lab/](lineage-lab/HOW_IT_WORKS.md) | A test of the method on two real public data dictionaries (Microsoft's Common Data Model banking entities and Apache Fineract): the raw sources, the two dictionary exports, the group dictionary, the match list, the build script and the lineage page with a tab for confirming or rejecting matches. Standard Python only, no external libraries. Start with [HOW_IT_WORKS.md](lineage-lab/HOW_IT_WORKS.md); open `lineage-lab/lineage-standalone.html` in a browser. |

## What is real and what is not

- The demo uses invented applications, tables and columns.
- The lineage lab uses real public dictionaries; sources and licences are in [lineage-lab/raw/SOURCES.md](lineage-lab/raw/SOURCES.md). The matches between the two applications are calculated and need a person to confirm them. The data flows between the two applications are mock.
- Nothing here has been run against a real platform export.
