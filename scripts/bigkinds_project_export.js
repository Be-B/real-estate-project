function installBigKindsProjection() {
  // The official site already supplies SheetJS. Keep only approved source fields;
  // do not transfer article bodies, author names or entity lists to the project.
  window.__housingProjectExport = function (bytes) {
    const book = XLSX.read(bytes, {
      type: "array", cellFormula: false, cellStyles: false, cellText: false,
    });
    const sheet = book.Sheets[book.SheetNames[0]];
    const range = XLSX.utils.decode_range(sheet["!ref"]);
    const headers = ["뉴스 식별자", "일자", "언론사", "제목", "분석제외 여부"];
    const columns = {};
    const normalize = value => String(value || "").replace(/\s+/g, "");
    for (let c = range.s.c; c <= range.e.c; c++) {
      const cell = sheet[XLSX.utils.encode_cell({ r: range.s.r, c })];
      columns[normalize(cell?.v)] = c;
    }
    const selected = headers.map(header => {
      const column = columns[normalize(header)];
      if (column === undefined) throw Error("Missing export column: " + header);
      return column;
    });
    const quote = value => '"' + String(value ?? "").replace(/"/g, '""') + '"';
    const lines = [headers.map(quote).join(",")];
    for (let r = range.s.r + 1; r <= range.e.r; r++) {
      lines.push(selected.map(c => quote(sheet[XLSX.utils.encode_cell({ r, c })]?.v)).join(","));
    }
    return {
      bytes: new TextEncoder().encode("\uFEFF" + lines.join("\n") + "\n"),
      rows: range.e.r - range.s.r,
      parser: "official-page SheetJS " + XLSX.version,
    };
  };
  return { installed: true };
}
