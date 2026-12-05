#!/usr/bin/env python3
"""Build the lineage lab: raw dictionaries -> CSV exports, group dictionary,
mapping, flows, data.json and the two web pages.  Standard library only.
Run:  python3 -I build.py
"""
import csv
import datetime
import difflib
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"

APPS = [
    {"id": "A", "name": "Banking CRM (Microsoft Common Data Model, banking accelerator)",
     "short": "Banking CRM", "source": "Microsoft Common Data Model", "licence": "CC-BY-4.0"},
    {"id": "B", "name": "Loan Servicing (Apache Fineract)",
     "short": "Loan Servicing", "source": "Apache Fineract", "licence": "Apache-2.0"},
]
APP_NAME = {a["id"]: a["name"] for a in APPS}

# ---------------------------------------------------------------------------
# MOCK data flows: hand-written and easy to edit.  Invented for the test.
# (source app id, target app id, concept)
# ---------------------------------------------------------------------------
MOCK_BASIS = "MOCK - invented for the test"
FLOWS = [
    ("A", "B", "Customer"),
    ("A", "B", "Loan application"),
    ("A", "B", "Collateral"),
    ("A", "B", "Limit and facility"),
    ("B", "A", "Loan"),
    ("B", "A", "Repayment and transaction"),
    ("B", "A", "Charge and fee"),
]

CONCEPTS = ["Customer", "Loan", "Loan application", "Collateral", "Limit and facility",
            "Product", "Deposit account", "Repayment and transaction", "Charge and fee",
            "Organisation", "Accounting", "Reference and configuration", "Other", "Platform"]

SUGGEST_MIN, SUGGEST_MAX, SUGGEST_CAP = 0.60, 0.88, 150


def read_decisions():
    """review/decisions.csv: match_id, decision (confirmed / rejected), decided_on."""
    out = {}
    path = ROOT / "review" / "decisions.csv"
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                d = (r.get("decision") or "").strip().lower()
                d = {"confirm": "confirmed", "confirmed": "confirmed", "reject": "rejected", "rejected": "rejected"}.get(d)
                if d and (r.get("match_id") or "").strip():
                    out[r["match_id"].strip()] = (d, (r.get("decided_on") or "").strip())
    return out


# ---------------------------------------------------------------------------
# Name normalisation
# ---------------------------------------------------------------------------
PREFIXES = ("msfsi_", "msdyn_", "mshied_", "m_", "x_", "c_", "r_")
SYNONYMS = {
    "client": "customer", "contact": "customer", "borrower": "customer",
    "amt": "amount", "bal": "balance", "dt": "date", "acct": "account",
    "desc": "description", "txn": "transaction", "trans": "transaction",
    "trx": "transaction", "prod": "product", "org": "organisation",
    "organization": "organisation", "addr": "address", "num": "number",
    "no": "number", "nbr": "number", "qty": "quantity", "pct": "percent",
    "perc": "percent", "ccy": "currency", "telephone": "phone", "mobile": "phone",
}
COMPOUNDS = {
    "firstname": "first name", "lastname": "last name", "middlename": "middle name",
    "fullname": "full name", "displayname": "display name", "dateofbirth": "date of birth",
    "externalid": "external id", "emailaddress": "email address", "mobileno": "mobile number",
    "accountno": "account number", "statecode": "state code", "statuscode": "status code",
    "submittedon": "submitted on", "approvedon": "approved on", "activatedon": "activated on",
    "closedon": "closed on", "disbursedon": "disbursed on", "withdrawnon": "withdrawn on",
    "rejectedon": "rejected on", "createdon": "created on", "createdby": "created by",
    "modifiedon": "modified on", "modifiedby": "modified by", "lastmodified": "last modified",
}
PLATFORM_RE = re.compile(
    r"created|modif|owner|owning|version|timezone|utcconversion|importsequence|traversedpath|"
    r"stageid|deprecated|processid|overridden|statecode|statuscode|exchangerate|"
    r"transactioncurrency|updatedby|updatedon|submittedby|activestage|bpfduration|businessprocessflow|entityimage|organizationid")


def split_words(name):
    s = name
    for p in PREFIXES:
        if s.lower().startswith(p):
            s = s[len(p):]
            break
    s = re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", s)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    s = re.sub(r"(?<=[0-9])(?=[A-Za-z])", " ", s)
    return [w for w in re.split(r"[^A-Za-z0-9]+", s.lower()) if w]


def normalise(name):
    out = []
    for w in split_words(name):
        w = COMPOUNDS.get(w, w)
        for part in w.split():
            out.append(SYNONYMS.get(part, part))
    return " ".join(out) or name.lower()


def is_platform_column(name):
    return bool(PLATFORM_RE.search(re.sub(r"[^a-z0-9]", "", name.lower())))


# ---------------------------------------------------------------------------
# Concept rules (first match wins).  Matched on word starts of the table name.
# ---------------------------------------------------------------------------
TABLE_OVERRIDES = {  # Application A tables whose names do not say what they are
    "Account": "Customer", "Contact": "Customer", "KYC": "Customer",
    "CustomerJourney": "Customer", "Lead": "Loan application", "Opportunity": "Loan application",
    "FinancialProduct": "Product", "Syndicates": "Limit and facility",
}
RULES = [
    ("Platform", ["job", "scheduler", "hook", "command", "batch", "notification", "sms", "email",
                  "topic", "report", "audit", "datatable", "registered", "cache", "interop",
                  "external", "event", "custom", "import", "log", "error", "message"]),
    ("Accounting", ["acc", "gl", "journal", "accounting", "ledger"]),
    ("Collateral", ["collateral", "guarant"]),
    ("Loan application", ["applic", "opportun", "lead", "sales"]),
    ("Limit and facility", ["limit", "facilit", "syndicat"]),
    ("Charge and fee", ["charge", "fee", "penalt", "tax"]),
    ("Repayment and transaction", ["repay", "transact", "payment", "install", "schedul", "transfer"]),
    ("Product", ["product"]),
    ("Deposit account", ["deposit", "saving", "checking", "certificate"]),
    ("Loan", ["loan", "mortgage"]),
    ("Customer", ["client", "customer", "contact", "person", "company", "group", "kyc",
                  "onboard", "journey", "account", "address", "family", "identifier"]),
    ("Organisation", ["bank", "branch", "office", "staff", "fund", "appuser", "user"]),
    ("Reference and configuration", ["code", "config", "currency", "permission", "role", "holiday",
                                     "calendar", "rate", "working", "enum", "template", "survey"]),
]


def table_concept(table):
    if table in TABLE_OVERRIDES:
        return TABLE_OVERRIDES[table]
    words = split_words(table)
    for concept, stems in RULES:
        for st in stems:
            # short stems must match a whole word, longer ones match a word start
            if any(w == st or (len(st) > 3 and w.startswith(st)) for w in words):
                return concept
    return "Other"


# ---------------------------------------------------------------------------
# Definition status
# ---------------------------------------------------------------------------
STOP = set("the a an of for field column value this that is to and in on".split())


def definition_status(desc, *names):
    d = (desc or "").strip()
    if not d:
        return "Missing"
    if len(d) < 20:
        return "Inadequate"
    dt = {w for w in re.split(r"[^a-z0-9]+", d.lower()) if w and w not in STOP}
    for n in names:
        nt = {w for w in split_words(n) if w not in STOP} if n else set()
        if nt and dt <= nt:
            return "Inadequate"
    return "Defined"


# ---------------------------------------------------------------------------
# Parsers (data only; nothing from the raw files is ever executed)
# ---------------------------------------------------------------------------
def parse_cdm():
    rows = []
    files = sorted(p for p in (RAW / "app_a_cdm_banking").iterdir()
                   if re.fullmatch(r"[A-Za-z0-9]+\.cdm\.json", p.name))
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        for ent in doc.get("definitions", []):
            if "entityName" not in ent:
                continue
            table = ent["entityName"]
            for a in ent.get("hasAttributes", []):
                members = a["attributeGroupReference"]["members"] if "attributeGroupReference" in a else [a]
                for m in members:
                    if not isinstance(m, dict):
                        continue  # bare reference to another attribute, carries no definition
                    dtype = m.get("dataType")
                    display = m.get("displayName", "")
                    if "entity" in m:  # a link to another entity
                        ref = m["entity"].get("entityReference") if isinstance(m["entity"], dict) else m["entity"]
                        if isinstance(ref, dict):
                            ref = ref.get("entityName") or ""
                        fk = ((m.get("resolutionGuidance") or {}).get("entityByReference") or {}).get("foreignKeyAttribute") or {}
                        col = fk.get("name") or (m.get("name", "") + "Id")
                        desc = fk.get("explanation") or fk.get("description") or ""
                        rows.append(dict(table=table, column=col, data_type="entityId", description=desc,
                                         is_key="no", references_table=ref or "", display=display))
                        continue
                    if isinstance(dtype, dict):
                        dtype = dtype.get("dataTypeReference", "")
                    col = m.get("name", "")
                    rows.append(dict(table=table, column=col, data_type=dtype or "",
                                     description=(m.get("description") or "").strip(),
                                     is_key="yes" if col.lower() == (table + "Id").lower() else "no",
                                     references_table="", display=display))
    return rows


def parse_fineract():
    path = RAW / "app_b_fineract" / "0001_initial_schema.xml"
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:  # refuse entity tricks in untrusted XML
        sys.exit("unexpected DOCTYPE/ENTITY in the Fineract file")
    ns = "{http://www.liquibase.org/xml/ns/dbchangelog}"
    root = ET.fromstring(raw)
    cols, order, fks = {}, [], {}
    for ct in root.iter(ns + "createTable"):
        t = ct.get("tableName")
        if t not in cols:
            cols[t] = []
            order.append(t)
        for c in ct.findall(ns + "column"):
            con = c.find(ns + "constraints")
            pk = con is not None and con.get("primaryKey") == "true"
            cols[t].append(dict(table=t, column=c.get("name"), data_type=(c.get("type") or "").lower(),
                                description=(c.get("remarks") or "").strip(),
                                is_key="yes" if pk else "no", references_table="", display=""))
    for fk in root.iter(ns + "addForeignKeyConstraint"):
        for bc in (fk.get("baseColumnNames") or "").split(","):
            fks[(fk.get("baseTableName"), bc.strip())] = fk.get("referencedTableName")
    rows = []
    for t in order:
        for r in cols[t]:
            r["references_table"] = fks.get((t, r["column"]), "")
            rows.append(r)
    return rows


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def main():
    elements = []
    for app, rows in (("A", parse_cdm()), ("B", parse_fineract())):
        for r in rows:
            r["app"] = app
            r["table_concept"] = table_concept(r["table"])
            r["norm"] = normalise(r["column"])
            r["concept"] = "Platform" if is_platform_column(r["column"]) else r["table_concept"]
            r["status"] = definition_status(r["description"], r["column"], r["display"])
            elements.append(r)

    # --- dictionaries (raw exports) ---
    (ROOT / "dictionaries").mkdir(exist_ok=True)
    for app, fname in (("A", "app_a_dictionary.csv"), ("B", "app_b_dictionary.csv")):
        with open(ROOT / "dictionaries" / fname, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["application", "table", "column", "data_type", "description", "is_key", "references_table"])
            for r in elements:
                if r["app"] == app:
                    w.writerow([APP_NAME[app], r["table"], r["column"], r["data_type"],
                                r["description"], r["is_key"], r["references_table"]])

    # --- terms: one per (concept, normalised name); Platform terms stay per application ---
    groups = defaultdict(list)
    for e in elements:
        key = (e["concept"], e["norm"], e["app"] if e["concept"] == "Platform" else "")
        groups[key].append(e)
    # fuzzy merge: A-only key with B-only key, same concept, similarity >= 0.88, one-to-one
    link = {}  # key -> (method, confidence)
    apps_of = {k: {e["app"] for e in v} for k, v in groups.items()}
    for k, a in apps_of.items():
        if k[0] != "Platform":
            link[k] = ("exact", "high") if a == {"A", "B"} else ("none", "")
    by_c = defaultdict(lambda: ([], []))
    for k, a in apps_of.items():
        if k[0] != "Platform" and a == {"A"}:
            by_c[k[0]][0].append(k)
        elif k[0] != "Platform" and a == {"B"}:
            by_c[k[0]][1].append(k)
    merged = {}  # B key -> A key
    for c, (ka, kb) in by_c.items():
        cands = []
        for x in ka:
            for y in kb:
                sm = difflib.SequenceMatcher(None, x[1], y[1])
                if sm.real_quick_ratio() >= 0.88 and sm.quick_ratio() >= 0.88:
                    r = sm.ratio()
                    if r >= 0.88:
                        cands.append((r, x, y))
        cands.sort(key=lambda t: (-t[0], t[1], t[2]))
        usedA, usedB = set(), set()
        for r, x, y in cands:
            if x not in usedA and y not in usedB:
                usedA.add(x)
                usedB.add(y)
                merged[y] = x
                link[x] = ("fuzzy", "medium")
    term_of = {}
    final = defaultdict(list)
    for k, v in groups.items():
        fk = merged.get(k, k)
        final[fk].extend(v)
    terms = []
    for i, k in enumerate(sorted(final, key=lambda k: (CONCEPTS.index(k[0]), k[1], k[2])), 1):
        els = final[k]
        best = max((e for e in els if e["status"] == "Defined"), key=lambda e: len(e["description"]), default=None)
        if best is None:
            best = max((e for e in els if e["status"] == "Inadequate"), key=lambda e: len(e["description"]), default=None)
        tid = "T%04d" % i
        method, conf = link.get(k, ("none", ""))
        t = dict(term_id=tid, term=k[1], concept=k[0],
                 definition=best["description"] if best else "",
                 definition_status=best["status"] if best else "Missing",
                 apps=sorted({e["app"] for e in els}), method=method, confidence=conf)
        terms.append(t)
        for e in els:
            e["term_id"], e["method"], e["confidence"] = tid, method, conf

    # --- matches: exact (from the grouping above) and suggested (scored pairs) ---
    tbase = {t["term_id"]: t for t in terms}
    els_of = defaultdict(list)
    for e in elements:
        els_of[e["term_id"]].append(e)

    def examples(tid, app):
        names = sorted({"%s.%s" % (e["table"], e["column"]) for e in els_of[tid] if e["app"] == app})
        return "; ".join(names[:2]) + (" (+%d more)" % (len(names) - 2) if len(names) > 2 else "")

    def match_id(concept, a, b):
        return "M" + hashlib.sha1(("%s|%s|%s" % (concept, a, b)).encode("utf-8")).hexdigest()[:8]

    decisions = read_decisions()
    matches = []
    for t in terms:
        if t["method"] == "exact":
            matches.append(dict(match_id=match_id(t["concept"], t["term"], t["term"]), concept=t["concept"],
                                term_a=t["term"], term_b=t["term"], ta=t["term_id"], tb=t["term_id"],
                                score=1.0, method="exact"))
    side = defaultdict(lambda: ([], []))
    for t in terms:
        if t["concept"] != "Platform" and t["apps"] == ["A"]:
            side[t["concept"]][0].append(t)
        elif t["concept"] != "Platform" and t["apps"] == ["B"]:
            side[t["concept"]][1].append(t)
    cands = []
    for c, (la, lb) in side.items():
        for x in la:
            sx = set(x["term"].split())
            for y in lb:
                sy = set(y["term"].split())
                jac = len(sx & sy) / len(sx | sy)
                sm = difflib.SequenceMatcher(None, x["term"], y["term"])
                ratio = sm.ratio() if sm.real_quick_ratio() >= SUGGEST_MIN and sm.quick_ratio() >= SUGGEST_MIN else 0.0
                score = max(ratio, jac)
                if SUGGEST_MIN <= score < SUGGEST_MAX:
                    cands.append(dict(match_id=match_id(c, x["term"], y["term"]), concept=c, term_a=x["term"],
                                      term_b=y["term"], ta=x["term_id"], tb=y["term_id"],
                                      score=round(score, 3), method="suggested"))
    cands.sort(key=lambda m: (-m["score"], m["concept"], m["term_a"], m["term_b"]))
    known = {m["match_id"] for m in matches} | {m["match_id"] for m in cands}
    live = [m for m in cands if decisions.get(m["match_id"], ("", ""))[0] != "rejected"]  # rejected: never suggested again
    chosen = live[:SUGGEST_CAP] + [m for m in live[SUGGEST_CAP:] if decisions.get(m["match_id"], ("", ""))[0] == "confirmed"]
    matches += chosen
    for m in matches:
        m["example_a"], m["example_b"] = examples(m["ta"], "A"), examples(m["tb"], "B")
        m["decision"], m["decided_on"] = decisions.get(m["match_id"], ("", ""))
    listed = {m["match_id"] for m in matches}
    carried = [dict(id=i, decision=d, on=o) for i, (d, o) in sorted(decisions.items()) if i not in listed]
    stale = [i for i in decisions if i not in known]
    if stale:
        print("WARNING: %d decision(s) in review/decisions.csv match nothing in this build: %s" % (len(stale), ", ".join(stale)))
    with open(ROOT / "matches.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["match_id", "concept", "term_a", "term_b", "example_a", "example_b", "score", "method", "decision"])
        for m in matches:
            w.writerow([m["match_id"], m["concept"], m["term_a"], m["term_b"], m["example_a"], m["example_b"],
                        "%.3f" % m["score"], m["method"], m["decision"]])

    # --- apply decisions: confirmed suggestions join two terms; rejected exact matches split one ---
    parent, split = {}, set()

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for m in matches:
        if m["method"] == "suggested" and m["decision"] == "confirmed":
            parent[find(m["tb"])] = find(m["ta"])
        elif m["method"] == "exact" and m["decision"] == "rejected":
            split.add(m["ta"])
    confirmed_roots = {find(m["ta"]) for m in matches if m["method"] == "suggested" and m["decision"] == "confirmed"}
    eg = defaultdict(list)
    for e in elements:
        root = find(e["term_id"])
        eg[root + "-B" if (e["term_id"] in split and e["app"] == "B") else root].append(e)
    eff = []
    for eid, els in eg.items():
        root = eid[:-2] if eid.endswith("-B") else eid
        b = tbase[root]
        apps = sorted({e["app"] for e in els})
        if len(apps) == 2:
            method, conf = ("confirmed by reviewer", "high") if root in confirmed_roots else (b["method"], b["confidence"])
        else:
            method, conf = "none", ""
        best = max((e for e in els if e["status"] == "Defined"), key=lambda e: len(e["description"]), default=None)
        if best is None:
            best = max((e for e in els if e["status"] == "Inadequate"), key=lambda e: len(e["description"]), default=None)
        eff.append(dict(term_id=eid, term=b["term"], concept=b["concept"], definition=best["description"] if best else "",
                        definition_status=best["status"] if best else "Missing", apps=apps, method=method, confidence=conf))
        for e in els:
            e["eff_id"], e["eff_method"], e["eff_conf"] = eid, method, conf
    eff.sort(key=lambda t: (CONCEPTS.index(t["concept"]), t["term"], t["term_id"]))

    with open(ROOT / "group_dictionary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["term_id", "term", "concept", "definition", "definition_status"])
        for t in eff:
            w.writerow([t["term_id"], t["term"], t["concept"], t["definition"], t["definition_status"]])
    tname = {t["term_id"]: t for t in eff}
    with open(ROOT / "mapping.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["application", "table", "column", "term_id", "term", "concept", "method", "confidence"])
        for e in elements:
            t = tname[e["eff_id"]]
            w.writerow([APP_NAME[e["app"]], e["table"], e["column"], t["term_id"], t["term"],
                        t["concept"], e["eff_method"], e["eff_conf"]])
    with open(ROOT / "flows.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source_app", "target_app", "concept", "basis"])
        for s, t, c in FLOWS:
            w.writerow([APP_NAME[s], APP_NAME[t], c, MOCK_BASIS])

    # --- tables, data.json ---
    tables = {}
    for e in elements:
        k = (e["app"], e["table"])
        tables.setdefault(k, dict(app=e["app"], table=e["table"], concept=e["table_concept"], elements=0))
        tables[k]["elements"] += 1
    per_app = {}
    for a in APPS:
        es = [e for e in elements if e["app"] == a["id"]]
        st = Counter(e["status"] for e in es)
        per_app[a["id"]] = dict(tables=sum(1 for t in tables.values() if t["app"] == a["id"]),
                                elements=len(es), Defined=st["Defined"], Inadequate=st["Inadequate"],
                                Missing=st["Missing"])
    cnt = Counter(t["method"] for t in eff)
    linked = sum(1 for t in eff if len(t["apps"]) == 2)
    counts = dict(applications=2, tables=len(tables), elements=len(elements), terms=len(eff),
                  linked_terms=linked, exact=cnt["exact"], fuzzy=cnt["fuzzy"],
                  confirmed=cnt["confirmed by reviewer"], per_app=per_app)
    data = dict(
        meta=dict(generated=datetime.date.today().isoformat(), counts=counts, mock_basis=MOCK_BASIS, carried=carried),
        matches=[dict(id=m["match_id"], concept=m["concept"], term_a=m["term_a"], term_b=m["term_b"], ta=m["ta"],
                      tb=m["tb"], ex_a=m["example_a"], ex_b=m["example_b"], score=m["score"], method=m["method"],
                      decision=m["decision"], on=m["decided_on"]) for m in matches],
        apps=APPS, concepts=CONCEPTS, flows=[dict(source_app=s, target_app=t, concept=c, basis=MOCK_BASIS) for s, t, c in FLOWS],
        tables=sorted(tables.values(), key=lambda t: (t["app"], t["table"])),
        terms=[dict(id=t["term_id"], term=t["term"], concept=t["concept"], definition=t["definition"],
                    status=t["definition_status"], apps=t["apps"], method=t["method"],
                    confidence=t["confidence"]) for t in terms],
        elements=[dict(id="%s:%s.%s" % (e["app"], e["table"], e["column"]), app=e["app"], table=e["table"],
                       column=e["column"], type=e["data_type"], description=e["description"],
                       is_key=e["is_key"], ref=e["references_table"], status=e["status"],
                       concept=e["concept"], term=e["term_id"]) for e in elements],
    )
    (ROOT / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # --- pages ---
    tpl = (ROOT / "template.html").read_text(encoding="utf-8")
    tpl = re.sub(r"[^\x00-\x7f]", lambda m: "\\u%04x" % ord(m.group()), tpl)  # page has no charset tag
    fetch_loader = ("fetch('data.json').then(function(r){return r.json()}).then(init).catch(function(){"
                    "document.getElementById('app').textContent='Could not load data.json. "
                    "If you opened this file from disk, open lineage-standalone.html instead.'})")
    inline = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")
    (ROOT / "lineage.html").write_text(tpl.replace("/*__LOADER__*/", fetch_loader), encoding="utf-8")
    (ROOT / "lineage-standalone.html").write_text(tpl.replace("/*__LOADER__*/", "init(" + inline + ")"), encoding="utf-8")

    # --- summary ---
    print("BUILD SUMMARY")
    print("tables: %d (A %d, B %d)" % (counts["tables"], per_app["A"]["tables"], per_app["B"]["tables"]))
    print("elements: %d (A %d, B %d)" % (counts["elements"], per_app["A"]["elements"], per_app["B"]["elements"]))
    print("terms: %d" % counts["terms"])
    print("terms found in both applications: %d (exact %d, similar %d, confirmed by reviewer %d)"
          % (linked, cnt["exact"], cnt["fuzzy"], cnt["confirmed by reviewer"]))
    n_ex = sum(1 for m in matches if m["method"] == "exact")
    n_su = sum(1 for m in matches if m["method"] == "suggested")
    n_c = sum(1 for m in matches if m["decision"] == "confirmed")
    n_r = sum(1 for m in matches if m["decision"] == "rejected")
    print("matches listed: exact %d, suggested %d | confirmed %d, rejected %d, waiting %d | rejected and dropped %d"
          % (n_ex, n_su, n_c, n_r, len(matches) - n_c - n_r, len(carried)))
    for a in APPS:
        p = per_app[a["id"]]
        print("definition status %s: Defined %d, Inadequate %d, Missing %d"
              % (a["short"], p["Defined"], p["Inadequate"], p["Missing"]))
    print("elements per concept:", dict(Counter(e["concept"] for e in elements)))


if __name__ == "__main__":
    main()
