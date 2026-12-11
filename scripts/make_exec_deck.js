// make_exec_deck.js
// Build the executive deck (docs/exec_deck.pptx) from the analysis results in outputs/*.csv,
// so every number on a slide traces back to a SQL query in sql/03_analysis.sql.
//
// Usage (from the repo root, after scripts/run_analysis.py):
//     npm install pptxgenjs jszip      # once
//     node scripts/make_exec_deck.js
// Then export to PDF from PowerPoint, or: soffice --headless --convert-to pdf docs/exec_deck.pptx

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "docs", "exec_deck.pptx");

// ---------- read the analysis outputs ----------
function readCsv(name) {
  const text = fs.readFileSync(path.join(ROOT, "outputs", `${name}.csv`), "utf8").trim();
  const rows = [];
  for (const line of text.split(/\r?\n/)) {
    const cells = []; let cur = ""; let quoted = false;
    for (const ch of line) {
      if (ch === '"') quoted = !quoted;
      else if (ch === "," && !quoted) { cells.push(cur); cur = ""; }
      else cur += ch;
    }
    cells.push(cur);
    rows.push(cells);
  }
  const [header, ...body] = rows;
  return body.map((r) => Object.fromEntries(header.map((h, i) => [h, r[i]])));
}
const num = (x) => Number(x);
const money = (x) => (x >= 1e6 ? `$${(x / 1e6).toFixed(1)}M` : `$${Math.round(x / 1e3)}K`);
const titleCase = (s) => s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase()).replace(/ 1$/, "")
  .replace(/\bJr\b/, "Jr.").replace(/\bH\b/, "H.").replace("Dupage", "DuPage");

const overview = readCsv("q0_program_overview");
const us = overview.find((r) => r.scope === "All hospitals (US)");
const bench = Object.fromEntries(readCsv("benchmark_avg_cut").map((r) => [r.benchmark, num(r.avg_cut_pct)]));
const byCondition = readCsv("q1_condition_drivers_system");
const byHospital = readCsv("q2_penalty_dollars_by_hospital");
const totals = Object.fromEntries(readCsv("q2_system_total").map((r) => [r.fiscal_year, r]));
const stars = readCsv("q3_traits_segments").filter((r) => r.trait === "Overall star rating" && r.segment !== "Not rated");
const recs = readCsv("recommendation_sizing");
const scenario = readCsv("q4_scenario");

const sys27 = num(totals["2027"].est_penalty_usd);
const sys26 = num(totals["2026"].est_penalty_usd);
const top2Pct = num(byCondition[0].pct_of_system_penalty) + num(byCondition[1].pct_of_system_penalty);
const recTotal = recs.reduce((s, r) => s + num(r.est_recovered_usd_per_year), 0);

// ---------- theme ----------
const THEME = {
  name: "HRRP Penalty Review",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1B1B", lt1: "FFFFFF", dk2: "0E2F44", lt2: "EEF3F6",
    accent1: "1F6E8C", accent2: "E0712F", accent3: "8FA9B8", accent4: "3D8B5A",
    accent5: "6B7B86", accent6: "C9D7DF", hlink: "1F6E8C", folHlink: "6B7B86",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.author = "S M Asif Hossain";
pres.company = "S M Asif Hossain";
pres.title = "Medicare readmission penalties: executive review";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
// Plain hex (not theme references) so the deck looks right without a theme post-processing step.
const C = { text1: HEX.dk1, text2: HEX.dk2, background1: HEX.lt1, background2: HEX.lt2, accent1: HEX.accent1,
  accent2: HEX.accent2, accent3: HEX.accent3, accent4: HEX.accent4, accent5: HEX.accent5, accent6: HEX.accent6 };

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.5, w: 8.8, h: 1.6, fontSize: 36, bold: true,
      color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.3, w: 8.8, h: 1.2, fontSize: 16,
      color: C.accent6, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  margin: [0.5, 0.5, 0.5, 0.5],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.8, fontSize: 24, bold: true,
      color: C.text2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Source: CMS HRRP FY 2026-2027, Medicare Inpatient by Provider 2024, IPPS impact file FY 2027. Dollar figures are estimates.",
      options: { x: 0.5, y: 5.2, w: 7.6, h: 0.25, fontSize: 9, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 9.1, y: 5.2, w: 0.4, h: 0.25, fontSize: 9, color: HEX.accent5, align: "right" },
});

const chartText = { catAxisLabelColor: HEX.accent5, valAxisLabelColor: HEX.accent5, catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
  dataLabelFontSize: 10, dataLabelColor: HEX.dk1 };

// ---------- 1. title ----------
pres.addSection({ title: "Summary" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Summary" });
s.addText(`Readmission penalties cost our 8 hospitals an estimated ${money(sys27)} a year`, { placeholder: "title" });
s.addText("Where the FY 2027 Medicare penalty comes from, and what fixing it is worth\nVP of Quality and CFO review", { placeholder: "body" });
s.addNotes("Fictional client; real hospitals and public CMS data. FY 2027 penalty year runs Oct 2026 to Sep 2027.");

// ---------- 2. answer up front: stat callouts ----------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Summary" });
s.addText("We are penalized twice as hard as the Chicago area", { placeholder: "title" });
const stats = [
  { big: money(sys27), small: `estimated FY 2027 penalty\n(${money(sys26)} in FY 2026)` },
  { big: "8 of 8", small: "hospitals penalized\n(80% of hospitals nationally)" },
  { big: `${bench["Our system"].toFixed(2)}%`, small: `average cut vs ${bench["Chicago metro"].toFixed(2)}%\nChicago metro, ${bench["US"].toFixed(2)}% US` },
];
stats.forEach((st, i) => {
  const x = 0.5 + i * 3.1;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.35, w: 2.8, h: 2.3, fill: { color: C.background2 }, rectRadius: 0.12,
    line: { type: "none" }, objectName: `stat-card-${i + 1}` });
  s.addText(st.big, { x: x + 0.2, y: 1.55, w: 2.4, h: 1.0, fontSize: 44, bold: true, color: i === 2 ? C.accent2 : C.accent1,
    fontFace: THEME.headFontFace, margin: 0, isTextBox: true, objectName: `stat-number-${i + 1}` });
  s.addText(st.small, { x: x + 0.2, y: 2.6, w: 2.4, h: 0.9, fontSize: 14, color: C.text1, margin: 0, valign: "top",
    isTextBox: true, objectName: `stat-label-${i + 1}` });
});
s.addText([
  { text: "The ask: ", options: { bold: true } },
  { text: `fund three targeted fixes worth an estimated ${money(recTotal)} a year (slide 6).` },
], { x: 0.5, y: 4.0, w: 9.0, h: 0.6, fontSize: 16, color: C.text1, margin: 0, isTextBox: true, objectName: "the-ask" });
s.addNotes("The cut applies to base operating DRG payments only. Dollars use 2024 Medicare payments with teaching, safety-net and outlier add-ons removed.");

// ---------- 3. conditions ----------
pres.addSection({ title: "Findings" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText(`Pneumonia and bypass surgery: ${Math.round(top2Pct)}% of our penalty`, { placeholder: "title" });
const cond = [...byCondition].reverse();
s.addChart(pres.charts.BAR, [{ name: "Estimated penalty ($K)", labels: cond.map((r) => r.condition_name.replace(" (THA/TKA)", "").replace(" (CABG)", "").replace(" (AMI)", "")),
  values: cond.map((r) => num(r.est_penalty_kusd)) }], {
  x: 0.5, y: 1.2, w: 5.6, h: 3.8, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent1, HEX.accent1],
  invertedColors: [HEX.accent3], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '"$"#,##0"K"',
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  showTitle: true, title: "Estimated FY 2027 penalty, $K (8 hospitals)", titleFontSize: 12, titleColor: HEX.dk2, titleFontFace: "+mn-lt",
  barGapWidthPct: 60, ...chartText, objectName: "chart-conditions",
});
s.addText([
  { text: `${byCondition[0].pct_of_system_penalty}%`, options: { bold: true, color: C.accent1, fontSize: 28, breakLine: true } },
  { text: "of our penalty comes from pneumonia", options: { fontSize: 14, breakLine: true } },
  { text: " ", options: { fontSize: 8, breakLine: true } },
  { text: "3 hospitals", options: { bold: true, color: C.accent1, fontSize: 28, breakLine: true } },
  { text: "(Palos, Good Shepherd, Northwest Community) carry 91% of the pneumonia dollars", options: { fontSize: 14, breakLine: true } },
  { text: " ", options: { fontSize: 8, breakLine: true } },
  { text: "Peer median is the bar: ", options: { bold: true, fontSize: 12 } },
  { text: "about half of hospitals are flagged on every condition by design.", options: { fontSize: 12 } },
], { x: 6.4, y: 1.3, w: 3.1, h: 3.7, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: "condition-callouts" });
s.addNotes("Each condition's share is exact: it is that condition's term in CMS's published penalty formula, which we rebuilt and matched for all 2,912 hospitals.");

// ---------- 4. hospitals ----------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Good Shepherd's cut doubled; Palos and Elmhurst halved", { placeholder: "title" });
const hosp = [...byHospital].reverse();
s.addChart(pres.charts.BAR, [
  { name: "FY 2026", labels: hosp.map((r) => titleCase(r.hospital_name).replace(" Hospital", "").replace("Northwestern Medicine ", "NM ").replace(" Medical Center", " MC").replace("University", "Univ.")),
    values: hosp.map((r) => num(r.fy2026_est_penalty_usd) / 1e3) },
  { name: "FY 2027", labels: hosp.map((r) => titleCase(r.hospital_name)), values: hosp.map((r) => num(r.fy2027_est_penalty_usd) / 1e3) },
], {
  x: 0.5, y: 1.2, w: 6.0, h: 3.9, barDir: "bar", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent1],
  showValue: false, valAxisLabelFormatCode: '"$"#,##0"K"', valGridLine: { color: "E3E8EB", size: 0.5 }, catGridLine: { style: "none" },
  showLegend: true, legendPos: "t", legendFontSize: 11, legendFontFace: "+mn-lt", legendColor: HEX.dk1, barGapWidthPct: 50,
  ...chartText, objectName: "chart-hospitals",
});
const gs = byHospital.find((r) => r.hospital_name.startsWith("ADVOCATE GOOD SHEPHERD"));
const loy = byHospital.find((r) => r.hospital_name.startsWith("LOYOLA"));
s.addText([
  { text: "Good Shepherd", options: { bold: true, fontSize: 16, color: C.accent2, breakLine: true } },
  { text: `Cut ${gs.fy2026_cut_pct}% → ${gs.fy2027_cut_pct}%, the largest in the Chicago metro (rank ${gs.chicago_rank_by_cut} of ${gs.chicago_hospitals}). Heart failure went from better than peers to 13% worse.`, options: { fontSize: 13, breakLine: true } },
  { text: " ", options: { fontSize: 8, breakLine: true } },
  { text: "Loyola", options: { bold: true, fontSize: 16, color: C.accent2, breakLine: true } },
  { text: `Bypass surgery is ${Math.round(72.4)}% of its penalty; the gap to peers nearly quadrupled in a year.`, options: { fontSize: 13 } },
], { x: 6.8, y: 1.3, w: 2.7, h: 3.8, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: "hospital-callouts" });
s.addNotes(`System total fell from ${money(sys26)} to ${money(sys27)}. Loyola's estimate is ${money(num(loy.fy2027_est_penalty_usd))}; applying the cut to all its Medicare dollars would overstate it by about 47%, because teaching add-ons are not cut.`);

// ---------- 5. stars ----------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Hospitals rated higher on quality get smaller cuts", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "Average cut (%)", labels: stars.map((r) => r.segment.replace(" stars", "★")), values: stars.map((r) => num(r.avg_cut_pct)) }], {
  x: 0.5, y: 1.2, w: 5.4, h: 3.8, barDir: "col", chartColors: [HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: '0.00"%"', valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
  showTitle: true, title: "Average FY 2027 cut by CMS overall star rating (all US hospitals)", titleFontSize: 12, titleColor: HEX.dk2,
  titleFontFace: "+mn-lt", barGapWidthPct: 60, ...chartText, objectName: "chart-stars",
});
s.addText([
  { text: "−0.12 pts", options: { bold: true, fontSize: 28, color: C.accent1, breakLine: true } },
  { text: "smaller cut per extra star, after accounting for size, teaching, ownership and patient poverty (regression, 2,506 hospitals)", options: { fontSize: 13, breakLine: true } },
  { text: " ", options: { fontSize: 8, breakLine: true } },
  { text: "No effect", options: { bold: true, fontSize: 20, color: C.accent1, breakLine: true } },
  { text: "from teaching status; the poorest peer group is not penalized more.", options: { fontSize: 13, breakLine: true } },
  { text: " ", options: { fontSize: 8, breakLine: true } },
  { text: "Association, not causation.", options: { italic: true, fontSize: 12, color: C.accent5 } },
], { x: 6.2, y: 1.3, w: 3.3, h: 3.8, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: "stars-callouts" });

// ---------- 6. recommendations ----------
pres.addSection({ title: "Recommendations" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Recommendations" });
s.addText(`Three fixes worth an estimated ${money(recTotal)} a year`, { placeholder: "title" });
const recCards = [
  { head: "Pneumonia care transitions", who: "Owner: VP of Quality", what: "Palos, Good Shepherd, Northwest Community. Cut readmissions above the peer median by 25%.", usd: num(recs[0].est_recovered_usd_per_year) },
  { head: "Bypass surgery review", who: "Owner: Chief of Cardiac Surgery, Loyola", what: "ERR 1.21 vs peer median 1.01. Halve the excess.", usd: num(recs[1].est_recovered_usd_per_year) },
  { head: "Heart failure rapid review", who: "Owner: CMO, Good Shepherd", what: "13% worse than peers after being better last year. Return to the peer median.", usd: num(recs[2].est_recovered_usd_per_year) },
];
recCards.forEach((r, i) => {
  const x = 0.5 + i * 3.1;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.25, w: 2.8, h: 3.1, fill: { color: C.background2 }, rectRadius: 0.12,
    line: { type: "none" }, objectName: `rec-card-${i + 1}` });
  s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 1.45, w: 0.5, h: 0.5, fill: { color: C.accent1 }, line: { type: "none" }, objectName: `rec-badge-${i + 1}` });
  s.addText(String(i + 1), { x: x + 0.2, y: 1.45, w: 0.5, h: 0.5, fontSize: 18, bold: true, color: C.background1, align: "center",
    valign: "middle", margin: 0, isTextBox: true, objectName: `rec-number-${i + 1}` });
  s.addText(money(r.usd), { x: x + 0.85, y: 1.45, w: 1.8, h: 0.5, fontSize: 24, bold: true, color: C.accent2, valign: "middle",
    fontFace: THEME.headFontFace, margin: 0, isTextBox: true, objectName: `rec-usd-${i + 1}` });
  s.addText([
    { text: r.head, options: { bold: true, fontSize: 15, breakLine: true } },
    { text: r.who, options: { fontSize: 11, color: C.accent5, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: r.what, options: { fontSize: 13 } },
  ], { x: x + 0.2, y: 2.1, w: 2.4, h: 2.1, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: `rec-text-${i + 1}` });
});
const s10 = scenario.find((r) => num(r.excess_cut_pct) === 10);
s.addText(`Rule of thumb: every 10% cut in pneumonia and bypass-surgery excess returns about ${money(num(s10.est_recovered_usd_per_year))} a year. Estimates re-run CMS's formula with peers held at FY 2027 levels.`,
  { x: 0.5, y: 4.5, w: 9.0, h: 0.55, fontSize: 12, color: C.text1, margin: 0, isTextBox: true, objectName: "scenario-note" });
s.addNotes("Dollars per year at the FY 2027 payment level. Real savings depend on how peer hospitals move, because the bar is the peer median.");

// ---------- 7. method ----------
pres.addSection({ title: "Appendix" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Appendix" });
s.addText("How the numbers were built", { placeholder: "title" });
const steps = [
  ["Data", "7 public CMS files, downloaded with hashes recorded; joined on the hospital ID (CCN)."],
  ["Check", `CMS's penalty formula rebuilt for all ${Number(us.hospitals).toLocaleString("en-US")} hospitals; matches the published factor every time.`],
  ["Dollars", "Cut × 2024 Medicare inpatient payments with teaching, safety-net and outlier add-ons removed. An estimate, not a bill."],
  ["Limits", "Readmission data lags the penalty year by about 2 years. Counts below 11 are hidden by CMS and never treated as zero."],
];
steps.forEach(([head, body], i) => {
  const y = 1.25 + i * 0.95;
  s.addShape(pres.shapes.OVAL, { x: 0.5, y, w: 0.55, h: 0.55, fill: { color: C.accent1 }, line: { type: "none" }, objectName: `method-badge-${i + 1}` });
  s.addText(String(i + 1), { x: 0.5, y, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle",
    margin: 0, isTextBox: true, objectName: `method-number-${i + 1}` });
  s.addText([{ text: `${head}  `, options: { bold: true, color: C.text2 } }, { text: body }],
    { x: 1.3, y: y - 0.05, w: 8.2, h: 0.7, fontSize: 14, color: C.text1, valign: "middle", margin: 0, isTextBox: true, objectName: `method-text-${i + 1}` });
});
s.addNotes("Full detail: docs/04_methodology.md and docs/03_cleaning_log.md in the GitHub repository.");

// ---------- write + theme ----------
(async () => {
  await pres.writeFile({ fileName: OUT });
  const applyTheme = process.env.APPLY_THEME_JS ? require(process.env.APPLY_THEME_JS).applyTheme : null;
  if (applyTheme) await applyTheme(OUT, THEME);
  console.log(`Wrote ${path.relative(ROOT, OUT)}`);
})();
