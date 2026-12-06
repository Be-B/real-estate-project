// Codex functions.exec orchestration; authenticated official UI only. Never accept a clipped 20,000-row export.
async function collectBatch(limit, pageId = 3, queueKey = "bigkinds_queue") {
 const parse=r=>{const t=(r.content||[]).filter(c=>c.type==="text").map(c=>c.text).join("\n");const m=t.match(/```json\n([\s\S]*?)\n```/);if(!m)throw Error(t.slice(0,300));return JSON.parse(m[1]);};
 const iso=s=>s.slice(0,4)+"-"+s.slice(4,6)+"-"+s.slice(6,8);
 let queue=load(queueKey)||[], done=[];
 for(let task=0;task<limit&&queue.length;task++){
  const {start,end}=queue[0], began=Date.now();
  const pending=parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"() => ({start:document.getElementById('search-begin-date')?.value,end:document.getElementById('search-end-date')?.value,count:document.querySelector('.total-news-cnt')?.textContent.trim(),status:window.__housingExport?.status,name:window.__housingExport?.source_filename||window.__housingExport?.filename})",waitForStableDom:false}));
  const resuming=pending.start===iso(start)&&pending.end===iso(end)&&(pending.status==='running'||(pending.status==='complete'&&pending.name==='NewsResult_'+start+'-'+end+'.xlsx'));
  let count=resuming?Number(pending.count.replaceAll(',','')):0;
  if(!resuming){
  const values={"total-search-key":"서울 AND (아파트 OR 주택) AND (집값 OR 가격 OR 매매 OR 전세)","search-begin-date":iso(start),"search-end-date":iso(end)};
  parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"() => {for(const[id,value]of Object.entries("+JSON.stringify(values)+")){const e=document.getElementById(id);e.value=value;e.dispatchEvent(new Event('change',{bubbles:true}));}document.querySelector('.news-search-btn').click();return{submitted:true};}"}));
  for(let i=0;i<60;i++){
   await new Promise(r=>setTimeout(r,1000));
   const state=parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"() => ({active:$.active,count:document.querySelector('.total-news-cnt')?.textContent.trim(),range:[...document.querySelectorAll('.start-date-key')].some(e=>e.textContent.trim()==='"+iso(start)+"')&&[...document.querySelectorAll('.end-date-key')].some(e=>e.textContent.trim()==='"+iso(end)+"')})"}));
   if(state.active===0&&state.range){count=Number(state.count.replaceAll(",",""));break;}
  }
  if(count>=20000){
   const first=new Date(iso(start)+"T00:00:00Z"),last=new Date(iso(end)+"T00:00:00Z");
   const stamp=d=>d.toISOString().slice(0,10).replaceAll("-","");
   let pieces=[];
   if(first.getUTCFullYear()===last.getUTCFullYear()&&first.getUTCMonth()!==last.getUTCMonth()){
    for(let month=first.getUTCMonth();month<=last.getUTCMonth();month++){
     const left=new Date(Date.UTC(first.getUTCFullYear(),month,1)),right=new Date(Date.UTC(first.getUTCFullYear(),month+1,0));
     pieces.push({start:stamp(left<first?first:left),end:stamp(right>last?last:right)});
    }
   }else{
    if(first.getTime()===last.getTime())throw Error("single day exceeds client export limit");
    const days=Math.round((last-first)/86400000),middle=new Date(first.getTime()+Math.floor(days/2)*86400000);
    pieces=[{start,end:stamp(middle)},{start:stamp(new Date(middle.getTime()+86400000)),end}];
   }
   queue.splice(0,1,...pieces);store(queueKey,queue);
   notify({split:{start,end,reportedRows:count,parts:pieces.length},remaining:queue.length});
   task--;continue;
  }
  if(!(count>0))throw Error("invalid query count "+count);
  parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:load("bigkinds_projection_source")}));
  parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:load("bigkinds_bridge_source")}));
  const opened=parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"async () => {const link=document.getElementById('analytics-preview-tab');for(let i=0;i<3&&!link.getClientRects().length;i++){document.getElementById('collapse-step-3').click();await new Promise(r=>setTimeout(r,600));}if(!link.getClientRects().length)return{opened:false};link.click();for(let i=0;i<40&&!document.querySelector('.news-download-btn').getClientRects().length;i++)await new Promise(r=>setTimeout(r,250));window.__housingExport={status:'awaiting_button'};return{opened:!!document.querySelector('.news-download-btn').getClientRects().length};}"}));
  if(!opened.opened)throw Error("export panel did not open");
  await tools.mcp__chrome_devtools__wait_for({pageId,text:["엑셀 다운로드"],visible:true,timeout:20000});
  const snapshot=await tools.mcp__chrome_devtools__take_snapshot({pageId});
  const textSnapshot=(snapshot.content||[]).filter(c=>c.type==="text").map(c=>c.text).join("\n");
  const uid=textSnapshot.match(/uid=(\S+) button "엑셀 다운로드"/)?.[1];
  if(!uid)throw Error("download button unavailable");
  await tools.mcp__chrome_devtools__click({pageId,uid});
  }
  let meta;
  for(let i=0;i<900;i++){
   await new Promise(r=>setTimeout(r,1000));
   meta=parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"() => ({status:window.__housingExport?.status,bytes:window.__housingExport?.bytes,length:window.__housingExport?.base64?.length,filename:window.__housingExport?.filename,sha256:window.__housingExport?.sha256,source_filename:window.__housingExport?.source_filename,source_sha256:window.__housingExport?.source_sha256,source_bytes:window.__housingExport?.source_bytes,projected_rows:window.__housingExport?.projected_rows,message:window.__housingExport?.message})"}));
   if(meta.status==="complete")break;
   if(meta.status==="failed"||meta.status==="awaiting_button")throw Error("export failed "+JSON.stringify(meta));
   if(i%30===29)notify({collecting:start,rows:count,seconds:Math.round((Date.now()-began)/1000)});
  }
  const originalName="NewsResult_"+start+"-"+end+".xlsx";
  if(meta.status!=="complete"||(meta.source_filename||meta.filename)!==originalName||![".xlsx",".csv"].some(ext=>meta.filename===originalName.replace(".xlsx",ext)))throw Error("export filename/status mismatch "+JSON.stringify(meta));
  if(meta.projected_rows!==undefined&&meta.projected_rows!==count)throw Error("projected row count mismatch");
  const name=meta.filename;
  const receiver=await tools.exec_command({cmd:"stty -echo -icanon\nexec uv run python -u scripts/receive_browser_export.py "+name+" "+meta.bytes,tty:true,yield_time_ms:1000,max_output_tokens:500});
  if(!receiver.session_id)throw Error(receiver.output);
  for(let offset=0;offset<meta.length;offset+=1000000){
   const chunk=parse(await tools.mcp__chrome_devtools__evaluate_script({pageId,function:"() => ({chunk:window.__housingExport.base64.slice("+offset+","+(offset+1000000)+")})"}));
   const sent=await tools.write_stdin({session_id:receiver.session_id,chars:chunk.chunk+"\n",yield_time_ms:0,max_output_tokens:100});
   if(sent.exit_code!==undefined)throw Error("receiver exited "+sent.output);
  }
  let saved=await tools.write_stdin({session_id:receiver.session_id,chars:"END\n",yield_time_ms:1000,max_output_tokens:1000});
  while(saved.session_id)saved=await tools.write_stdin({session_id:receiver.session_id,chars:"",yield_time_ms:1000,max_output_tokens:1000});
  if(saved.exit_code!==0)throw Error(saved.output);
  const fingerprint=JSON.parse(saved.output.trim());
  if(fingerprint.sha256!==meta.sha256)throw Error("browser/local digest mismatch");
  let verified=await tools.exec_command({cmd:"uv run python scripts/bigkinds_inventory.py --adopt "+start+" "+end+" "+count+(meta.source_sha256?" --source-sha "+meta.source_sha256+" --source-bytes "+meta.source_bytes:""),yield_time_ms:1000,max_output_tokens:1000});
  while(verified.session_id)verified=await tools.write_stdin({session_id:verified.session_id,chars:"",yield_time_ms:1000,max_output_tokens:1000});
  if(verified.exit_code!==0)throw Error(verified.output);
  const entry={start,end,rows:count,bytes:meta.bytes,seconds:Math.round((Date.now()-began)/1000)};
  queue.shift();store(queueKey,queue);done.push(entry);notify({pageId,verified:entry,remaining:queue.length});
 }
 return {done,remaining:queue.length};
}

