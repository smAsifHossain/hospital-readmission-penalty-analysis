"""
make_pbip.py
------------
Generate the Power BI project (PBIP) in powerbi/HRRP/ from the files already in this repo:

  * the semantic model (TMDL): the 6 star-schema tables loaded from data/processed/*.csv,
    relationships, the what-if tables, and every measure in powerbi/measures.dax;
  * the report (PBIR): the 4 pages described in powerbi/page_spec.md.

Open powerbi/HRRP/HRRP.pbip in Power BI Desktop and click Refresh. By default the data loads
from this repo's public GitHub copy of data/processed/, so no file paths need setting. To use
local files instead, change the DataFolder parameter (Transform data > Edit parameters).

Usage:
    python scripts/make_pbip.py
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PBIP_DIR = REPO_ROOT / "powerbi" / "HRRP"
MODEL_DIR = PBIP_DIR / "HRRP.SemanticModel"
REPORT_DIR = PBIP_DIR / "HRRP.Report"
DATA_URL = ("https://raw.githubusercontent.com/smAsifHossain/hospital-readmission-penalty-analysis/"
            "main/data/processed/")

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report"
V_REPORT, V_PAGE, V_VISUAL, V_PAGES, V_VERSION = "3.0.0", "2.0.0", "2.4.0", "1.0.0", "1.0.0"

# Stable IDs: the same name always gets the same GUID, so re-running the script gives a clean git diff.
NS = uuid.UUID("6f1c2a4e-3b5d-4e8f-9a1b-2c3d4e5f6a7b")
def gid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


# =====================================================================================
# Semantic model (TMDL)
# =====================================================================================

TABLES = ["dim_hospital", "dim_condition", "dim_fiscal_year", "fact_penalty", "fact_readmission",
          "fact_medicare_payments"]

INT_COLS = {"fiscal_year", "payment_year", "peer_group", "beds", "overall_star_rating", "patient_survey_star_rating",
            "sort_order", "eligible_discharges", "pdc_discharges", "pdc_readmissions", "conditions_eligible",
            "conditions_penalized", "total_discharges", "total_beneficiaries"}
TEXT_COLS = {"ccn", "hospital_name", "city", "state", "county", "hospital_type", "ownership", "ownership_group",
             "bed_size_band", "teaching_status", "urban_rural", "provider_type", "our_system_role", "condition_code",
             "condition_name", "condition_type", "fiscal_year_label", "performance_period"}
HIDDEN_COLS = {("fact_penalty", "ccn"), ("fact_readmission", "ccn"), ("fact_medicare_payments", "ccn"),
               ("fact_penalty", "fiscal_year"), ("fact_readmission", "fiscal_year"),
               ("fact_readmission", "condition_code"), ("dim_condition", "sort_order")}


def col_type(name: str) -> tuple[str, str]:
    """(TMDL dataType, Power Query type) for a column, from its name."""
    if name in TEXT_COLS:
        return "string", "type text"
    if name.startswith("is_"):
        return "boolean", "type logical"
    if name in INT_COLS:
        return "int64", "Int64.Type"
    return "double", "type number"


def col_format(name: str) -> str | None:
    if name.endswith("_usd"):
        return r"\$#,0"
    if name in {"payment_reduction_rate", "penalty_rate", "penalty_rate_uncapped", "share_of_hospital_penalty",
                "predicted_rate", "expected_rate", "base_operating_share", "dsh_patient_pct", "dual_proportion"}:
        return "0.00%"
    if name in INT_COLS:
        return "0"
    return None


def csv_header(table: str) -> list[str]:
    with (REPO_ROOT / "data" / "processed" / f"{table}.csv").open(newline="") as f:
        return next(csv.reader(f))


def m_query(table: str, cols: list[str]) -> str:
    """Power Query M that loads one CSV, turns empty cells into null (never 0), and sets types."""
    types = ", ".join(f'{{"{c}", {col_type(c)[1]}}}' for c in cols)
    names = ", ".join(f'"{c}"' for c in cols)
    return "\n".join([
        "let",
        f'    Source = Csv.Document(GetFile("{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Blanks = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, {{{names}}}),',
        f'    Typed = Table.TransformColumnTypes(Blanks, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ])


def indent(text: str, tabs: int) -> str:
    return "\n".join(("\t" * tabs + line) if line.strip() else "" for line in text.splitlines())


def tmdl_name(name: str) -> str:
    """Quote a TMDL object name when it has anything beyond letters, digits and underscores."""
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else "'" + name.replace("'", "''") + "'"


def table_tmdl(table: str) -> str:
    cols = csv_header(table)
    out = [f"table {table}", f"\tlineageTag: {gid('t/' + table)}", ""]
    for c in cols:
        dtype = col_type(c)[0]
        out += [f"\tcolumn {c}", f"\t\tdataType: {dtype}"]
        if (fmt := col_format(c)):
            out.append(f"\t\tformatString: {fmt}")
        if (table, c) in HIDDEN_COLS:
            out.append("\t\tisHidden")
        out += [f"\t\tlineageTag: {gid(f'c/{table}/{c}')}",
                f"\t\tsummarizeBy: {'none' if dtype in ('string', 'boolean') or c in INT_COLS else 'sum'}",
                f"\t\tsourceColumn: {c}", ""]
        if table == "dim_condition" and c == "condition_name":
            out.insert(-1, "\t\tsortByColumn: sort_order")
    out += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =", indent(m_query(table, cols), 4), ""]
    return "\n".join(out) + "\n"


def parse_measures() -> list[tuple[str, str]]:
    """Read (name, DAX expression) pairs from powerbi/measures.dax, skipping comments."""
    text = (REPO_ROOT / "powerbi" / "measures.dax").read_text()
    measures = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln for ln in block.splitlines() if ln.strip() and not ln.lstrip().startswith("//")]
        if not lines:
            continue
        head, rest = lines[0].split("=", 1) if "=" in lines[0] else (None, None)
        if head is None or lines[0].startswith((" ", "\t")):
            continue
        expr = "\n".join([rest.strip()] + lines[1:]).strip()
        measures.append((head.strip(), expr))
    return measures


def measure_format(name: str) -> str | None:
    if "Label" in name or "Note" in name:
        return None
    if "$" in name:
        return r"\$#,0"
    if "Star Rating" in name:
        return "0.0"
    if "ERR" in name:
        return "0.000"
    if "%" in name or "(pts)" in name:
        return "0.0%" if ("Penalized" in name or "Flagged" in name or "Recovered" in name or "by Condition" in name) else "0.00%"
    return "#,0"


def measures_tmdl(measures: list[tuple[str, str]]) -> str:
    out = ["table _Measures", f"\tlineageTag: {gid('t/_Measures')}", ""]
    for name, expr in measures:
        if name == "Excess Cut % Value":
            continue  # lives on the what-if table
        out.append(f"\tmeasure {tmdl_name(name)} =")
        out.append(indent(expr, 3))
        if (fmt := measure_format(name)):
            out.append(f"\t\tformatString: {fmt}")
        out += [f"\t\tlineageTag: {gid('m/' + name)}", ""]
    out += ["\tcolumn Placeholder", "\t\tdataType: int64", "\t\tisHidden", f"\t\tlineageTag: {gid('c/_Measures')}",
            "\t\tsummarizeBy: none", "\t\tsourceColumn: [Placeholder]", "",
            "\tpartition _Measures = calculated", "\t\tmode: import", '\t\tsource = ROW ( "Placeholder", 0 )', ""]
    return "\n".join(out) + "\n"


def whatif_tmdl() -> tuple[str, str]:
    cut = "\n".join([
        "table 'Excess Cut %'", f"\tlineageTag: {gid('t/cut')}", "",
        "\tmeasure 'Excess Cut % Value' = SELECTEDVALUE ( 'Excess Cut %'[Excess Cut %], 0.1 )",
        "\t\tformatString: 0%", f"\t\tlineageTag: {gid('m/cut')}", "",
        "\tcolumn 'Excess Cut %'", "\t\tdataType: double", "\t\tformatString: 0%", f"\t\tlineageTag: {gid('c/cut')}",
        "\t\tsummarizeBy: none", "\t\tsourceColumn: [Value]", "",
        "\t\textendedProperty ParameterMetadata =", "\t\t\t\t{", '\t\t\t\t  "version": 0', "\t\t\t\t}", "",
        "\tpartition 'Excess Cut %' = calculated", "\t\tmode: import",
        "\t\tsource = GENERATESERIES ( 0, 0.5, 0.05 )", ""]) + "\n"
    cond = "\n".join([
        "table 'Scenario Condition'", f"\tlineageTag: {gid('t/scen')}", "",
        "\tcolumn condition_name", "\t\tdataType: string", f"\t\tlineageTag: {gid('c/scen')}",
        "\t\tsummarizeBy: none", "\t\tsourceColumn: [condition_name]", "",
        "\tpartition 'Scenario Condition' = calculated", "\t\tmode: import",
        '\t\tsource = SELECTCOLUMNS ( dim_condition, "condition_name", dim_condition[condition_name] )', ""]) + "\n"
    return cut, cond


RELATIONSHIPS = [
    ("fact_penalty", "ccn", "dim_hospital", "ccn"),
    ("fact_readmission", "ccn", "dim_hospital", "ccn"),
    ("fact_medicare_payments", "ccn", "dim_hospital", "ccn"),
    ("fact_readmission", "condition_code", "dim_condition", "condition_code"),
    ("fact_penalty", "fiscal_year", "dim_fiscal_year", "fiscal_year"),
    ("fact_readmission", "fiscal_year", "dim_fiscal_year", "fiscal_year"),
]


def write_model(measures: list[tuple[str, str]]) -> None:
    d = MODEL_DIR / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    (MODEL_DIR / ".pbi").mkdir(exist_ok=True)
    (MODEL_DIR / "definition.pbism").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2))
    (MODEL_DIR / ".pbi" / "editorSettings.json").write_text(json.dumps({"version": "1.0"}, indent=2))
    (d / "database.tmdl").write_text("database HRRP\n\tcompatibilityLevel: 1600\n")
    all_tables = TABLES + ["_Measures", "Excess Cut %", "Scenario Condition"]
    (d / "model.tmdl").write_text("\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        *[f"ref table {tmdl_name(t)}" for t in all_tables], ""]))
    # DataFolder: where the CSVs live. A URL loads from GitHub; a folder path (ending in \) loads local files.
    (d / "expressions.tmdl").write_text("\n".join([
        f'expression DataFolder = "{DATA_URL}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {gid('e/folder')}", "",
        "expression GetFile =",
        "\t\t(fileName as text) as binary =>",
        '\t\t    if Text.StartsWith(DataFolder, "http") then Web.Contents(DataFolder & fileName)',
        "\t\t    else File.Contents(DataFolder & fileName)",
        f"\tlineageTag: {gid('e/getfile')}", "",
    ]))
    for t in TABLES:
        (d / "tables" / f"{t}.tmdl").write_text(table_tmdl(t))
    (d / "tables" / "_Measures.tmdl").write_text(measures_tmdl(measures))
    cut, cond = whatif_tmdl()
    (d / "tables" / "Excess Cut %.tmdl").write_text(cut)
    (d / "tables" / "Scenario Condition.tmdl").write_text(cond)
    rel = []
    for f_t, f_c, t_t, t_c in RELATIONSHIPS:
        rel += [f"relationship {gid(f'r/{f_t}/{f_c}')}", f"\tfromColumn: {f_t}.{f_c}", f"\ttoColumn: {t_t}.{t_c}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel))


# =====================================================================================
# Report (PBIR)
# =====================================================================================

BLUE, ORANGE, GREY, NAVY = "#1F6E8C", "#E0712F", "#9C9C9C", "#0E2F44"


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def raw_lit(value: str) -> dict:
    """A literal inside a FillRule (no "expr" wrapper)."""
    return {"Literal": {"Value": value}}


def text_lit(s: str) -> dict:
    return lit("'" + s.replace("'", "''") + "'")


def measure(name: str, entity: str = "_Measures") -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": name}}


def column(entity: str, name: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": name}}


# Header text shown in tables and slicers instead of the raw column name.
COLUMN_LABELS = {"hospital_name": "Hospital", "condition_name": "Condition", "county": "County", "beds": "Beds",
                 "teaching_status": "Teaching status", "bed_size_band": "Bed size",
                 "overall_star_rating": "Overall star rating", "is_our_system": "Our system",
                 "Excess Cut %": "Excess cut %"}


def projection(field: dict) -> dict:
    kind = "Measure" if "Measure" in field else "Column"
    entity = field[kind]["Expression"]["SourceRef"]["Entity"]
    prop = field[kind]["Property"]
    proj = {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if prop in COLUMN_LABELS:
        proj["displayName"] = COLUMN_LABELS[prop]
    return proj


def in_filter(name: str, entity: str, col: str, values: list[str]) -> dict:
    """A categorical filter: entity[col] IN values (values are DAX-style literals: 'text', 2027L, true)."""
    return {
        "name": name,
        "field": column(entity, col),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": col}}],
                "Values": [[{"Literal": {"Value": v}}] for v in values]}}}],
        },
    }


class Page:
    def __init__(self, key: str, title: str, filters: list[dict]):
        self.key, self.title, self.filters, self.visuals = key, title, filters, []

    def add(self, visual_type: str, x, y, w, h, roles: dict | None = None, title: str | None = None,
            objects: dict | None = None, sort: dict | None = None, filters: list[dict] | None = None,
            container: dict | None = None) -> None:
        name = re.sub(r"[^a-z0-9]", "", gid(f"v/{self.key}/{len(self.visuals)}"))[:20]
        visual = {"visualType": visual_type}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": [projection(f) for f in fields]}
                                              for r, fields in roles.items()}}
            if sort:
                visual["query"]["sortDefinition"] = {"sort": [{"field": sort, "direction": "Descending"}],
                                                     "isDefaultSort": True}
        if objects:
            visual["objects"] = objects
        vco = dict(container or {})
        if title:
            vco["title"] = [{"properties": {"show": lit("true"), "text": text_lit(title), "fontSize": lit("11D"),
                                            "fontColor": {"solid": {"color": text_lit("#33475B")}}}}]
        if vco:
            visual["visualContainerObjects"] = vco
        v = {"$schema": f"{SCHEMA}/definition/visualContainer/{V_VISUAL}/schema.json", "name": name,
             "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "width": w, "height": h,
                          "tabOrder": len(self.visuals) * 1000},
             "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)

    def textbox(self, x, y, w, h, text: str, size: str = "11pt", bold: bool = False, color: str = "#1B1B1B"):
        style = {"fontSize": size, "color": color}
        if bold:
            style["fontWeight"] = "bold"
        paragraphs = [{"textRuns": [{"value": line, "textStyle": style}]} for line in text.split("\n")]
        self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paragraphs}}]})

    def card(self, x, y, w, h, m: str, title: str):
        labels = {"fontSize": lit("24D")}
        if "$" in m:
            labels["labelPrecision"] = lit("2L")
        self.add("card", x, y, w, h, roles={"Values": [measure(m)]}, title=title,
                 objects={"labels": [{"properties": labels}],
                          "categoryLabels": [{"properties": {"show": lit("false")}}]})

    def bar(self, x, y, w, h, category: dict, values: list[dict], title: str, sort=True, kind="clusteredBarChart"):
        self.add(kind, x, y, w, h, roles={"Category": [category], "Y": values}, title=title,
                 objects={"labels": [{"properties": {"show": lit("true")}}]},
                 sort=values[0] if sort else None)

    def slicer(self, x, y, w, h, field: dict, title: str, preselect: list[str] | None = None, single=False,
               dropdown=False):
        objects = {"data": [{"properties": {"mode": text_lit("Dropdown" if dropdown else "Basic")}}],
                   "header": [{"properties": {"show": lit("false")}}]}
        if single:
            objects["selection"] = [{"properties": {"singleSelect": lit("true")}}]
        if preselect:
            entity, col = field["Column"]["Expression"]["SourceRef"]["Entity"], field["Column"]["Property"]
            objects["general"] = [{"properties": {"filter": {"filter": in_filter("x", entity, col, preselect)["filter"]}}}]
        self.add("slicer", x, y, w, h, roles={"Values": [field]}, title=title, objects=objects)


def header(p: Page, subtitle: str):
    p.textbox(20, 5, 900, 55, p.title, size="22pt", bold=True, color=NAVY)
    p.textbox(20, 52, 900, 36, subtitle, size="11pt", color="#6B7B86")


ESTIMATE_NOTE = ("Dollar figures are estimates: CMS publishes the cut %, not dollars. Base = 2024 Medicare FFS "
                 "inpatient payments with teaching, safety-net and outlier add-ons removed.")


def build_pages() -> list[Page]:
    ours = in_filter("ourSystem", "dim_hospital", "is_our_system", ["true"])
    fy27 = in_filter("fy2027", "dim_fiscal_year", "fiscal_year", ["2027L"])
    hosp, cond = column("dim_hospital", "hospital_name"), column("dim_condition", "condition_name")

    p1 = Page("summary", "Executive summary", [ours, fy27])
    header(p1, "What are readmission penalties costing our 8 hospitals? (FY 2027)")
    for i, (m, t) in enumerate([("Est Penalty $", "Estimated annual penalty"), ("Hospitals Penalized", "Hospitals penalized"),
                                ("Avg Payment Cut %", "Our average cut"),
                                ("Avg Payment Cut % - Chicago Metro", "Chicago-metro average cut"),
                                ("Est Penalty $ Change", "Change vs FY 2026")]):
        p1.card(20 + i * 250, 90, 235, 110, m, t)
    p1.bar(20, 215, 610, 450, cond, [measure("Est Penalty $ by Condition")],
           "Pneumonia and bypass surgery are two-thirds of our penalty")
    p1.bar(650, 215, 610, 450, hosp, [measure("Est Penalty $")], "Estimated penalty by hospital")
    p1.textbox(20, 675, 1240, 40, ESTIMATE_NOTE, size="9pt", color="#6B7B86")

    p2 = Page("conditions", "Condition drill-down", [ours, fy27])
    header(p2, "Where exactly do we fall short of similar hospitals?")
    p2.slicer(960, 20, 300, 60, cond, "Condition", dropdown=True)
    p2.add("pivotTable", 20, 95, 640, 330,
           roles={"Rows": [hosp], "Columns": [cond], "Values": [measure("Avg ERR Gap vs Peers")]},
           title="Gap to peer median (orange = more readmissions than similar hospitals; blank = under 25 cases)",
           objects={"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
               "Input": measure("Avg ERR Gap vs Peers"),
               "FillRule": {"linearGradient3": {
                   "min": {"color": raw_lit(f"'{BLUE}'")},
                   "mid": {"color": raw_lit("'#FFFFFF'"), "value": raw_lit("0D")},
                   "max": {"color": raw_lit(f"'{ORANGE}'")},
                   "nullColoringStrategy": {"strategy": raw_lit("'noColor'")}}}}}}}}},
               "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                            "metadata": "_Measures.Avg ERR Gap vs Peers"}}]})
    p2.bar(680, 95, 580, 330, cond, [measure("% Flagged (of Eligible)"), measure("% Flagged - US")],
           "Share of eligible hospitals flagged: our system vs US (about 50% by design)", sort=False)
    p2.add("tableEx", 20, 440, 900, 270,
           roles={"Values": [hosp, cond, measure("Weighted ERR"), measure("Est Penalty $ by Condition"),
                             measure("% of Penalty by Condition")]},
           title="Flagged conditions and their dollars",
           sort=measure("Est Penalty $ by Condition"),
           filters=[in_filter("flagged", "fact_readmission", "is_penalized", ["true"])])
    p2.card(940, 440, 320, 150, "Excess Readmissions (FY2026)", "Excess readmissions (FY 2026)")

    p3 = Page("benchmark", "Peer benchmark", [fy27])
    header(p3, "How do we compare, and what goes with low penalties?")
    for i, (m, t) in enumerate([("Avg Payment Cut % - Our System", "Our system"),
                                ("Avg Payment Cut % - Chicago Metro", "Chicago metro"),
                                ("Avg Payment Cut % - Illinois", "Illinois"), ("Avg Payment Cut % - US", "US")]):
        p3.card(20 + i * 205, 90, 195, 100, m, f"Average cut: {t}")
    p3.slicer(860, 90, 195, 70, column("dim_hospital", "bed_size_band"), "Bed size", dropdown=True)
    p3.slicer(1065, 90, 195, 70, column("dim_hospital", "teaching_status"), "Teaching status", dropdown=True)
    p3.add("scatterChart", 20, 205, 610, 300,
           roles={"Category": [hosp], "Series": [column("dim_hospital", "is_our_system")],
                  "X": [measure("Avg Overall Star Rating")], "Y": [measure("Avg Payment Cut %")]},
           title="Chicago metro: star rating vs cut (our hospitals in orange)",
           objects={"dataPoint": [
               {"properties": {"fill": {"solid": {"color": text_lit(color)}}},
                "selector": {"data": [{"scopeId": {"Comparison": {
                    "ComparisonKind": 0, "Left": column("dim_hospital", "is_our_system"),
                    "Right": {"Literal": {"Value": flag}}}}}]}}
               for flag, color in (("true", ORANGE), ("false", GREY))],
               "legend": [{"properties": {"show": lit("false")}}]},
           filters=[in_filter("chicago", "dim_hospital", "is_chicago_metro", ["true"])])
    p3.bar(650, 205, 610, 300, column("dim_hospital", "overall_star_rating"), [measure("Avg Payment Cut %")],
           "US: better-rated hospitals get smaller cuts", sort=False, kind="clusteredColumnChart")
    p3.add("tableEx", 20, 520, 1240, 190,
           roles={"Values": [hosp, column("dim_hospital", "county"), column("dim_hospital", "beds"),
                             column("dim_hospital", "teaching_status"), measure("Avg Payment Cut %"),
                             measure("Chicago Rank by Cut"), measure("Est Penalty $")]},
           title="Chicago-metro hospitals ranked by FY 2027 cut", sort=measure("Avg Payment Cut %"),
           filters=[in_filter("chicago2", "dim_hospital", "is_chicago_metro", ["true"])])

    p4 = Page("whatif", "What-if scenario", [ours])
    header(p4, "What is cutting excess readmissions worth? (FY 2027 formula re-run)")
    p4.slicer(20, 90, 280, 260, column("Excess Cut %", "Excess Cut %"), "Cut in readmissions above the peer median",
              preselect=["0.1D"], single=True)
    p4.slicer(20, 365, 280, 300, column("Scenario Condition", "condition_name"), "Conditions to improve",
              preselect=["'Pneumonia'", "'Bypass surgery (CABG)'"])
    for i, (m, t) in enumerate([("Baseline Penalty $ (Formula)", "Baseline penalty"),
                                ("Scenario Penalty $", "Scenario penalty"),
                                ("Scenario $ Recovered per Year", "Recovered per year"),
                                ("Scenario % of Penalty Recovered", "Share of penalty recovered")]):
        p4.card(320 + i * 237, 90, 225, 110, m, t)
    p4.bar(320, 215, 940, 400, hosp, [measure("Scenario $ Recovered per Year")], "Where the savings land")
    p4.textbox(320, 625, 940, 60, "Assumptions: peer medians, payment weights and the neutrality modifier stay at "
               "FY 2027 values; the dollar base is 2024 Medicare payments with add-ons removed. " + ESTIMATE_NOTE,
               size="9pt", color="#6B7B86")
    return [p1, p2, p3, p4]


def write_report() -> None:
    d = REPORT_DIR / "definition"
    d.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "definition.pbir").write_text(json.dumps({
        "$schema": f"{SCHEMA}/definitionProperties/2.0.0/schema.json", "version": "4.0",
        "datasetReference": {"byPath": {"path": "../HRRP.SemanticModel"}}}, indent=2))
    theme_dir = REPORT_DIR / "StaticResources" / "RegisteredResources"
    theme_dir.mkdir(parents=True, exist_ok=True)
    (theme_dir / "HRRP_theme.json").write_text(json.dumps({
        "name": "HRRP", "dataColors": [BLUE, GREY, ORANGE, "#3D8B5A", "#6B7B86", "#8FA9B8", "#C9D7DF", NAVY],
        "background": "#FFFFFF", "foreground": "#1B1B1B", "tableAccent": BLUE,
        "good": BLUE, "neutral": "#FFFFFF", "bad": ORANGE}, indent=2))
    (d / "report.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/definition/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {"name": "HRRP_theme.json", "type": "RegisteredResources",
                                            "reportVersionAtImport": {"visual": V_VISUAL, "page": V_PAGE, "report": V_REPORT}}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": "HRRP_theme.json", "path": "HRRP_theme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True},
    }, indent=2))
    (d / "version.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/definition/versionMetadata/{V_VERSION}/schema.json", "version": "2.0.0"}, indent=2))
    pages = build_pages()
    pages_dir = d / "pages"
    for p in pages:
        pdir = pages_dir / p.key
        (pdir / "visuals").mkdir(parents=True, exist_ok=True)
        page = {"$schema": f"{SCHEMA}/definition/page/{V_PAGE}/schema.json", "name": p.key, "displayName": p.title,
                "displayOption": "FitToPage", "height": 720, "width": 1280}
        if p.filters:
            page["filterConfig"] = {"filters": p.filters}
        (pdir / "page.json").write_text(json.dumps(page, indent=2))
        for v in p.visuals:
            vdir = pdir / "visuals" / v["name"]
            vdir.mkdir(parents=True, exist_ok=True)
            (vdir / "visual.json").write_text(json.dumps(v, indent=2))
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/definition/pagesMetadata/{V_PAGES}/schema.json",
        "pageOrder": [p.key for p in pages], "activePageName": pages[0].key}, indent=2))


def main() -> None:
    if PBIP_DIR.exists():
        shutil.rmtree(PBIP_DIR)  # always regenerate from scratch
    PBIP_DIR.mkdir(parents=True)
    (PBIP_DIR / "HRRP.pbip").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": "HRRP.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2))
    for item, kind in [(MODEL_DIR, "SemanticModel"), (REPORT_DIR, "Report")]:
        item.mkdir(parents=True, exist_ok=True)
        (item / ".platform").write_text(json.dumps({
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": "HRRP"},
            "config": {"version": "2.0", "logicalId": gid("item/" + kind)}}, indent=2))
    (PBIP_DIR / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    measures = parse_measures()
    write_model(measures)
    write_report()
    print(f"Wrote {PBIP_DIR.relative_to(REPO_ROOT)}: {len(measures)} measures, 4 pages")


if __name__ == "__main__":
    main()
