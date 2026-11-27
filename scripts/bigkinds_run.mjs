// Codex functions.exec orchestration, not a Node CLI. Queues are disjoint by page.
async function collectAll() {
  const parse = result => {
    const output = result.content.filter(item => item.type === 'text').map(item => item.text).join('\n');
    const match = output.match(/```json\n([\s\S]*?)\n```/);
    if (!match) throw Error(output.slice(0, 300));
    return JSON.parse(match[1]);
  };
  const collect = eval('(' + load('bigkinds_collector_source') + ')');
  let authLock = Promise.resolve();
  const relogin = pageId => {
    const job = authLock.then(async () => {
      try { await tools.mcp__chrome_devtools__handle_dialog({pageId, action: 'accept'}); } catch {}
      await tools.mcp__chrome_devtools__navigate_page({pageId, type: 'url', url: 'https://www.bigkinds.or.kr/v2/news/index.do'});
      let state = parse(await tools.mcp__chrome_devtools__evaluate_script({pageId, function: '() => ({auth: authManager.checkAuth()})'}));
      if (state.auth) return;
      const snapshot = await tools.mcp__chrome_devtools__take_snapshot({pageId});
      const output = snapshot.content.filter(item => item.type === 'text').map(item => item.text).join('\n');
      const uid = output.match(/uid=(\S+) button "네이버 계정으로 로그인"/)?.[1];
      if (!uid) throw Error('Naver login button unavailable');
      await tools.mcp__chrome_devtools__click({pageId, uid});
      for (let i = 0; i < 20; i++) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        state = parse(await tools.mcp__chrome_devtools__evaluate_script({pageId, function: "() => ({auth:location.hostname==='www.bigkinds.or.kr'&&typeof authManager!=='undefined'&&authManager.checkAuth()})"}));
        if (state.auth) {
          await tools.mcp__chrome_devtools__navigate_page({pageId, type: 'url', url: 'https://www.bigkinds.or.kr/v2/news/index.do'});
          notify({pageId, reauthenticated: true});
          return;
        }
      }
      throw Error('Naver existing session unavailable');
    });
    authLock = job.catch(() => {});
    return job;
  };
  return await Promise.allSettled([3, 4, 5].map(async pageId => {
    const queueKey = 'bigkinds_queue_' + pageId;
    let retries = 0;
    while (load(queueKey)?.length) {
      try {
        await collect(1, pageId, queueKey);
        retries = 0;
      } catch (error) {
        notify({pageId, collectionError: String(error).slice(0, 500)});
        if (retries < 2 && /403|awaiting_button|dialog is open|invalid query count 0/.test(String(error))) {
          retries++;
          await relogin(pageId);
        } else throw error;
      }
    }
    return {pageId, complete: true};
  }));
}
