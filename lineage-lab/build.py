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
import math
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
# Matching across the two applications (tables first, then columns)
# ---------------------------------------------------------------------------
# Thresholds were chosen by looking at real output and sampling it (see HOW_IT_WORKS.md).
TABLE_MATCH_MIN = 0.40   # table pair counts as "matched" from this score
AUTO_MIN = 0.73          # column pair is linked automatically from this combined score, if the two tables share columns ...
AUTO_NAME = 0.65         # ... and its name similarity is at least this
AUTO_GAP = 0.15          # ... if it is within this margin of the best for its Application A term, and the best for its B term
SUGGEST_MIN = 0.55       # below this a pair is discarded
SUGGEST_CAP = 300        # most suggested matches listed
DESC_ONLY_MIN = 0.60     # weak names are only considered inside a matched table pair, with at least this description score
W_NAME, W_DESC, W_TABLE, TYPE_PENALTY, KEY_PENALTY = 0.50, 0.25, 0.25, 0.30, 0.10

SYN2 = dict(SYNONYMS)
SYN2.update({
    "acc": "account", "accnt": "account", "pct": "percent", "dob": "birth date", "addr": "address",
    "tenure": "term", "duration": "term", "party": "customer", "applicant": "customer",
    "principal": "loan amount", "office": "branch", "staff": "employee", "officer": "employee",
    "charge": "fee", "instalment": "installment", "ext": "external", "tel": "phone", "mail": "email",
    "identifier": "id", "cnt": "count", "bal": "balance", "birthdate": "birth date",
})
FILLER = {"of", "the", "a", "an", "for", "and", "to", "in", "on", "at", "with", "or", "enum", "derived", "cv"}
DESC_STOP = FILLER | {"is", "are", "was", "be", "as", "this", "that", "which", "it", "its", "from", "by", "unique",
                      "entity", "instance", "record", "field", "used", "use", "information", "related", "specific",
                      "when", "where", "if", "not", "no", "yes", "can", "will", "has", "have", "been", "than",
                      "id", "identifier", "name", "all", "any", "each", "other", "also", "such", "into", "one"}
TABLE_FILLER = {"financial", "commercial", "business", "common", "detail", "mapping"}
WEAK = {"total", "min", "max", "base", "first", "last", "start", "end", "from", "to", "is", "has", "allow", "default", "new"}
GENERIC = {"id", "name", "description", "code", "type", "status", "number", "date", "value", "amount", "key", "count"}


def singular(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("sses"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def tokens2(name):
    """Richer normalisation used for scoring: singular words, abbreviations and synonyms expanded, filler dropped."""
    out = []
    for w in split_words(name):
        for part in COMPOUNDS.get(w, w).split():
            for x in SYN2.get(singular(part), singular(part)).split():
                if x not in FILLER and not x.isdigit() and (not out or out[-1] != x):
                    out.append(x)
    return out


def type_family(t):
    t = (t or "").lower()
    if t.startswith(("date", "time")):
        return "date"
    if t.startswith(("bool", "bit", "tinyint(1)")):
        return "flag"
    if t.startswith(("int", "bigint", "smallint", "tinyint", "mediumint", "decimal", "numeric", "double", "float",
                     "currency", "number")):
        return "number"
    if t.startswith(("string", "varchar", "char", "text", "longtext", "mediumtext", "name", "clob")):
        return "text"
    if t in ("entityid", "guid", "uuid"):
        return "id"
    if t.startswith("listlookup"):
        return "choice"
    return ""


_BAD = {("date", "number"), ("date", "flag"), ("date", "text"), ("date", "choice"), ("date", "id"),
        ("flag", "text"), ("flag", "number"), ("flag", "id"), ("number", "text")}


def types_compatible(fa, fb):
    if not fa or not fb:
        return None
    return (fa, fb) not in _BAD and (fb, fa) not in _BAD


_sim_cache = {}


def name_sim(ta, tb):
    """Similarity of two token lists, ignoring word order: the larger of word overlap and spelling ratio."""
    if not ta or not tb:
        return 0.0
    ka, kb = " ".join(sorted(ta)), " ".join(sorted(tb))
    key = (ka, kb) if ka <= kb else (kb, ka)
    if key not in _sim_cache:
        sa, sb = set(ta), set(tb)
        jac = len(sa & sb) / len(sa | sb)
        if sa == sb and list(ta) != list(tb):  # same words in another order ("id type" / "type id") is only a near match
            jac = 0.8
        _sim_cache[key] = max(jac, difflib.SequenceMatcher(None, ka, kb).ratio() if sa != sb else 0.0)
    return _sim_cache[key]


def prepare(elements):
    """Add scoring fields to every element and build the IDF table from Application A's descriptions."""
    tt = {}
    for e in elements:
        k = (e["app"], e["table"])
        if k not in tt:
            tt[k] = set(tokens2(e["table"])) - TABLE_FILLER
        e["t2"] = tokens2(e["column"])
        stripped = [w for w in e["t2"] if w not in tt[k]]
        e["s2"] = stripped or e["t2"]
        e["fam"] = type_family(e["data_type"])
        e["ttok"] = sorted(tt[k])
        e["thead"] = ([w for w in tokens2(e["table"]) if w not in TABLE_FILLER] or [""])[-1]
    df, docs = Counter(), {}
    for e in elements:
        if e["app"] != "A":
            continue
        tf = Counter()
        for weight, text in ((3, e["display"]), (1, e["description"])):
            for w in re.split(r"[^a-z0-9]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text).lower()):
                if not w:
                    continue
                w = singular(w)
                for x in SYN2.get(w, w).split():
                    if x not in DESC_STOP:
                        tf[x] += weight
        docs[id(e)] = tf
        df.update(tf.keys())
    n = len(docs)
    idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
    for e in elements:
        if e["app"] == "A":
            vec = {w: c * idf[w] for w, c in docs[id(e)].items()}
            e["dvec"], e["dnorm"] = vec, math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return tt, idf


def desc_sim(eb, ea, idf):
    """TF-IDF cosine between B's column-name words and A's display name plus description."""
    tb = Counter(w for w in eb["t2"] if w not in DESC_STOP)
    if not tb:  # a bare "id" or "name": fall back to the words of its table
        tb = Counter(w for w in eb["ttok"] if w not in DESC_STOP)
    if not tb or not ea["dvec"]:
        return 0.0
    vb = {w: c * idf.get(w, 0.0) for w, c in tb.items()}
    nb = math.sqrt(sum(v * v for v in vb.values()))
    if nb == 0:
        return 0.0
    return sum(v * ea["dvec"].get(w, 0.0) for w, v in vb.items()) / (nb * ea["dnorm"])


def match_tables(elements, tt):
    """Pair each Application A table with Application B tables of the same concept."""
    cols = defaultdict(set)
    concept = {}
    for e in elements:
        k = (e["app"], e["table"])
        concept[k] = e["table_concept"]
        w = " ".join(sorted(e["s2"]))
        if e["concept"] != "Platform" and e["s2"] != ["id"]:
            cols[k].add(w)
    head = {k: ([w for w in tokens2(k[1]) if w not in TABLE_FILLER] or [""])[-1] for k in concept}
    out = []
    for ka in sorted(k for k in concept if k[0] == "A"):
        for kb in sorted(k for k in concept if k[0] == "B"):
            if concept[ka] != concept[kb] or concept[ka] == "Platform":
                continue
            sa, sb = tt[ka], tt[kb]
            name = 0.0
            if sa and sb:  # shared words (relative to the shorter name) plus "same last word" (the head noun)
                name = 0.6 * len(sa & sb) / len(sa) + (0.4 if head[ka] == head[kb] else 0.0)
            ca, cb = cols[ka], cols[kb]
            hit = 0
            for x in ca:
                if x in cb or any(name_sim(x.split(), y.split()) >= 0.85 for y in cb):
                    hit += 1
            share = hit / min(len(ca), len(cb)) if ca and cb else 0.0
            score = 0.5 * name + 0.5 * share
            matched = (name >= 0.99 or score >= TABLE_MATCH_MIN) and not (hit == 0 and name < 0.99)
            matched = matched or (name >= 0.6 and hit >= 2) or hit >= 5
            if not matched:
                continue
            score = max(score, TABLE_MATCH_MIN)
            out.append(dict(a=ka[1], b=kb[1], concept=concept[ka], name=round(name, 3), cols=round(share, 3),
                            hits=hit, score=round(score, 3)))
    out.sort(key=lambda r: (-r["score"], r["a"], r["b"]))
    return out


def type_note(fa, fb):
    ok = types_compatible(fa, fb)
    return "unknown" if ok is None else ("agree" if ok else "differ")


def score_columns(elements, terms_by_id, tmatch, idf):
    """Best combined score for every (Application A term, Application B term) pair in the same concept."""
    tscore = {(r["a"], r["b"]): r["score"] for r in tmatch if r["score"] >= TABLE_MATCH_MIN}
    tshare = {(r["a"], r["b"]): r["cols"] for r in tmatch}
    side = defaultdict(lambda: ([], []))
    for e in elements:
        t = terms_by_id[e["term_id"]]
        if e["concept"] == "Platform" or t["apps"] != [e["app"]]:
            continue
        if e["app"] == "A" and e["t2"][-1:] == ["base"]:  # "...Base": a currency-converted copy of another column
            continue
        side[e["concept"]][0 if e["app"] == "A" else 1].append(e)
    pairs = {}
    for c, (la, lb) in side.items():
        for ea in la:
            for eb in lb:
                if (ea["s2"] == ["id"] or eb["s2"] == ["id"]) and ea["s2"] != eb["s2"] and ea["thead"] != eb["thead"]:
                    continue  # a bare "id" only matches another "id", or an id of the same kind of table
                name = name_sim(ea["s2"], eb["s2"])
                ctx = tscore.get((ea["table"], eb["table"]), 0.0)
                if ctx == 0 and not (set(ea["s2"]) & set(eb["s2"]) - GENERIC - WEAK) and set(ea["s2"]) != set(eb["s2"]):
                    continue  # outside a matched table pair, sharing only a bare word such as "date" or "type" is no evidence
                if name < 0.5 and ctx == 0:
                    continue
                desc = min(1.0, desc_sim(eb, ea, idf))
                if name < 0.5 and desc < DESC_ONLY_MIN:  # a weak name needs strong description support inside a matched table pair
                    continue
                ok = types_compatible(ea["fam"], eb["fam"])
                keys = "agree" if ea["is_key"] == eb["is_key"] else "differ"
                comb = (W_NAME * name + W_DESC * desc + W_TABLE * ctx - (TYPE_PENALTY if ok is False else 0.0)
                        - (KEY_PENALTY if keys == "differ" else 0.0))
                if comb < SUGGEST_MIN:
                    continue
                k = (ea["term_id"], eb["term_id"])
                if k not in pairs or comb > pairs[k]["comb"]:
                    pairs[k] = dict(ta=k[0], tb=k[1], concept=c, comb=comb, name=name, desc=desc, ctx=ctx,
                                    types=type_note(ea["fam"], eb["fam"]), keys=keys,
                                    tcols=tshare.get((ea["table"], eb["table"]), 0.0), ea=ea, eb=eb)
    return pairs


def band_pairs(pairs):
    """Split scored pairs into auto-linked, suggested and discarded."""
    best_a, best_b = defaultdict(list), defaultdict(list)
    for p in pairs.values():
        best_a[p["ta"]].append(p)
        best_b[p["tb"]].append(p)
    for lst in list(best_a.values()) + list(best_b.values()):
        lst.sort(key=lambda p: (-p["comb"], p["ta"], p["tb"]))

    def clear_winner(p, lst):
        return lst[0] is p and (len(lst) == 1 or p["comb"] - lst[1]["comb"] >= AUTO_GAP)
    auto, rest = [], []
    for p in sorted(pairs.values(), key=lambda p: (-p["comb"], p["ta"], p["tb"])):
        only_id = p["ea"]["s2"] == ["id"] or p["eb"]["s2"] == ["id"]
        if (p["comb"] >= AUTO_MIN and p["name"] >= AUTO_NAME and p["types"] != "differ" and p["keys"] == "agree" and p["ctx"] > 0 and p["tcols"] > 0
                and not (only_id and p["ea"]["thead"] != p["eb"]["thead"])
                and p["comb"] >= best_a[p["ta"]][0]["comb"] - AUTO_GAP and best_b[p["tb"]][0]["comb"] <= p["comb"]):
            auto.append(p)
        else:
            rest.append(p)
    return auto, rest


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
    # a bare generic name ("id", "name", "value" ...) seen in one application only is kept per table,
    # so linking one table's "id" never drags every other table's "id" along
    regroup = defaultdict(list)
    for k, v in groups.items():
        if k[0] != "Platform" and len({e["app"] for e in v}) == 1 and set(k[1].split()) <= GENERIC:
            for e in v:
                regroup[(k[0], "%s (%s)" % (k[1], e["table"]), "")].append(e)
        else:
            regroup[k] = v
    groups = regroup
    link = {}  # key -> (method, confidence); only exact matches are made here
    apps_of = {k: {e["app"] for e in v} for k, v in groups.items()}
    for k, a in apps_of.items():
        if k[0] != "Platform":
            link[k] = ("exact", "high") if a == {"A", "B"} else ("none", "")
    merged = {}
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
    tt, idf = prepare(elements)
    tmatch = match_tables(elements, tt)
    with open(ROOT / "table_matches.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["app_a_table", "app_b_table", "concept", "name_score", "column_overlap", "shared_columns", "score"])
        for r in tmatch:
            w.writerow([r["a"], r["b"], r["concept"], "%.3f" % r["name"], "%.3f" % r["cols"], r["hits"], "%.3f" % r["score"]])
    pairs = score_columns(elements, tbase, tmatch, idf)
    auto, rest = band_pairs(pairs)

    def make(p, method):
        ta_, tb_ = tbase[p["ta"]], tbase[p["tb"]]
        ctx = ("same table pair (%s / %s)" % (p["ea"]["table"], p["eb"]["table"])) if p["ctx"] > 0 else "tables not matched"
        return dict(match_id=match_id(p["concept"], ta_["term"], tb_["term"]), concept=p["concept"],
                    term_a=ta_["term"], term_b=tb_["term"], ta=p["ta"], tb=p["tb"], score=round(p["comb"], 3),
                    method=method, name=round(p["name"], 3), desc=round(p["desc"], 3), table=round(p["ctx"], 3),
                    types=p["types"],
                    why="%s; name %.2f; description %.2f; types %s; keys %s; best pair %s.%s ~ %s.%s" % (
                        ctx, p["name"], p["desc"], p["types"], p["keys"], p["ea"]["table"], p["ea"]["column"],
                        p["eb"]["table"], p["eb"]["column"]))
    cands = [make(p, "auto") for p in auto]
    n_a, n_b = Counter(), Counter()
    sug = []
    for p in rest:  # best first; at most 3 suggestions per A term and 2 per B term
        if n_a[p["ta"]] < 3 and n_b[p["tb"]] < 2:
            n_a[p["ta"]] += 1
            n_b[p["tb"]] += 1
            sug.append(make(p, "suggested"))
    cands += sug
    for m in matches:
        m.update(name=1.0, desc=0.0, table=0.0, types="agree",
                 why="same normalised name in the same concept")
    known = {m["match_id"] for m in matches} | {m["match_id"] for m in cands}
    drec = lambda m: decisions.get(m["match_id"], ("", ""))[0]
    live = [m for m in cands if drec(m) != "rejected"]  # rejected: never suggested or linked again
    chosen = [m for m in live if m["method"] == "auto"]
    sl = [m for m in live if m["method"] == "suggested"]
    chosen += sl[:SUGGEST_CAP] + [m for m in sl[SUGGEST_CAP:] if drec(m) == "confirmed"]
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
        w.writerow(["match_id", "concept", "term_a", "term_b", "example_a", "example_b", "score", "method", "decision", "why"])
        for m in matches:
            w.writerow([m["match_id"], m["concept"], m["term_a"], m["term_b"], m["example_a"], m["example_b"],
                        "%.3f" % m["score"], m["method"], m["decision"], m["why"]])

    # --- apply decisions: confirmed suggestions join two terms; rejected exact matches split one ---
    parent, split = {}, set()

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def is_linked(m):
        return m["decision"] == "confirmed" or (m["method"] == "auto" and m["decision"] != "rejected")
    for m in matches:
        if m["method"] in ("suggested", "auto"):
            if is_linked(m):
                parent[find(m["tb"])] = find(m["ta"])
        elif m["decision"] == "rejected":
            split.add(m["ta"])
    confirmed_roots = {find(m["ta"]) for m in matches if m["method"] != "exact" and m["decision"] == "confirmed"}
    auto_roots = {find(m["ta"]) for m in matches if m["method"] == "auto" and is_linked(m)}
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
            if root in confirmed_roots:
                method, conf = "confirmed by reviewer", "high"
            elif root in auto_roots:
                method, conf = "auto-linked", "high"
            else:
                method, conf = b["method"], b["confidence"]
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
                  linked_terms=linked, exact=cnt["exact"], auto=cnt["auto-linked"],
                  confirmed=cnt["confirmed by reviewer"], per_app=per_app)
    data = dict(
        meta=dict(generated=datetime.date.today().isoformat(), counts=counts, mock_basis=MOCK_BASIS, carried=carried),
        matches=[dict(id=m["match_id"], concept=m["concept"], term_a=m["term_a"], term_b=m["term_b"], ta=m["ta"],
                      tb=m["tb"], ex_a=m["example_a"], ex_b=m["example_b"], score=m["score"], method=m["method"],
                      decision=m["decision"], on=m["decided_on"], why=m["why"], name=m["name"], desc=m["desc"],
                      table=m["table"], types=m["types"]) for m in matches],
        table_matches=[r for r in tmatch if r["score"] >= TABLE_MATCH_MIN],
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
    print("terms found in both applications: %d (exact %d, auto-linked %d, confirmed by reviewer %d)"
          % (linked, cnt["exact"], cnt["auto-linked"], cnt["confirmed by reviewer"]))
    n_ex = sum(1 for m in matches if m["method"] == "exact")
    n_au = sum(1 for m in matches if m["method"] == "auto")
    n_su = sum(1 for m in matches if m["method"] == "suggested")
    n_c = sum(1 for m in matches if m["decision"] == "confirmed")
    n_r = sum(1 for m in matches if m["decision"] == "rejected")
    print("matches listed: exact %d, auto-linked %d, suggested %d | confirmed %d, rejected %d, waiting %d | rejected and dropped %d"
          % (n_ex, n_au, n_su, n_c, n_r, len(matches) - n_c - n_r, len(carried)))
    for a in APPS:
        p = per_app[a["id"]]
        print("definition status %s: Defined %d, Inadequate %d, Missing %d"
              % (a["short"], p["Defined"], p["Inadequate"], p["Missing"]))
    print("elements per concept:", dict(Counter(e["concept"] for e in elements)))


if __name__ == "__main__":
    main()
