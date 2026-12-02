"use strict";
let config = {}, currentSpans = [], pendingImport = null;
const $ = id => document.getElementById(id);
function node(tag, text, cls) {const n=document.createElement(tag); if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
async function api(path, options) {const response=await fetch(path,options);const value=await response.json();if(!response.ok)throw new Error(value.error||"Request failed");return value;}
function ms(value){return value===null||value===undefined?"unknown":(Number(BigInt(value))/1e6).toFixed(2)+" ms";}
function metric(label,value){const n=node("div",undefined,"metric");n.append(node("small",label),node("strong",value));return n;}
async function refresh(){try{const q=new URLSearchParams({run:$("run").value,service:$("service").value,status:$("status").value,min_ms:$("min-ms").value});const data=await api("/api/spans?"+q);currentSpans=data.spans;$("spans").replaceChildren();$("span-count").textContent=data.spans.length+" RECORDS";for(const s of data.spans){const row=node("button",undefined,"span-row");const left=node("span");left.append(node("span",s.service+" / "+s.status,"status "+s.status),node("span",s.name,"operation"),node("span",s.run_id+" · "+s.span_id,"meta"));row.append(left,node("span",ms(s.duration_ns),"duration"));row.addEventListener("click",()=>showSpan(s,row));$("spans").append(row);}$("usage").textContent="LLM USAGE / input "+data.tokens.reported_input_tokens+" · output "+data.tokens.reported_output_tokens+" reported tokens / "+data.tokens.reported+" complete · "+data.tokens.partial+" partial · "+data.tokens.unknown+" unknown spans";renderWaterfall(data.waterfall);$("span-count").textContent=data.spans.length+" RECORDS · p50 "+ms(data.statistics.p50_ns)+" / p95 "+ms(data.statistics.p95_ns)+" · n="+data.statistics.known+" / unknown="+data.statistics.unknown;const unknown=data.spans.filter(s=>s.duration_ns===null).length;$("metrics").replaceChildren(metric("SPANS",data.spans.length),metric("FAILED",data.spans.filter(s=>s.failed).length),metric("UNKNOWN DURATION",unknown),metric("GRAPH DIAGNOSTICS",data.diagnostics.orphans.length+data.diagnostics.cycles.length));$("message").textContent=data.spans.length?"": "No spans match these filters.";}catch(e){$("message").textContent=e.message;}}
function renderWaterfall(data){const box=$("waterfall");box.replaceChildren();for(const r of data.rows){const row=node("div",undefined,"water-row");row.append(node("span",r.service+" / "+r.name,"water-label"));const track=node("div",undefined,"water-track");if(r.width_pct===null){track.append(node("span","unknown endpoints","water-unknown"));}else{const bar=node("div",undefined,"water-bar"+(r.status==="error"?" error":""));bar.style.left=r.offset_pct+"%";bar.style.width=r.width_pct+"%";bar.title=r.name+" · "+ms(r.duration_ns);track.append(bar);}row.append(track,node("span",ms(r.duration_ns),"water-duration"));box.append(row);}}
async function showSpan(s,row){try{for(const r of document.querySelectorAll(".span-row"))r.classList.remove("active");if(row)row.classList.add("active");const data=await api("/api/span?"+new URLSearchParams({run_id:s.run_id,trace_id:s.trace_id,span_id:s.span_id}));const d=$("detail");d.replaceChildren(node("p",s.name,"detail-name"),node("p",s.run_id+" / "+s.trace_id+" / "+s.span_id,"detail-meta"),node("p",data.health.status+" · "+data.health.exception_events+" exception events","detail-meta"),node("p","Self time: "+ms(data.self_time.self_ns)+" / upper bound: "+ms(data.self_time.self_upper_bound_ns)+" / unknown children: "+data.self_time.unknown_children+" / "+(data.self_time.diagnostics.join(", ")||"valid parent graph"),"detail-meta"),node("h3","Attributes"),node("pre",JSON.stringify(data.span.attributes||{},null,2)),node("h3","Event timeline"));for(const e of data.timeline){const item=node("div",undefined,"event "+(e.name==="exception"?"exception":""));item.append(node("strong",e.name),node("small",e.at_ns===null||e.at_ns===undefined?"unknown timestamp":e.at_ns+" ns"),node("pre",JSON.stringify(e.attributes||{},null,2)));d.append(item);}if(!data.timeline.length)d.append(node("p","No events reported.","empty"));}catch(e){$("message").textContent=e.message;}}
async function post(path,body){return api(path,{method:"POST",headers:{"Content-Type":"application/json","X-TraceTrellis-Token":config.token},body:JSON.stringify(body)});}
let previewGeneration = 0;

function invalidatePreview() {
    previewGeneration++;
    pendingImport = null;
    $("confirm-import").disabled = true;
    $("import-preview").textContent = "Preview this selection to confirm it.";
}

async function previewImport() {
    invalidatePreview();
    const generation = previewGeneration;
    const file = $("import-file").files[0];
    const run = $("import-run").value;
    try {
        if (!file) throw new Error("Select a JSON file first.");
        if (file.size > 8 * 1024 * 1024) throw new Error("File exceeds the 8 MiB request limit.");
        const body = {document_text: await file.text(), run_id: run};
        if (generation !== previewGeneration) return;
        const preview = await post("/api/preview", body);
        if (generation !== previewGeneration) return;
        pendingImport = {...body, digest: preview.digest};
        $("import-preview").textContent = preview.spans + " spans / " + preview.runs.join(", ");
        $("confirm-import").disabled = false;
        $("message").textContent = "Preview ready. Confirm to write this batch.";
    } catch (error) {
        if (generation === previewGeneration) $("message").textContent = error.message;
    }
}

async function commitImport(){if(!pendingImport)return;
    const generation = previewGeneration;
    const body = pendingImport;
    pendingImport = null;
    $("confirm-import").disabled = true;
    try {
        const result = await post("/api/import", body);
        if (generation === previewGeneration) $("import-preview").textContent = result.inserted+" inserted / "+result.unchanged+" unchanged";
        config=await api("/api/config");const value=$("run").value;$("run").replaceChildren(node("option","All runs"));$("run").firstChild.value="";for(const run of config.runs){const o=node("option",run);o.value=run;$("run").append(o);}$("run").value=value;for(const id of ["before","after"]){if($(id)){$(id).replaceChildren();for(const run of config.runs){const o=node("option",run);o.value=run;$(id).append(o);}}}if($("after")&&config.runs.length>1)$("after").selectedIndex=1;await refresh();}catch(e){$("message").textContent=e.message;}}
function groupTotal(group) {
    const cell = node("td");
    if (group) {
        cell.append(node("div", ms(group.total_duration_ns)),
                    node("small", group.known + " known / " + group.unknown + " unknown / " + group.count + " total"));
    } else {
        cell.textContent = "absent";
    }
    return cell;
}
async function compareRuns(){try{const data=await api("/api/compare?"+new URLSearchParams({before:$("before").value,after:$("after").value}));const table=node("table",undefined,"compare-table");const header=node("tr");for(const t of ["SERVICE / OPERATION","BASELINE TOTAL","CANDIDATE TOTAL","P95 BEFORE / AFTER · KNOWN n","DELTA"]){header.append(node("th",t));}table.append(header);for(const r of data.groups){const row=node("tr");row.append(node("td",r.service+" / "+r.name),groupTotal(r.before),groupTotal(r.after));row.append(node("td",(r.before?ms(r.before.p95_ns)+" ("+r.before.known+")":"absent")+" / "+(r.after?ms(r.after.p95_ns)+" ("+r.after.known+")":"absent")));const delta=node("td",r.duration_delta_ns===null?"unknown":ms(r.duration_delta_ns),r.duration_delta_ns>0?"positive":"negative");row.append(delta);table.append(row);}$("comparison").replaceChildren(table);}catch(e){$("message").textContent=e.message;}}
async function init(){try{config=await api("/api/config");for(const run of config.runs){for(const id of ["before","after"]){const o=node("option",run);o.value=run;$(id).append(o);}const option=node("option",run);option.value=run;$("run").append(option);}$("compare").addEventListener("click",compareRuns);if(config.runs.length>1)$("after").selectedIndex=1;$("preview").addEventListener("click",previewImport);$("confirm-import").addEventListener("click",commitImport);$("import-file").addEventListener("change",invalidatePreview);$("import-run").addEventListener("input",invalidatePreview);$("refresh").addEventListener("click",refresh);await refresh();}catch(e){$("message").textContent=e.message;}}
init();
