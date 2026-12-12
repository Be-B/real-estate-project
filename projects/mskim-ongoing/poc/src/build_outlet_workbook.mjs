/**
 * Rebuild from poc/out/outlet_scorecard/*.csv, from any working directory:
 *   node poc/src/build_outlet_workbook.mjs
 * Optional: --input DIR --output FILE --preview-dir DIR
 * Uses the Codex spreadsheet runtime. CODEX_SPREADSHEET_DEPS may point to
 * another copy of its dependencies directory; SPREADSHEET_SKILL_DIR may point
 * to the spreadsheet skill containing container_tools/set_default_font.py.
 */
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";

const { values: options } = parseArgs({ options: {
  input: { type: "string" }, output: { type: "string" }, "preview-dir": { type: "string" },
} });
const poc = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const input = path.resolve(options.input ?? path.join(poc, "out/outlet_scorecard"));
const output = path.resolve(options.output ?? path.join(poc, "report/매체별_부동산전망_검증표.xlsx"));
const deps = process.env.CODEX_SPREADSHEET_DEPS ??
  path.join(os.homedir(), ".cache/codex-runtimes/codex-primary-runtime/dependencies");
const work = await fs.mkdtemp(path.join(os.tmpdir(), "outlet-workbook-"));
const HEADER = 8;
const FIRST = HEADER + 1;
const FONT = "Helvetica Neue";
const NAVY = "#233B50";
const SLATE = "#336B87";
const sections = [
  { key: "outlet_scores", name: "매체별 요약", title: "매체별 부동산 전망 검증", table: "OutletScores" },
  { key: "calls", name: "연간 전망", title: "연간 전망과 실제 가격 방향", table: "AnnualCalls" },
  { key: "short_calls", source: "calls", name: "분기와 반기 전망", title: "분기와 반기 전망의 실제 가격 방향", table: "ShortCalls" },
  { key: "speaker_scores", name: "발언자별 요약", title: "발언자와 조사 주체별 전망 검증", table: "SpeakerScores" },
  { key: "review", name: "검토 기록", title: "후보 자료 검토 기록", table: "ReviewRecords" },
  { key: "coverage", name: "수집 범위", title: "수집 자료와 검토 범위", table: "CoverageRecords" },
  { key: "matched", name: "동일 조건 비교", title: "조건이 일치하는 전망 비교", table: "MatchedTargets" },
];
const firstColumns = {
  outlet_scores: ["매체·채널", "평가 기간", "전망 유형", "채점 건수", "적중", "오답", "적중률(%)",
    "항상 상승 적중률(%)", "기준 대비 차이(%p)", "시장 기간 수", "자료 유형", "실제 지표"],
  speaker_scores: ["발언자·조사 주체", "매체·채널", "평가 기간", "전망 유형", "채점 건수", "적중",
    "오답", "적중률(%)", "항상 상승 적중률(%)", "기준 대비 차이(%p)", "시장 기간 수", "자료 유형", "실제 지표"],
  calls: ["매체·채널", "공개일", "목표 기간", "예측 방향", "실제 방향", "판정", "실제 변동률(%)",
    "실제 지표", "발언자·조사 주체", "자료 유형", "평가 기간", "전망 유형"],
  review: ["매체·채널", "공개일", "판정 상태", "판정 근거", "제목 또는 대상", "발언자·조사 주체",
    "예측 표현", "기한", "원문 위치", "원문 URL"],
  coverage: ["매체·채널", "자료 유형", "기존 보관 문서 수", "원문 검토 문서 수", "방향 채점 건수", "해석"],
  matched: ["공개월", "목표 기간", "출처 관계", "매체·채널 (영상)", "판정 (영상)", "매체·채널 (뉴스)",
    "판정 (뉴스)", "실제 지표", "실제 방향"],
};

function letter(index) {
  let result = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    result = String.fromCharCode(65 + (n - 1) % 26) + result;
  }
  return result;
}

function textWidth(value) {
  return Math.max(0, ...String(value ?? "").split(/\r?\n/).map(line =>
    [...line].reduce((sum, ch) => sum + (/[^\x00-\xff]/.test(ch) ? 13.6 : 7.3), 0)));
}

async function findSkill() {
  if (process.env.SPREADSHEET_SKILL_DIR) return process.env.SPREADSHEET_SKILL_DIR;
  const base = path.join(os.homedir(), ".codex/plugins/cache/openai-primary-runtime/spreadsheets");
  const dirs = (await fs.readdir(base)).sort((a, b) => b.localeCompare(a, "en", { numeric: true }));
  for (const dir of dirs) {
    const candidate = path.join(base, dir, "skills/spreadsheets");
    try { await fs.access(path.join(candidate, "container_tools/set_default_font.py")); return candidate; }
    catch (err) { if (err.code !== "ENOENT") throw err; }
  }
  throw Error("Set SPREADSHEET_SKILL_DIR to the installed spreadsheet skill directory.");
}

async function readSource(Workbook, spec) {
  const key = spec.source ?? spec.key;
  const content = (await fs.readFile(path.join(input, key + ".csv"), "utf8")).replace(/^\uFEFF/, "");
  const source = await Workbook.fromCSV(content, { sheetName: "Source" });
  const [headers, ...rows] = source.worksheets.getFirst().getUsedRange(true).values;
  if (headers.some(h => !h) || new Set(headers).size !== headers.length) {
    throw Error(spec.key + " has a missing or duplicate header.");
  }
  const order = firstColumns[key];
  const ordered = [...order, ...headers.filter(h => !order.includes(h))];
  const indices = ordered.map(h => {
    if (!headers.includes(h)) throw Error(key + ": missing " + h);
    return headers.indexOf(h);
  });
  const period = headers.indexOf("평가 기간");
  const selected = key === "calls" ? rows.filter(row => (row[period] === "연간") === (spec.key === "calls")) : rows;
  return { ...spec, headers: ordered, rows: selected.map(row => indices.map(j => row[j])) };
}

function columnWidth(header, values) {
  const cap = header.startsWith("매체·채널") ? 210 :
    header.startsWith("발언자·조사 주체") ? 305 : /URL|링크/.test(header) ? 330 : 455;
  return Math.min(cap, Math.max(84, textWidth(header) + 44, ...values.map(v => textWidth(v) + 21)));
}

function buildSheet(spec) {
  const { sheet, headers, rows } = spec;
  const end = Math.max(FIRST, HEADER + rows.length);
  const last = letter(headers.length);
  const range = address => sheet.getRange(address);
  const font = { name: FONT, size: 10, color: NAVY };
  sheet.showGridLines = false;
  sheet.tabColor = spec.key.endsWith("scores") ? NAVY : SLATE;
  range("A1:A1").format.columnWidth = 2.83203125;
  range("B2:" + last + end).format.font = font;
  range("B2:" + last + end).format.verticalAlignment = "center";
  range("B2").values = [[spec.title]];
  range("B2").format.font = { ...font, size: 14, bold: true };
  range("B2:" + last + "2").format.borders = { bottom: { style: "thin", color: "#ADC2D0" } };
  range("B2").format.rowHeight = 26;
  range("B3").values = [[spec.name]];
  range("B3").format.font = { ...font, color: SLATE, bold: true };
  spec.notes.forEach((note, i) => {
    const cell = range("B" + (5 + i));
    cell.values = [[note]];
    cell.format.font = { ...font, italic: true };
    cell.format.rowHeight = 17;
  });
  range("B7").format.rowHeight = 6;
  const typed = rows.map(row => row.map((v, i) => typedValue(headers[i], v)));
  range("B" + HEADER + ":" + last + HEADER).values = [headers];
  if (rows.length) range("B" + FIRST + ":" + last + end).values = typed;
  const table = sheet.tables.add("B" + HEADER + ":" + last + end, true, spec.table);
  table.showFilterButton = true;
  table.style = "TableStyleLight1";
  table.showBandedRows = false;
  range("B" + HEADER + ":" + last + HEADER).format = {
    fill: NAVY, font: { ...font, bold: true, color: "#FFFFFF" }, horizontalAlignment: "center",
    verticalAlignment: "center", borders: { insideVertical: { style: "thin", color: "#FFFFFF" } },
  };
  range("B" + HEADER).format.rowHeight = 22;
  const widths = [];
  spec.links = [];
  for (const [j, header] of headers.entries()) {
    const col = letter(j + 1);
    const values = rows.map(row => row[j]);
    const width = columnWidth(header, values);
    widths.push(width);
    range(col + HEADER).format.columnWidthPx = width;
    const body = range(col + FIRST + ":" + col + end);
    body.format.wrapText = true;
    const fmt = numberFormat(header, values);
    if (fmt) {
      body.setNumberFormat(fmt);
      body.format.horizontalAlignment = "right";
    }
    if (/^(공개일|공개월|목표 기간|예측 방향|실제 방향|판정)( \(.+\))?$/.test(header)) {
      body.format.horizontalAlignment = "center";
    }
    if (/^판정( \(.+\))?$/.test(header)) {
      body.conditionalFormats.add("cellIs", { operator: "equal", formula: '"오답"',
        format: { fill: "#F9EBE5", font: { color: "#8F412B", bold: true } } });
      body.conditionalFormats.add("cellIs", { operator: "equal", formula: '"적중"',
        format: { fill: "#E8F2EF", font: { color: "#235D50", bold: true } } });
    }
    values.forEach((v, i) => {
      if (typeof v === "string" && /^https?:\/\/\S+$/i.test(v)) {
        spec.links.push({ cell: col + (i + FIRST), target: v });
        sheet.getRange(col + (i + FIRST)).format.font = { ...font, color: SLATE, underline: "single" };
      }
    });
  }
  for (const [i, row] of rows.entries()) {
    const excelRow = i + FIRST;
    const data = range("B" + excelRow + ":" + last + excelRow);
    if (i % 2) data.format.fill = "#F2F6F8";
    const lines = Math.max(1, ...row.map((v, j) =>
      String(v ?? "").split(/\r?\n/).reduce((n, s) =>
        n + Math.max(1, Math.ceil(textWidth(s) / (widths[j] - 13) * 1.08)), 0)));
    data.format.rowHeight = lines === 1 ? 14 : Math.min(409, lines * 14 + 2);
  }
  sheet.freezePanes.freezeRows(HEADER);
  sheet.freezePanes.freezeColumns(2);
}

// Excel's native URL relationships keep source text available to copy and filter.
// The export API currently has no public setter for fixed cell hyperlinks.
async function attachLinks(filename, specs, JSZip) {
  const zip = await JSZip.loadAsync(await fs.readFile(filename));
  const relns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
  const escape = str => str.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  for (const [index, spec] of specs.entries()) {
    if (!spec.links.length) continue;
    const sheetPath = "xl/worksheets/sheet" + (index + 1) + ".xml";
    const relPath = sheetPath.replace("worksheets/", "worksheets/_rels/") + ".rels";
    const sheetXML = await zip.file(sheetPath).async("string");
    const relXML = await zip.file(relPath).async("string");
    const tag = /<x:(?:printOptions|pageMargins|pageSetup|drawing|tableParts)\b/;
    if (!tag.test(sheetXML) || !relXML.includes("</Relationships>")) throw Error("Unknown sheet XML in " + spec.name);
    let links = "", relationships = "";
    spec.links.forEach(({cell, target}, i) => {
      const id = "url" + (i + 1);
      links += '<x:hyperlink ref="' + cell + '" r:id="' + id + '"/>';
      relationships += '<Relationship Id="' + id + '" Type="' + relns + '/hyperlink" TargetMode="External" Target="' + escape(target) + '"/>';
    });
    zip.file(sheetPath, sheetXML.replace(tag, m => '<x:hyperlinks xmlns:r="' + relns + '">' + links + "</x:hyperlinks>" + m));
    zip.file(relPath, relXML.replace("</Relationships>", () => relationships + "</Relationships>"));
  }
  await fs.writeFile(filename, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

function typedValue(header, value) {
  if (value == null || value === "") return null;
  const s = String(value);
  if (header === "공개일" && /^\d{4}-\d{2}-\d{2}$/.test(s)) return new Date(s + "T00:00:00Z");
  if (/^\d{4}-\d{2}$/.test(s) && /월/.test(header)) return new Date(s + "-01T00:00:00Z");
  if (/(?:건수| 수|\(%p?\)|적중$|^오답$|^실제 (?:상승|하락|보합)$)/.test(header)) {
    const n = Number(s);
    if (!Number.isFinite(n)) throw Error(header + ": invalid numeric value " + s);
    return header.endsWith("(%)") ? n / 100 : n;
  }
  return s.startsWith("=") ? "'" + s : s;
}

function numberFormat(header, values) {
  const sample = values.find(v => v != null && v !== "");
  if (sample == null) return null;
  if (header === "공개일" && /^\d{4}-\d{2}-\d{2}$/.test(sample)) return "yyyy-mm-dd";
  if (/^\d{4}-\d{2}$/.test(sample) && /월/.test(header)) return "yyyy-mm";
  if (typeof typedValue(header, sample) !== "number") return null;
  if (/년/.test(header) && !/수|건|%/.test(header)) return "0";
  if (header.endsWith("(%p)")) return '+0.0" %p";-0.0" %p";0.0" %p"';
  if (header.endsWith("(%)")) return header.includes("변동률") ? "0.00%" : "0.0%";
  return values.some(v => v && /\./.test(String(v))) ? "#,##0.00" : "#,##0";
}

const notes = {
  outlet_scores: ["매체는 전망을 게재한 곳이다. 설문 최다 응답과 개인 발언은 각각 전망 1건으로 세며, 시장 기간 수는 중복을 제외한다.",
    "적중률과 ‘항상 상승’ 적중률은 같은 채점 건수를 분모로 쓴다. 채점 0건의 비율과 차이는 비워 두었다."],
  calls: ["서울 아파트 매매에 대해 대상 연도 시작 전에 공개한 연간 전망을 채점했다.",
    "각 행의 ‘실제 지표’가 적중 여부를 결정한다. ‘다른 지표 변동률’은 보조 비교값이다."],
  short_calls: ["분기와 반기는 서울 아파트 매매가격지수(동향조사)의 기준월 대비 종료월 변동률로 채점했다.",
    "한국경제신문 2024년 상반기 설문은 원문에서 −1%부터 +1%까지를 보합으로 정했다."],
  speaker_scores: ["개인 발언과 설문 집계는 발언자 또는 조사 주체에 귀속한다. 매체는 해당 발언이나 설문을 게재한 곳이다.",
    "각 행의 적중률은 적중 건수 ÷ 채점 건수다. ‘항상 상승’은 같은 전망 표본에서 실제로 상승한 비율이다."],
  review: ["한 행은 검토한 발언 또는 문서 기록이다. 같은 문서에 여러 발언이 있으면 여러 행에 나타날 수 있다.",
    "판정 상태로 자료를 거른 뒤 근거, 기한, 원문 위치 및 링크를 확인할 수 있다."],
  coverage: ["보관 문서 수는 기존 수집 자료 기준이다. 원문 검토 문서 수에는 별도로 찾아본 자료도 포함한다.",
    "원문은 매체별 문서 식별자로 중복을 제거했다. 방향 채점 건수는 전망 단위다."],
  matched: ["공개월과 목표 기간, 지역, 가격지표가 같은 영상 전망과 뉴스 전망을 한 쌍으로 묶었다.",
    "‘출처 관계’는 같은 설문에 참여한 개인과 설문 집계의 비교인지, 서로 다른 원자료인지 나타낸다."],
};

function writeScoreFormulas(specs) {
  for (const spec of specs.filter(s => s.key.endsWith("scores"))) {
    const { headers, sheet, rows } = spec;
    const keys = ["자료 유형", "매체·채널", "평가 기간", "전망 유형", "실제 지표"];
    if (spec.key === "speaker_scores") keys.push("발언자·조사 주체");
    for (const [i, row] of rows.entries()) {
      // These are inventoried review groups without any eligible observation.
      // Keep all three CSV rate fields physically empty in the released file.
      if (row[headers.indexOf("평가 기간")] === "방향 채점 대상 없음") continue;
      const r = i + FIRST;
      const cell = h => letter(headers.indexOf(h) + 1) + r;
      const annual = row[headers.indexOf("평가 기간")] === "연간";
      const detail = specs.find(s => s.key === (annual ? "calls" : "short_calls"));
      const source = h => {
        const col = letter(detail.headers.indexOf(h) + 1);
        return "'" + detail.name + "'!$" + col + "$" + FIRST + ":$" + col + "$" + Math.max(FIRST, HEADER + detail.rows.length);
      };
      const criteria = keys.map(k => source(k) + "," + cell(k)).join(",");
      const count = (field, value) => "=COUNTIFS(" + criteria + "," + source(field) + ',"' + value + '")';
      const set = (h, f) => { sheet.getRange(cell(h)).formulas = [[f]]; };
      set("적중", count("판정", "적중"));
      set("오답", count("판정", "오답"));
      set("채점 건수", "=" + cell("적중") + "+" + cell("오답"));
      for (const direction of ["상승", "하락", "보합"]) {
        const field = "실제 " + direction;
        if (headers.includes(field)) set(field, count("실제 방향", direction));
      }
      for (const direction of ["상승", "하락"]) {
        const field = direction + " 적중";
        if (headers.includes(field)) set(field, '=COUNTIFS(' + criteria + ',' + source("판정") + ',"적중",' + source("실제 방향") + ',"' + direction + '")');
      }
      const ratio = h => '=IF(' + cell("채점 건수") + '=0,"",IFERROR(' + cell(h) + '/' + cell("채점 건수") + ',"n.a."))';
      set("적중률(%)", ratio("적중"));
      set("항상 상승 적중률(%)", ratio("실제 상승"));
      set("기준 대비 차이(%p)", '=IF(' + cell("채점 건수") + '=0,"",(' + cell("적중률(%)") + '-' + cell("항상 상승 적중률(%)") + ')*100)');
    }
  }
}

async function main() {
  await fs.symlink(path.join(deps, "node/node_modules"), path.join(work, "node_modules"), "dir");
  const requireRuntime = createRequire(path.join(work, "runtime.cjs"));
  const { Workbook, SpreadsheetFile } = await import(pathToFileURL(requireRuntime.resolve("@oai/artifact-tool")));
  const JSZip = requireRuntime("jszip");
  const wb = Workbook.create();
  const specs = [];
  for (const section of sections) {
    const spec = await readSource(Workbook, section);
    spec.sheet = wb.worksheets.add(spec.name);
    spec.notes = notes[spec.key];
    specs.push(spec);
  }
  specs.forEach(buildSheet);
  writeScoreFormulas(specs);
  wb.worksheets.setActiveWorksheet(specs[0].name);
  wb.recalculate();
  for (const spec of specs.filter(s => s.key.endsWith("scores"))) {
    if (!spec.rows.length) continue;
    const values = spec.sheet.getRangeByIndexes(HEADER, 1, spec.rows.length, spec.headers.length).values;
    for (const [i, row] of spec.rows.entries()) {
      for (const [j, field] of spec.headers.entries()) {
        const expected = typedValue(field, row[j]);
        const saved = values[i][j];
        if (typeof expected === "number" && !(typeof saved === "number" && Math.abs(expected - saved) < 1e-9)) {
          throw Error(spec.name + " " + field + " row " + (FIRST + i) + ": expected " + expected + ", calculated " + saved);
        }
        if (expected == null && saved != null && saved !== "") throw Error("Expected blank: " + spec.name + " " + field);
      }
    }
  }
  const overview = await wb.inspect({ kind: "region", sheetId: specs[0].name, range: "B8:G11",
    tableMaxRows: 4, tableMaxCols: 6, maxChars: 1200 });
  console.log(overview.ndjson);
  if (options["preview-dir"]) {
    await fs.mkdir(options["preview-dir"], { recursive: true });
    for (const spec of specs) {
      const last = letter(Math.min(7, spec.headers.length));
      const blob = await wb.render({ sheetName: spec.name, range: "A1:" + last + Math.min(HEADER + spec.rows.length, 14),
        scale: 1.2, format: "png" });
      await fs.writeFile(path.join(options["preview-dir"], spec.key + ".png"), new Uint8Array(await blob.arrayBuffer()));
    }
  }
  const tmpBook = path.join(work, "workbook.xlsx");
  await (await SpreadsheetFile.exportXlsx(wb)).save(tmpBook);
  await attachLinks(tmpBook, specs, JSZip);
  const py = path.join(deps, "python/bin/python3");
  const toolsDir = path.join(await findSkill(), "container_tools");
  const roles = specs.flatMap(s => [s.key.endsWith("scores") ? "--print-output" : "--print-input", s.name]);
  const run = (script, args) => execFileSync(py, [path.join(toolsDir, script), tmpBook, ...args], { stdio: "inherit" });
  // Put source print areas in the file first so the template's output print
  // titles have stable ordering when the saved-file style check reapplies them.
  run("set_default_font.py", ["--middle", ...specs.filter(s => !s.key.endsWith("scores")).flatMap(s => ["--print-input", s.name])]);
  run("set_default_font.py", ["--middle", ...roles]);
  const layouts = specs.flatMap(s => ["--title", s.name + "!B2:" + letter(s.headers.length) + "2",
    "--gutter", s.name + "!A"]);
  run("check_style.py", ["--middle", ...roles, ...layouts]);
  run("check_formulas.py", []);
  run("check_worksheet_order.py", []);
  await fs.mkdir(path.dirname(output), { recursive: true });
  const temporaryOutput = path.join(path.dirname(output), "." + path.basename(output) + "." + process.pid + ".tmp");
  try {
    await fs.copyFile(tmpBook, temporaryOutput);
    await fs.rename(temporaryOutput, output);
  } finally {
    await fs.rm(temporaryOutput, { force: true });
  }
  console.log(output);
}

try {
  await main();
} finally {
  await fs.rm(work, { force: true, recursive: true });
}
