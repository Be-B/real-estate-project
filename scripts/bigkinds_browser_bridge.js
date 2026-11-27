function installBigKindsExportBridge() {
  // Keep the official button's authentication, query and confirmation handling.
  // Only adapt delivery of that button's XLSX response; credentials stay here.
  if (!window.__originalHousingDownload) {
    window.__originalHousingDownload = $.fileDownload;
  }
  $.fileDownload = function (url, options) {
    if (new URL(url, location.href).pathname !== "/api/news/download.do") {
      return window.__originalHousingDownload.apply(this, arguments);
    }
    const deferred = $.Deferred();
    window.__housingExport = { status: "running" };
    fetch(url, {
      method: options.type || "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" },
      body: new URLSearchParams({ jsonSearchParam: JSON.stringify(options.jsonData) }),
    }).then(async response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const sourceFilename = (response.headers.get("content-disposition") || "")
        .match(/filename=([^;]+)/)?.[1]?.replaceAll('"', "");
      const sourceBytes = new Uint8Array(await response.arrayBuffer());
      const sourceDigest = new Uint8Array(await crypto.subtle.digest("SHA-256", sourceBytes));
      const sourceSha256 = [...sourceDigest].map(value => value.toString(16).padStart(2, "0")).join("");
      let projected, projectionError;
      try {
        projected = window.__housingProjectExport?.(sourceBytes);
      } catch (error) {
        projectionError = String(error);
      }
      const bytes = projected?.bytes || sourceBytes;
      const filename = projected ? sourceFilename.replace(/\.xlsx$/, ".csv") : sourceFilename;
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
      const sha256 = [...digest].map(value => value.toString(16).padStart(2, "0")).join("");
      let binary = "";
      for (let offset = 0; offset < bytes.length; offset += 32768) {
        binary += String.fromCharCode(...bytes.subarray(offset, offset + 32768));
      }
      window.__housingExport = {
        status: "complete", filename, bytes: bytes.length, sha256,
        source_filename: sourceFilename, source_bytes: sourceBytes.length,
        source_sha256: sourceSha256, projected_rows: projected?.rows,
        projection_parser: projected?.parser, projection_error: projectionError,
        base64: btoa(binary),
      };
      options.successCallback?.(url);
      deferred.resolve();
    }).catch(error => {
      window.__housingExport = { status: "failed", message: String(error) };
      options.failCallback?.("file transfer failed", url);
      deferred.reject();
    });
    return deferred.promise();
  };
  return { installed: true };
}
