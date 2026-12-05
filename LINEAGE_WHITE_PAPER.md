# Data Lineage and Ownership on Low-Code Platforms: A Knowledge Graph Method

30 November 2026

## Executive summary

Organisations that build business applications on low-code platforms often lose control of the data beneath them. Applications read each other's tables, create new tables without review, and store the same fact in several places. Over time no one can state where a data element originates, which application owns it, or what depends on it.

This paper sets out a method for recovering that control. The method builds a knowledge graph of the platform from the platform's own technical records. Data lineage, the data model, ownership and control findings are then produced as views of that single graph.

The method rests on four positions:

- **Evidence over description.** A data dictionary records what exists. Lineage requires a record of what reads and writes each data element, and that record sits in application definitions and platform metadata.
- **Classification before ownership.** Data elements are grouped into business subject areas, derived automatically and confirmed once, so that ownership can be assigned on a stable basis.
- **One golden source per data element, per stage of its life.** Ownership follows the business event that creates or changes a value, not the name of the field.
- **Control alongside modelling.** A model of an estate that is still growing without restraint is out of date on the day it is approved. Preventive controls are introduced in parallel.

The outcome is a reproducible model that the platform team verifies once and thereafter reviews by exception. Microsoft Power Platform and Dataverse are used as the reference implementation throughout. The method applies equally to other low-code platforms that expose their metadata and application definitions.

## 1. The problem

Low-code platforms lower the cost of building an application to the point where data design is no longer a deliberate step. The shared data store becomes a common workspace, and its structure reflects the history of individual delivery decisions more than any intended design.

### 1.1 Symptoms

| Symptom | Description | Consequence |
| --- | --- | --- |
| Cross-application reads | Applications query tables created by other applications, with no agreed interface | A change to one application breaks another without warning |
| Uncontrolled creation | Builders add tables and columns as needed, with no check for existing equivalents | The estate grows faster than it can be documented |
| Divergent duplicates | The same business fact is stored in several tables and maintained separately | Values disagree and no version is authoritative |
| Untraceable legacy | Applications built by earlier teams remain in use with no known owner | Risk cannot be assessed and retirement cannot be planned |
| Absent lineage | No record links a reported value to its point of entry | Errors cannot be traced and impact cannot be analysed |

### 1.2 Root cause

These symptoms share one cause: no data element has an agreed owner. Where ownership is undefined, every application is free to create, copy or alter data, and each local decision is reasonable in isolation.

### 1.3 Why conventional documentation fails

A data dictionary is the usual starting point and is insufficient for two reasons. It is a static inventory of tables and columns and holds no record of use. It is also maintained by hand, so it lags behind an estate that changes every month.

### 1.4 Regulatory relevance

In regulated industries the problem is a compliance matter as well as an engineering one. In banking, the Basel Committee's principles for risk data aggregation and reporting (BCBS 239) require an institution to demonstrate the origin, ownership and accuracy of its risk data.

## 2. Conceptual foundations

Six related concepts are commonly proposed for this problem. They are not alternatives. Four of them form a dependency chain that this method implements; the remaining two serve analytics and follow later.

| Concept | Definition | Role in this method |
| --- | --- | --- |
| Taxonomy | A hierarchical classification in which each item belongs to one category | The subject areas and business terms into which data elements are classified |
| Ontology | A taxonomy extended with the permitted relationships and rules between categories | The metamodel: which kinds of thing exist and how they may relate |
| Knowledge graph | An ontology populated with actual instances, stored as nodes and relationships | The primary deliverable: every application, table and column, and the links between them |
| Data lineage | The path a data element follows from origin to consumption | A traversal of the knowledge graph |
| Semantic model | A curated, business-oriented structure built for analysis and reporting | Out of scope; enabled by this work |
| Semantic layer | A single set of business definitions shared by all reporting tools | Out of scope; enabled by this work |

The practical implication is that lineage is not a separate project. Once the knowledge graph is built correctly, the lineage, the data model, the ownership register and the diagrams are all queries against it.

The semantic model and semantic layer depend on settled ownership. Attempting them first reproduces the existing ambiguity in a new tool.

## 3. Design principles

Six principles govern the method. Each addresses a specific way in which lineage initiatives commonly fail.

| Principle | Statement | Failure it prevents |
| --- | --- | --- |
| Completeness by construction | The inventory is taken from platform metadata, not from interviews or documents | Objects omitted because nobody remembered them |
| Evidence on every relationship | Each link records where it was observed | Assertions that cannot be checked |
| Stated confidence | Each link carries a confidence level based on how it was derived | Inferred links being treated as fact |
| Generation, not drawing | Every diagram and register is generated from the graph | Diagrams that drift from the model |
| Repeatability | The full build runs from source to output without manual editing | A model that cannot be refreshed |
| Review by exception | People review only what the method could not settle | Review effort that scales with the size of the estate |

A further consequence follows from these principles. The method does not claim to be infallible. It claims to be complete within its stated scope, transparent about its evidence, and explicit about what it cannot determine.

## 4. The reference metamodel

The metamodel defines seven entity types and seven relationship types. It is deliberately small: every element of the estate must be expressible in these terms, and nothing outside them may enter the model.

### 4.1 Entity types

| Entity | Definition | Source |
| --- | --- | --- |
| Subject area | A business domain used to classify data | Derived automatically, confirmed once |
| Business term | A single business fact within a subject area | Data dictionary and classification |
| Application | A low-code application | Platform metadata |
| Flow | An automated process that moves or transforms data | Platform metadata |
| External system | An interface or data platform outside the low-code platform that reads or writes its tables | Integration register |
| Table | A physical table in the data store | Platform metadata |
| Column | A field within a table | Platform metadata |

### 4.2 Relationship types

| Relationship | From, to | Meaning |
| --- | --- | --- |
| belongs to | Column to table; business term to subject area | Structural containment |
| means | Column to business term | The column stores this business fact |
| reads | Application, flow or external system to table or column | Consumes the data without changing it |
| writes | Application, flow or external system to table or column | Creates, updates or deletes the data |
| references | Table to table | A declared relationship in the data store |
| golden source of | Application or external system to business term | Sole authority to create and change, at a stated lifecycle stage |
| derived from | Column to column | The same or a dependent value, moved by an application or flow |

### 4.3 Evidence and confidence

Every relationship carries two mandatory attributes.

- **Evidence.** The location where the relationship was observed, for example the application, screen and formula, or the flow and action.
- **Confidence.** High where the relationship is read directly from metadata or code. Medium where it is inferred from naming, structure or access rights. Low where it rests on a statement with no technical corroboration.

### 4.4 Lineage as traversal

Lineage for any business term is obtained by walking the graph. From the term, the *means* relationship gives the columns that hold it. The *writes* relationship gives the applications that originate it. The *derived from* and *reads* relationships give every downstream copy and consumer. Impact analysis is the same walk in the opposite direction.

### 4.5 Alignment with open standards

The metamodel is compatible with two open standards, which keeps the graph portable to other tooling.

- **W3C PROV-O.** The *derived from* relationship corresponds to `prov:wasDerivedFrom`, so the graph can be published as standard provenance data.
- **OpenLineage.** Its column lineage specification separates direct dependencies, where an output value is taken or computed from an input, from indirect ones, where an input only influences the result, as in a filter or a join. Recording the same distinction on each *reads* and *derived from* relationship prevents a filter condition from being mistaken for a source of data.

## 5. Subject areas

Subject areas are the stable frame of the model. Tables are technical objects that are renamed, copied and retired. A subject area such as Party or Collateral describes the business and changes rarely. Classifying data into subject areas is therefore the precondition for assigning ownership.

### 5.1 Automated derivation

In a large estate, subject areas cannot be assigned by hand. The method derives them in five steps.

1. **Structural grouping.** Declared relationships between tables form a network. Community detection, a standard graph technique, identifies groups of tables that are densely connected to one another. The Leiden algorithm is preferred to the older Louvain algorithm, which can return poorly connected groups (section 16).
2. **Semantic grouping.** Table names, column names and descriptions are converted to text embeddings, which are numeric representations of meaning. Tables with similar embeddings are clustered.
3. **Reconciliation.** Where the structural and semantic groupings agree, the assignment is firm. Where they differ, the table is marked for review.
4. **Naming.** Each group is matched to a reference list of subject areas and to an industry standard where one exists. A group with no match is given a provisional name from its most frequent terms and marked as new.
5. **Column placement.** A column inherits the subject area of its table. A column whose meaning belongs to a different subject area is placed there and reported as a probable copy.

The result is a subject area and business term for every table and column, each with a confidence level. Human effort is limited to confirming the generated names and resolving the items marked for review.

### 5.2 Design rules

- **Two levels only.** Subject area, then business term. Deeper hierarchies delay agreement and add little analytical value.
- **Exactly one business term per column.** A column that cannot be classified is assigned to an Unclassified area, which is itself a control finding.
- **Adopt before inventing.** Industry reference models supply tested definitions. In financial services, the Financial Industry Business Ontology (FIBO) is the principal open standard.

### 5.3 Dependence on description quality

Semantic grouping is only as good as the names and descriptions it reads. Where descriptions are sparse, the method relies more heavily on structural grouping and naming conventions, and a larger share of tables is marked for review. The first run quantifies this.

### 5.4 Illustration: a lending platform

A lending platform would typically resolve into subject areas of the following kind. The list is illustrative and serves as the reference list for naming.

| Subject area | Scope |
| --- | --- |
| Party | Borrowers, guarantors, groups and their relationships |
| Credit application | The request for credit and its supporting analysis |
| Credit decision | Approved terms, approvers and conditions |
| Facility and limit | Facilities as established, their limits and utilisation |
| Collateral | Assets held as security, valuations and charges |
| Risk rating | Ratings, scores and their history |
| Pricing and fees | Margins, rates and fee schedules |
| Covenants and conditions | Obligations, tests and breaches |
| Documentation | Legal and supporting documents and their status |
| Reference data | Shared code lists such as currency and product type |
| Workflow and audit | Tasks, statuses and activity records |

## 6. Determining the golden source

A golden source, also termed a system of record, is the single application or system with authority to create and change a data element. Every other holder has a copy and may not alter it.

### 6.1 Ownership follows the lifecycle

The most frequent error in assigning ownership is to treat values with similar names as one data element. Ownership attaches to the business event that produces a value.

A lending example illustrates the rule. The limit approved at credit decision and the limit later booked on the servicing system often carry the same name. They are produced by different events, at different times, under different authorities. They are therefore two business terms with two golden sources. A difference between them is a reportable finding, not a data quality defect.

### 6.2 The ownership matrix

The working instrument is a matrix of applications against business terms, recording for each pair whether the application creates, reads, updates or deletes the data. This is conventionally called a CRUD matrix. The method populates it from evidence and proposes as golden source the application that creates the term and performs most updates. The proposal is then confirmed by the accountable owner.

### 6.3 Level of ownership

Ownership may be assigned to a subject area or to an application. Where the organisation has named data owners by domain, subject-area ownership is preferable. Where accountability exists only at application level, which is common in low-code estates, the application owner is the accountable party and subject areas serve as classification only. The method supports both; the registers and views are then organised by application.

### 6.4 Control checks

The matrix supports six automated checks, executed on every build.

| Check | Condition detected | Risk |
| --- | --- | --- |
| Contested ownership | More than one application creates or updates a term | Conflicting updates |
| Unowned data | A term is read but no application creates it | No accountability for content |
| Duplication | A term is stored in more than one table | Divergent values |
| Ownership breach | An application writes a term owned by another | Loss of integrity at the golden source |
| Redundant data | A table or column that nothing reads or writes | Unnecessary cost and exposure |
| Unclassified data | A column with no business term | Growth outside the model |

## 7. Evidence sources

Lineage is established from technical evidence. The table below lists the sources available on Microsoft Power Platform; other platforms offer equivalents.

| Source | What it establishes | Reliability |
| --- | --- | --- |
| Dataverse metadata | All tables, columns, data types and declared relationships; whether an object is custom; creation date; publisher prefix | High |
| Solutions | The packaging of applications and the tables shipped with them | High where applications are packaged; absent otherwise |
| Canvas application definitions | The data sources each application connects to and the formulas on each screen | High at table level; medium at column level |
| Power Automate flow definitions | Read and write actions between tables, including transfers between applications | High |
| Dependency records | Components that depend on a given table | High |
| Audit log, where enabled | Actual changes by user and time | High for writes. Read operations are available where activity logging to Microsoft Purview is in use |
| Integration register and service account permissions | Tables that external systems are permitted to read or write | Medium: shows permission, not use |

### 7.1 Distinguishing reads from writes

Canvas application logic is expressed in the Power Fx formula language. A defined set of functions modifies data, including `Patch`, `Collect`, `SubmitForm`, `Remove`, `RemoveIf` and `UpdateIf`. Others retrieve it, including `Filter`, `LookUp` and `Search`, together with the data bindings of galleries and forms. Parsing each formula for these functions, and for the data source named in each call, yields the read and write relationships.

Two points of implementation follow from the platform documentation. First, the documented source format for canvas applications is a set of `.pa.yaml` files in the `Src` folder of the application package. Applications saved before this format was introduced lack the folder and must be opened and re-saved before extraction. Second, the Power Fx language is published as open source. Its compiler library is a candidate for parsing formulas into a syntax tree, which would be more reliable than text matching; its suitability should be confirmed during the pilot.

Where activity logging is enabled, read and write operations observed at run time can corroborate the relationships found by static analysis and reveal use by external systems.

### 7.2 What a data dictionary can and cannot establish

| Question | Answerable from the dictionary alone | Reason |
| --- | --- | --- |
| Which subject areas and business terms exist | Yes, as a first draft | It lists tables and columns with descriptions |
| Which application created a table | Partly | Only where naming prefixes or a source attribute identify the creator |
| Which columns are probable duplicates | Partly | Matching names suggest duplication but do not prove movement |
| Which application reads or writes a table | No | The dictionary records existence, not use |
| Which application is the golden source | No | Ownership is evidenced by writes |

A dictionary is therefore sufficient to draft the classification and insufficient to establish lineage or ownership.

### 7.3 Known limits of automated extraction

- Formulas that select a data source at run time cannot be resolved statically.
- Forms that save a whole record conceal which columns are written.
- Applications held outside the exported environments are not observed.
- External access is evidenced by permission. Actual use requires audit logs or confirmation from the system owner.

Each limit produces entries in an exception register for manual resolution.

## 8. The build method

The model is produced by a pipeline of eight stages. Each stage reads the output of the previous one and writes a file, so the build can be repeated, compared and audited.

1. **Fix the metamodel.** The entity and relationship types are recorded in a configuration file. The pipeline rejects anything that does not conform.
2. **Extract the inventory.** A read-only export captures all tables, columns, relationships, applications, flows and solutions across every environment.
3. **Reconcile with the dictionary.** The export is matched to the data dictionary. The result is three lists: documented and present, present but undocumented, and documented but no longer present.
4. **Classify.** Subject areas are derived as described in section 5, and each column is assigned a business term with a confidence level.
5. **Extract usage.** Application and flow definitions are parsed for read and write operations. Each is recorded with its evidence.
6. **Assemble the graph.** Entities and relationships are loaded. Derivations are detected where a component reads one column and writes another that carries the same business term.
7. **Run the control checks.** The six checks in section 6 are applied, a golden source is proposed for each term, and the exception register is produced.
8. **Publish.** The diagrams, the ownership matrix, the golden source register and lineage traces are generated from the graph.

Manual effort arises at two points only: confirming subject area names after stage 4, and resolving medium and low confidence items after stage 7.

The pipeline requires structural metadata and application definitions only. It does not read business records, which simplifies approval in regulated environments and allows the work to be carried out on an isolated workstation.

## 9. Operating at scale

A mature low-code estate may hold several thousand tables and tens of thousands of columns, and may add hundreds of tables each month. At that size no single diagram is legible in any tool. The method therefore separates the complete graph, which is held as data, from the views drawn from it, which are deliberately small.

### 9.1 Triage

Most tables in a large estate are not material to the applications the organisation depends on. Before any review, the pipeline assigns every table to one of four categories.

| Category | Criterion | Treatment |
| --- | --- | --- |
| Core | Read or written by a strategic application or its flows | Full classification, ownership and control checks |
| Peripheral | Used only by non-strategic or unidentified applications | Recorded against the using application; candidate for containment |
| Unused | No application, flow or integration touches it | Retirement register |
| Platform | Supplied by the platform vendor, not custom | Excluded from scope |

Human review is confined to the core category. This is what makes the method tractable: review effort follows the number of strategic applications, not the size of the estate.

### 9.2 Levels of abstraction

Views are provided at three levels, with a fourth reserved for analysis. Columns appear only at the most detailed level.

| Level | Content | Typical size | Audience |
| --- | --- | --- | --- |
| 1. Application map | Strategic applications, with non-strategic applications and external systems each shown as a single aggregate. Line weight reflects the number of shared tables. | Tens of nodes | Executives and architects |
| 2. Application view | One application: the tables it owns by subject area, the tables it reads from others, and its findings | One page per application | Application owners |
| 3. Table view | One table: columns, readers, writers and derivations | One table | Analysts and developers |
| Whole-estate graph | All applications and tables | Thousands of nodes | Data analysts, for pattern analysis |

### 9.3 Whole-estate analysis

The complete graph is best explored in a dedicated network analysis tool such as Gephi, an open-source desktop application designed for graphs of this size. It serves three analytical purposes.

- **Validating subject areas.** Its community detection applies the same family of technique used in section 5, so proposed subject areas appear as visible clusters.
- **Locating isolated groups.** Clusters with no connection to a strategic application usually indicate legacy solutions.
- **Locating hubs.** Tables connected to many applications are shared data and are the first candidates for formal ownership.

A whole-estate rendering shows structure, not detail. It is an analyst's instrument and is not suitable as the view presented to business stakeholders. It should be loaded at table level; adding columns increases volume without adding insight.

### 9.4 Rate of change

Where an estate grows by several percent each month, an approved model degrades at the same rate. Two consequences follow. Preventive controls on table creation, described in section 11, should be introduced at the outset and not deferred until the model is complete. The pipeline should also be scheduled, so that each run reports only the difference from the last approved state.

## 10. Presentation views

Two diagram forms present the model to stakeholders. Both are generated from the graph and are filtered to one of the levels in section 9.

### 10.1 Network view

The network view shows applications and data elements as nodes and their read, write and derivation relationships as lines. It answers the question of what depends on what.

![Figure 1: network view (illustrative)](figures/figure-1-network-view.png)

*Figure 1: network view (illustrative)*

Figure 1 shows the pattern in miniature. Two applications each own one data element, and one reads from the other. A third application writes a copy that has no agreed owner and no subject area, which is the condition the control checks are designed to expose.

In practice the view is offered through three filters: by subject area, by application, and as a trace of a single business term from origin to final consumer. In an interactive rendering, selecting any line displays its evidence.

### 10.2 Application swimlane view

The swimlane view assigns each application a vertical lane and places every table in the lane of its golden source. It answers the question of who is accountable for what, and is the natural primary view where ownership is held at application level.

![Figure 2: application swimlane view (illustrative)](figures/figure-2-swimlane-view.png)

*Figure 2: application swimlane view (illustrative)*

Figure 2 shows the same example as lanes. A line crossing between lanes represents data moving between applications.

Placement follows four rules, so that the diagram requires no manual layout.

- **One lane per application, one position per table.** A table appears once, in the lane of its golden source.
- **Grouping by subject area.** Within a lane, tables are ordered and labelled by subject area.
- **Unowned tables remain visible.** A table with no agreed owner is placed in the lane of the application that created it and is marked as a finding.
- **Unused tables are separated.** Tables that nothing reads or writes are placed in a final lane outside any application.

The diagram is read in two directions. The contents of a lane show the extent of an application's responsibility. The lines crossing between lanes show coupling: two lanes joined by many lines cannot be changed independently.

### 10.3 Delivery within the platform

The views are independent of any tool, but they gain most when delivered where users already work and where access follows existing security roles. On Microsoft Power Platform there are two practical delivery options: a Power BI report, and a custom code component built with the Power Apps component framework (PCF). In both, the pipeline computes the graph and the delivery layer only draws it. Neither option performs the lineage analysis.

#### 10.3.1 The shared data contract

Both options read the same two tables, which the pipeline writes at the end of each run. Because the contract is shared, an organisation can start with one option and add the other without rework.

| Table | One row per | Minimum columns |
| --- | --- | --- |
| Node | Business term, table, application or external system | Identifier, name, node type, subject area, owning application, definition text, definition status |
| Relationship | Connection between two nodes | Source identifier, target identifier, relationship type, confidence, evidence reference, review status |

Definition status drives the colour of each node and takes three values.

| Status | Rule | Suggested colour |
| --- | --- | --- |
| Defined | A definition is present and passes the adequacy rule | Green |
| Inadequate | A definition is present but is shorter than an agreed length, or only restates the name | Amber |
| Missing | No definition is recorded | Red |

Users may edit the definition text and the review status. They do not edit relationships, which the pipeline regenerates from evidence at each run. A relationship that a reviewer rejects is recorded as an exception and suppressed in later runs.

#### 10.3.2 Option A: Power BI report

A report presents the graph through a network visual and surrounds it with conventional pages for coverage and control findings. The steps are as follows.

1. Publish the node and relationship tables to an agreed location. Files are sufficient for a pilot; Dataverse tables or another governed store are appropriate once the report is shared.
2. Import both tables into a semantic model and relate the source and target identifiers of the relationship table to the node table.
3. Select a network visual from those the organisation permits: a certified marketplace visual, a visual published to the organisational store, or a visual built in-house.
4. Bind the source, the target and the colour category, using definition status as the category.
5. Add filters for subject area, application, node type and definition status, and set the opening page to a single subject area so that the first view is readable.
6. Add supporting pages: definition coverage by application and subject area, the ownership matrix, and the control findings list.
7. Publish to a workspace, apply row-level security where views must differ by audience, and schedule a refresh after each pipeline run.
8. Where users must update definitions, embed an application form in the report that writes to the definition table, and refresh the visual after each save.

Script visuals that run Python or R inside the report are not a suitable basis. They return a static image, are subject to execution limits in the service, and Microsoft has announced their retirement in May 2027.

#### 10.3.3 Option B: custom code component

A code component is a control written in TypeScript that renders inside a model-driven or canvas application. It gives full control of layout and interaction and places the graph beside the forms used to maintain definitions. The steps are as follows.

1. Confirm the prerequisites. An administrator enables code components in each environment where a canvas application will use them. The developer needs Node.js, the Power Platform command-line tools and access to an approved package registry.
2. Create the node and relationship tables in Dataverse, assign security roles, and load them from the pipeline.
3. Scaffold a dataset component with the command-line tools, taking the node and relationship tables as inputs.
4. Add one graph rendering library as a build-time dependency and implement the rendering: nodes and relationships, colour by definition status, filtering by subject area, and an output event that reports the selected node to the host application.
5. Produce a production build. The library is compiled into the component bundle, so nothing is downloaded when the component runs.
6. Package the component in a solution under a dedicated publisher and import it into a development environment. Place it on a model-driven form or custom page, or on a canvas screen.
7. Submit the bundle for security review: source review, dependency scan, and confirmation that the component makes no call outside the platform.
8. Promote the managed solution through test to production, and assign an owner for versioning and maintenance.
9. Provide editing through the host application. Selecting a node opens its record, where the definition and review status are maintained under normal Dataverse security and auditing.

#### 10.3.4 Comparison

| Criterion | Power BI report | Custom code component |
| --- | --- | --- |
| Skills required | Report author; no programming | Professional developer with TypeScript and component framework experience |
| Time to a first usable view | Days | Weeks, including security review |
| Third-party code introduced | A network visual, unless one is built in-house | One rendering library, compiled into the bundle and reviewed once |
| Control of layout and interaction | Limited to the options the visual exposes | Full: layout, colour rules, grouping, expansion and selection are all programmable |
| Colour by definition status | Depends on the visual; some do not support conditional node colour | Always available |
| Editing of definitions | Indirect, through an embedded application form | Direct, in the same application as the graph |
| Surrounding analysis | Strong: filters, coverage charts, findings tables and export are standard | Must be built in the host application |
| Practical size of one view | Constrained by the visual's data limits; suited to a filtered subject area | Constrained by the library and the browser; suited to a filtered subject area |
| Security review | Approval of the chosen visual | Review of custom code, repeated at each change |
| Maintenance | Low; report changes need no developer | Continuing; the component and its dependency require an owner |
| Portability | Tied to Power BI | Tied to Power Platform; rendering logic is reusable in any web page |

**Power BI report: advantages**

- Uses a tool that most organisations have already approved, licensed and secured.
- Requires no custom code, so there is little to review and little to maintain.
- Provides filtering, cross-highlighting, export and scheduled refresh without development.
- Presents the graph together with coverage and findings measures, which management audiences usually need more than the graph itself.

**Power BI report: disadvantages**

- Depends on a network visual that the organisation must permit. Free visuals are limited in function; the more capable visuals are commercial.
- Offers limited control. Node colouring, grouping by application and hierarchical layouts may not be available in the permitted visual.
- Is a reporting surface, not a maintenance surface. Editing requires an embedded form and a refresh, which users experience as two tools.
- Reflects data as at the last refresh, not as at the last edit, unless a direct connection is configured.

**Custom code component: advantages**

- Meets the requirement exactly: the layouts in Section 10, the three-colour rule and the control flags can all be reproduced.
- Places the graph and the maintenance forms in one application, with edits visible immediately.
- Inherits Dataverse security roles and auditing for every change to a definition.
- Contains no runtime dependency on an external supplier once built.

**Custom code component: disadvantages**

- Requires development skill that low-code teams often lack, and creates a custom asset that must be owned for its lifetime.
- Attracts a heavier security review. Code components run with the user's session and can reach platform data, so administrators are advised to review each one before import.
- Depends on an environment setting that administrators may be unwilling to enable for canvas applications.
- Provides no surrounding analysis; coverage measures and findings lists must be built separately.
- May affect application licensing, which should be confirmed before commitment.

#### 10.3.5 Recommended sequence

The two options are complementary. A Power BI report is the appropriate first delivery: it demonstrates value quickly, uses approved tooling and serves the management audience. A code component is justified once definitions are being maintained routinely and the limits of the permitted visual have become the constraint. Because both read the shared data contract, the second can be added without changing the pipeline or the first.

## 11. Governance and control framework

A model describes the estate; controls determine whether it stays described. The framework comprises preventive, detective and corrective controls.

### 11.1 Preventive controls

| Control | Mechanism on Power Platform | Effect |
| --- | --- | --- |
| Restricted schema creation | Remove the security roles that permit table and column creation from application builders in production | New structures require review |
| Write access aligned to ownership | Grant create, update and delete privileges on a table only to the role of its golden source application; grant read to others | The ownership rule is enforced by the platform |
| Separation of environments | Build in development environments; promote to production only as reviewed, managed solutions | Unreviewed change cannot reach production |
| Publisher prefix per application | Each application creates objects under its own prefix | Origin is evident from the object name |
| Design review | A new table or column requires a subject area, a business term and a duplication check against the graph | Duplicates are prevented at source |

Aligning write access to ownership is the most effective single control, because it converts a policy into a technical constraint.

### 11.2 Detective controls

- **Scheduled drift report.** Each pipeline run lists new tables, new writers and new control findings since the last approved state.
- **Control check results.** The six checks in section 6 are reported with trend, so deterioration is visible.

### 11.3 Corrective controls

- **Remediation of findings.** Each finding has a named owner and a resolution: consolidate, reassign ownership, restrict access or retire.
- **Retirement of unused data.** Tables unused across successive reports are removed on a defined schedule.

### 11.4 Containment of legacy applications

Estates built over several years usually contain applications whose builders have moved on and whose purpose is uncertain. A three-step procedure brings them under control.

1. **Identify.** The inventory lists every application outside the strategic set, with its maker, last modification, last use where recorded, and the tables it uses.
2. **Quarantine in place.** The platform's administrative quarantine blocks use of an application without deleting it. The step is reversible and inexpensive, and it reveals which applications still have users.
3. **Relocate or retire.** Applications that are claimed move, with their tables, to a segregated environment under a named owner. Applications that remain unclaimed after an agreed period are retired.

Relocation requires migrating tables and data and should follow quarantine, not precede it.

### 11.5 Accountability

Each golden source has a named accountable owner. The platform team is custodian of the tables; the owner is accountable for the meaning and quality of their content.

## 12. Verification and assurance

The model is verified once by the platform team and thereafter reviewed by exception. Verification is practical at any scale because it examines the method and a sample of its output, not every line.

### 12.1 The verification pack

| Item | What is confirmed | Extent of review |
| --- | --- | --- |
| Metamodel | The entity and relationship types describe the platform correctly | Complete |
| Inventory reconciliation | The export covered every environment and application | Counts per environment |
| Classification | Subject areas and business terms are correctly assigned | Sample of high confidence items; all others individually |
| Golden source register | One accountable owner per business term | Complete, with the accountable owners |
| Exception register | Each extraction limit and failed check is explained or accepted | Complete |

### 12.2 Sampling

High confidence relationships are verified by random sample against their recorded evidence. A clean sample supports acceptance of the population. A failed sample indicates a defect in an extraction rule; the rule is corrected and the build repeated, which corrects every affected item at once.

### 12.3 Assurance statement

The method supports the following statements and no others.

| Statement | Basis |
| --- | --- |
| Every custom table and column in the exported environments is present in the model | The inventory is taken from platform metadata |
| Every relationship can be traced to its evidence | Evidence is mandatory on each relationship |
| Every ownership breach visible in application or flow definitions is reported | The control checks run on every build |
| The model was accurate at the date of the build | Scheduled re-runs report subsequent change |

The method does not assert that use by external systems is complete, or that relationships resolved only at run time have been captured. These remain in the exception register until closed.

## 13. Tooling reference

The pipeline can be built entirely from open-source components and the platform vendor's own command-line tooling. All components run locally.

### 13.1 Pipeline components

| Stage | Component | Purpose |
| --- | --- | --- |
| Extraction | Power Platform CLI (`pac`) | Export of solutions, applications and flows |
| Extraction | `msal`, `requests` | Authentication and calls to the Dataverse Web API for metadata |
| Extraction | `zipfile`, `json`, `pyyaml` | Reading application packages and the formulas within them |
| Reconciliation | `pandas`, `openpyxl` | Loading the data dictionary and joining it to the export |
| Classification | `networkx` | Community detection on table relationships, with igraph and leidenalg for the Leiden algorithm |
| Classification | `sentence-transformers`, `scikit-learn` | Text embeddings and clustering of names and descriptions |
| Classification | `rapidfuzz` | Approximate matching of names to a reference list |
| Graph | `networkx` | In-memory graph, control checks and lineage traversal |
| Validation | `pydantic`, `pytest` | Enforcement of the metamodel and execution of control checks |
| Presentation | Cytoscape.js or `pyvis` | Interactive network views in a browser |
| Presentation | Graphviz | Static diagrams, including swimlane layouts |
| Analysis | Gephi | Whole-estate exploration from an exported graph file |

### 13.2 Optional components

| Requirement | Component | When appropriate |
| --- | --- | --- |
| Persistent, queryable graph | Neo4j or Kuzu | Large estates or multiple concurrent users |
| Formal ontology | `rdflib`, `pyshacl` | Alignment with FIBO or exchange with other tooling |
| Business-facing catalogue | OpenMetadata or DataHub | Self-service search by business users |
| Language model assistance | A locally hosted model | Proposing business terms where descriptions are weak, subject to policy |

### 13.3 Native platform capabilities

Microsoft provides no single product that derives lineage for canvas applications. Several capabilities each cover part of the requirement.

| Capability | Contribution | Limitation |
| --- | --- | --- |
| Power Platform inventory | Tenant-wide list of applications, flows, agents and connectors, available in the admin center and programmatically | Records connectors per resource, not the Dataverse tables an application uses |
| Dataverse dependency view | Lists components that depend on a table | One object at a time; does not separate reads from writes |
| Activity logging to Microsoft Purview audit | Records read and write operations at run time | Evidence of use, not of design; bulk reads are not recorded per record |
| Microsoft Purview Data Map | Catalogues Dataverse tables and columns with classifications | Data lineage is not supported for Dataverse. Purview data governance is in maintenance mode until November 2027 and accepts no new accounts |
| Power BI lineage view | Traces data from source to report | Reporting artefacts only |
| Centre of Excellence Starter Kit | Sample inventory and governance components | No longer actively maintained; its core capabilities are now part of the admin center |

Power Platform inventory is the appropriate source for the application inventory. New work should not be built on the Starter Kit or on Purview data governance, given their stated status. References are given in section 16.

### 13.4 Commercial lineage products

Commercial lineage tools are strong on databases and data pipelines and comparatively weak on low-code application logic, where the lineage in these estates resides. A product decision is better informed after a first build has established the true size and shape of the estate.

### 13.5 Library governance in restricted environments

Regulated organisations rarely allow software to be taken freely from public sources. Public package registries are commonly blocked or replaced by an internal mirror, marketplace visuals are limited to an approved list, and workstations do not permit unreviewed installation. The method is designed so that it can be run with a small, justified set of libraries, and so that each has a substitute where approval is refused.

#### 13.5.1 Why external libraries are needed

The platform and a standard Python installation cover reading files and storing results. They do not cover graph analysis, text similarity or graph drawing. Each external library fills one such gap.

| Capability | Why it is not available without a library | Library | Licence type | Substitute if not approved |
| --- | --- | --- | --- | --- |
| Reading spreadsheets and YAML source files | Standard Python reads CSV, JSON and zip archives, but not spreadsheet or YAML formats | pandas, openpyxl, pyyaml | Permissive | Request CSV exports; read canvas application packages with a restricted in-house YAML reader |
| Assembling and traversing the graph | No graph structure or traversal functions in the standard library | networkx | Permissive | In-house traversal code; feasible but slower to build and to verify |
| Structural grouping of tables | Community detection is a specialised algorithm | igraph and leidenalg | Copyleft | The Louvain routine included in networkx, at some cost in the quality guarantee described in Section 5 |
| Semantic grouping of names and descriptions | Requires a language model to convert text to vectors | sentence-transformers with a downloaded model | Permissive; the model has its own licence | Term-frequency vectors from scikit-learn, which need no model; or an embedding service already approved internally |
| Clustering and similarity | Numerical routines not in the standard library | scikit-learn | Permissive | None practical; this library is widely approved |
| Approximate name matching | The standard library routine is slow at scale | rapidfuzz | Permissive | The difflib module in the standard library |
| Validation and tests | Convenience only | pydantic, pytest | Permissive | Standard library checks and the unittest module |
| Platform interface access | Needed only when metadata is pulled through the interface | msal, requests | Permissive | Work from exported files, which requires neither |
| Drawing the graph in a browser, visual or component | Browsers have no graph layout engine | One of Cytoscape.js, D3 or vis-network | Permissive | A permitted marketplace visual; or static diagrams from Graphviz |
| Whole-estate exploration | Desktop analysis of very large graphs | Gephi | Copyleft | Omit; the filtered views remain available |

Licence types are stated as understood at the time of writing and must be confirmed against the version obtained. Copyleft licences do not usually restrict internal use, but many organisations' open-source policies require a legal review before such software is installed.

#### 13.5.2 Minimum sets

Approval can be sought in tiers, so that work begins before every library is cleared.

| Tier | Contents | What it enables |
| --- | --- | --- |
| 0 | Standard Python only | Inventory from CSV exports, extraction of reads and writes from application packages and flow definitions, the ownership matrix |
| 1 | pandas, openpyxl, pyyaml, networkx | The complete graph, the six control checks, impact traversal and export for presentation |
| 2 | scikit-learn, rapidfuzz | Automatic subject areas by structure and by term frequency, duplicate detection |
| 3 | igraph, leidenalg, sentence-transformers and a model | Higher-quality grouping; an improvement, not a prerequisite |
| Presentation | One rendering library, or one permitted visual | The interactive views of Section 10 |

Tiers 0 and 1 are sufficient to produce lineage and golden sources. The libraries most likely to be refused, those in tier 3, affect only the quality of automatic grouping.

#### 13.5.3 Controls

The following controls should be agreed with the security and architecture functions before the pipeline is installed.

1. **Inventory.** List every library with its version and licence, including the libraries each one depends on in turn, as a software bill of materials.
2. **Source.** Obtain libraries only through the organisation's internal package repository or approved mirror, never directly from a public registry.
3. **Pinning.** Fix exact versions and record file hashes, so that every run uses the reviewed code.
4. **Scanning.** Run the organisation's vulnerability scanner against the pinned set at installation and at each upgrade.
5. **No network access at run time.** The pipeline runs offline against exported files. Language models are supplied as files from an approved source. Visual and component bundles contain their libraries; none is fetched from a content delivery network. This is verified by inspecting the bundle and by a network trace during testing.
6. **No disclosure of metadata.** Table names, column names and descriptions are not sent to any external service, including hosted language-model services, unless that service is separately approved.
7. **Visuals.** Prefer certified visuals, which are tested not to access external services, or visuals published to the organisational store after review. Administrators can restrict the tenant to these.
8. **Code components.** Treat each component as custom software: review the source and the bundle before import, and repeat the review at each change.
9. **Ownership.** Name an owner for the dependency set, with responsibility for upgrades and for withdrawal of any library that loses approval.

#### 13.5.4 Elements that require no external library

Several parts of the solution rely only on the platform: the Dataverse tables that hold nodes, relationships and definitions; the model-driven forms used to maintain definitions; the Power BI semantic model, filters and standard charts; and scheduled refresh. Where approval of libraries is slow, these can be established first, with the node and relationship tables populated from a tier 0 or tier 1 run.

## 14. Implementation roadmap

Implementation proceeds in five phases. Phase 1 runs in parallel with the others, because containment of growth should not wait for the model.

| Phase | Scope | Deliverables | Exit criterion |
| --- | --- | --- | --- |
| 1. Contain | Production environments | Restricted schema creation; application inventory | No table is created without review |
| 2. Pilot | One subject area across the strategic applications that use it | Working pipeline; first views; first golden source entries | Sample verification passes |
| 3. Full build | All strategic applications | Complete graph, ownership matrix, exception register | Triage complete; core category fully classified |
| 4. Verify | The verification pack | Platform team approval | Exception register accepted |
| 5. Operate | Whole estate | Scheduled drift report; access aligned to ownership; legacy containment | Control findings trend downward |

### 14.1 Prerequisites

The sponsoring organisation should settle the following before the pilot.

- The list of strategic applications, which defines the core scope.
- A read-only export of metadata, application definitions and flow definitions for every environment.
- The register of external systems that connect to the platform, with their service accounts and permissions.
- The level at which ownership will be held: subject area or application.
- Whether audit logging is enabled, which determines whether writes can be corroborated.
- Policy on where exported metadata may be held and whether a language model may process it.

### 14.2 Effort

Effort is driven by the number of strategic applications and the size of the core category, not by the total number of tables. A reliable estimate is therefore available only after triage, which the pilot delivers.

## 15. Limitations

The method has five limitations that should be understood before adoption.

| Limitation | Effect | Mitigation |
| --- | --- | --- |
| Static analysis cannot resolve run-time behaviour | Some relationships are not detected | Exception register; corroboration from audit logs where enabled |
| Column-level writes are partly inferred | Column lineage is less certain than table lineage | Confidence levels; targeted manual review of core tables |
| External use is evidenced by permission | Actual external reads and writes may differ | Confirmation by system owners; gateway or audit logs |
| Classification depends on naming and description quality | More items require review where descriptions are poor | Reliance on structural grouping; improvement of descriptions over time |
| The model reflects a point in time | Accuracy declines as the estate changes | Preventive controls and scheduled re-runs |

None of these limitations is specific to this method. They are properties of the problem, and they are the reason the method records evidence and confidence on every relationship instead of asserting certainty.

## 16. Related work

The problem addressed here sits at the junction of three bodies of work: governance of low-code development, metadata management at scale, and open standards for lineage. No published work was found that derives data lineage from low-code application logic, which is the specific contribution of this method.

### 16.1 Governance of low-code development

| Source | Finding relevant to this paper |
| --- | --- |
| [Viljoen, Radić, Hein, Nguyen and Krcmar, *Governing Citizen Development to Address Low-Code Platform Challenges*, MIS Quarterly Executive 23(3), 2024](https://aisel.aisnet.org/misqe/vol23/iss3/6/) | From 30 interviews, identifies poor software quality, shadow IT and technical debt as the principal risks, and argues that citizen development needs governance distinct from conventional software governance, with technical experts and platform functions at its centre |
| [Basel Committee on Banking Supervision, *Progress in adopting the Principles for effective risk data aggregation and risk reporting*, November 2023](https://www.bis.org/bcbs/publ/d559.htm) | Reviews 31 global systemically important banks and concludes that significant work remains at most of them to adopt the Principles in full |

The first source supports the position in section 11 that controls must be built into the platform. The second shows that lineage and ownership of risk data remain unresolved in banking a decade after the Principles were issued.

### 16.2 Metadata management at scale

| Source | Finding relevant to this paper |
| --- | --- |
| [Halevy et al., *Goods: Organizing Google's Datasets*, SIGMOD 2016](https://research.google/pubs/goods-organizing-googles-datasets/) | Describes cataloguing billions of datasets by crawling and inferring metadata, including owners, schema and provenance, without changing how teams produce data |
| [Traag, Waltman and van Eck, *From Louvain to Leiden: guaranteeing well-connected communities*, Scientific Reports 9:5233, 2019](https://arxiv.org/abs/1810.08473) | Shows that the widely used Louvain algorithm can return badly connected or disconnected communities, and introduces the Leiden algorithm, which guarantees connected communities and runs faster |
| [Lobo et al., *Matching Table Metadata with Business Glossaries Using Large Language Models*, arXiv preprint, 2023](https://arxiv.org/abs/2309.11506) | Uses language models to match column names to glossary terms from metadata alone. The authors describe the results as preliminary |
| [Parciak et al., *Schema Matching with Large Language Models: an Experimental Study*, TaDA workshop at VLDB, 2024](https://arxiv.org/abs/2407.11852) | Finds that a general language model given only names and descriptions can bootstrap schema matching, and that quality falls when the prompt carries too little or too much context |

Goods is the closest precedent for the approach taken here: the catalogue is inferred from the estate as it stands, not declared by its builders. The Leiden result informs the choice of algorithm in section 5. The two language model studies support the design decision that automated classification proposes and a person confirms.

### 16.3 Open standards for lineage

| Source | Relevance |
| --- | --- |
| [W3C, *PROV-O: The PROV Ontology*, W3C Recommendation, 2013](https://www.w3.org/TR/prov-o/) | The established ontology for provenance. Its `prov:wasDerivedFrom` relation corresponds to the *derived from* relationship in section 4 |
| [OpenLineage, column lineage facet specification](https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet/) | An open specification for column-level lineage. It separates direct dependencies, where a value is carried or transformed, from indirect ones such as filters and joins |

### 16.4 Platform documentation and tooling

| Source | Relevance |
| --- | --- |
| [Microsoft, *Source code files for canvas apps (pa.yaml)*](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/power-apps-yaml) | Defines the current, documented source format for canvas applications, held in the `Src` folder of the application package |
| [Microsoft, *Power Platform inventory*](https://learn.microsoft.com/en-us/power-platform/admin/power-platform-inventory) | The tenant-wide inventory of applications, flows, agents and connectors, with programmatic access |
| [Microsoft, *Power Platform Center of Excellence Starter Kit overview*](https://learn.microsoft.com/en-us/power-platform/guidance/coe/overview) | States that the Starter Kit is no longer actively maintained and that its core capabilities are part of the admin center |
| [Microsoft, *Data sources supported in Microsoft Purview Data Map*](https://learn.microsoft.com/en-us/purview/data-map-data-sources) and [*Connect to and manage Microsoft Dataverse in Microsoft Purview*](https://learn.microsoft.com/en-us/purview/register-scan-dataverse) | Record that data lineage is not supported for Dataverse, and that Purview data governance is in maintenance mode |
| [Microsoft, *View Dataverse and model-driven app activity logs in Microsoft Purview*](https://learn.microsoft.com/en-us/power-platform/admin/enable-use-comprehensive-auditing) | Describes activity logging of read as well as write operations |
| [Microsoft, *Set-AppAsQuarantined*](https://learn.microsoft.com/en-us/powershell/module/microsoft.powerapps.administration.powershell/set-appasquarantined) | The administrative command that places an application in quarantine |
| [Microsoft, *Power Fx* source repository](https://github.com/microsoft/Power-Fx) | The formula language is published as open source under the MIT licence |
| [PowerDocu](https://github.com/modery/PowerDocu) | An open-source tool that generates technical documentation from application packages, including the data sources each canvas application uses |

Sections 10.3 and 13.5 additionally draw on Microsoft documentation consulted on 5 December 2026: [code components for canvas apps](https://learn.microsoft.com/power-apps/developer/component-framework/component-framework-for-canvas-apps), [Power BI visuals administration settings](https://learn.microsoft.com/fabric/admin/organizational-visuals), [certified Power BI visuals](https://learn.microsoft.com/en-us/power-bi/developer/visuals/power-bi-custom-visuals-certified), [Python visuals in Power BI](https://learn.microsoft.com/power-bi/connect-data/desktop-python-visuals) and [write-back from Power BI with Power Apps](https://learn.microsoft.com/en-us/azure/architecture/example-scenario/data/power-bi-write-back-power-apps).

Sources were consulted on 30 November 2026.

## Conclusion

Uncontrolled data growth on low-code platforms is a problem of ownership before it is a problem of documentation. A knowledge graph built from the platform's own metadata provides a complete and verifiable account of what exists, who uses it and who should own it. Lineage, the data model and the governance views follow as products of that graph. Combined with preventive controls on creation and access, the method moves an organisation from describing its data estate to governing it.
