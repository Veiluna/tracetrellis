"use strict";
let config = {}, currentSpans = [], pendingImport = null;
const $ = id => document.getElementById(id);
function node(tag, text, cls) {const n=document.createElement(tag); if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
async function api(path, options) {const response=await fetch(path,options);const value=await response.json();if(!response.ok)throw new Error(value.error||"请求失败");return value;}
function ms(value){return value===null||value===undefined?"未知":(Number(BigInt(value))/1e6).toFixed(2)+" ms";}
function metric(label,value){const n=node("div",undefined,"metric");n.append(node("small",label),node("strong",value));return n;}
let collectionGeneration=0;
let appliedControls={run:"",service:"",status:"",min_ms:""};
async function refresh(requestedFocus){const generation=++collectionGeneration;try{const q=new URLSearchParams({run:$("run").value,service:$("service").value,status:$("status").value,min_ms:$("min-ms").value});const data=await api("/api/spans?"+q);if(generation!==collectionGeneration)return false;appliedControls=Object.fromEntries(q);
    ux.focus=requestedFocus;
    currentSpans=requestedFocus ? data.spans.filter(s=>s.run_id===requestedFocus.run && s.trace_id===requestedFocus.trace) : data.spans;$("spans").replaceChildren();$("span-count").textContent=data.spans.length+" 条记录";for(const s of data.spans){const row=node("button",undefined,"span-row");const left=node("span");left.append(node("span",s.service+" / "+s.status,"status "+s.status),node("span",s.name,"operation"),node("span",s.run_id+" · "+s.span_id,"meta"));row.append(left,node("span",ms(s.duration_ns),"duration"));row.addEventListener("click",()=>showSpan(s,row));$("spans").append(row);}$("usage").textContent="LLM 用量 / 已报告输入 "+data.tokens.reported_input_tokens+" · 已报告输出 "+data.tokens.reported_output_tokens+" 个 token / "+data.tokens.reported+" 项完整 · "+data.tokens.partial+" 项部分 · "+data.tokens.unknown+" 项未知 span";renderWaterfall(data.waterfall);$("span-count").textContent=data.spans.length+" 条记录 · p50 "+ms(data.statistics.p50_ns)+" / p95 "+ms(data.statistics.p95_ns)+" · n="+data.statistics.known+" / 未知="+data.statistics.unknown;const unknown=data.spans.filter(s=>s.duration_ns===null).length;$("metrics").replaceChildren(metric("SPAN 数量",data.spans.length),metric("失败数量",data.spans.filter(s=>s.failed).length),metric("耗时未知",unknown),metric("图结构诊断",data.diagnostics.orphans.length+data.diagnostics.cycles.length));$("message").textContent=data.spans.length?"": "没有 span 匹配当前筛选。";return true;}catch(e){if(generation===collectionGeneration)$("message").textContent=zhError(e.message);return false;}}
function renderWaterfall(data){const box=$("waterfall");box.replaceChildren();for(const r of data.rows){const row=node("div",undefined,"water-row");row.append(node("span",r.service+" / "+r.name,"water-label"));const track=node("div",undefined,"water-track");if(r.width_pct===null){track.append(node("span","起止时间未知","water-unknown"));}else{const bar=node("div",undefined,"water-bar"+(r.status==="error"?" error":""));bar.style.left=r.offset_pct+"%";bar.style.width=r.width_pct+"%";bar.title=r.name+" · "+ms(r.duration_ns);track.append(bar);}row.append(track,node("span",ms(r.duration_ns),"water-duration"));box.append(row);}}
async function showSpan(s,row){try{for(const r of document.querySelectorAll(".span-row"))r.classList.remove("active");if(row)row.classList.add("active");const data=await api("/api/span?"+new URLSearchParams({run_id:s.run_id,trace_id:s.trace_id,span_id:s.span_id}));const d=$("detail");d.replaceChildren(node("p",s.name,"detail-name"),node("p",s.run_id+" / "+s.trace_id+" / "+s.span_id,"detail-meta"),node("p",data.health.status+" · "+data.health.exception_events+" 个异常事件","detail-meta"),node("p","自身耗时："+ms(data.self_time.self_ns)+" / 上界："+ms(data.self_time.self_upper_bound_ns)+" / 耗时未知的孩子："+data.self_time.unknown_children+" / "+(data.self_time.diagnostics.join(", ")||"父节点图有效"),"detail-meta"),node("h3","属性"),node("pre",JSON.stringify(data.span.attributes||{},null,2)),node("h3","事件时间线"));for(const e of data.timeline){const item=node("div",undefined,"event "+(e.name==="exception"?"exception":""));item.append(node("strong",e.name),node("small",e.at_ns===null||e.at_ns===undefined?"时间戳未知":e.at_ns+" ns"),node("pre",JSON.stringify(e.attributes||{},null,2)));d.append(item);}if(!data.timeline.length)d.append(node("p","未报告事件。","empty"));}catch(e){$("message").textContent=zhError(e.message);}}
async function post(path,body){return api(path,{method:"POST",headers:{"Content-Type":"application/json","X-TraceTrellis-Token":config.token},body:JSON.stringify(body)});}
let previewGeneration = 0;

function invalidatePreview() {
    previewGeneration++;
    pendingImport = null;
    $("confirm-import").disabled = true;
    $("import-preview").textContent = "请先预览当前选择，再明确确认。";
}

async function previewImport() {
    invalidatePreview();
    const generation = previewGeneration;
    const file = $("import-file").files[0];
    const run = $("import-run").value;
    try {
        if (!file) throw new Error("请先选择 JSON 文件。");
        if (file.size > 8 * 1024 * 1024) throw new Error("文件超过 8 MiB 请求限制。");
        const body = {document_text: await file.text(), run_id: run};
        if (generation !== previewGeneration) return;
        const preview = await post("/api/preview", body);
        if (generation !== previewGeneration) return;
        pendingImport = {...body, digest: preview.digest};
        $("import-preview").textContent = preview.spans + " 个 span / " + preview.runs.join(", ");
        $("confirm-import").disabled = false;
        $("message").textContent = "预览已就绪，确认后才写入本批数据。";
    } catch (error) {
        if (generation === previewGeneration) $("message").textContent = zhError(error.message);
    }
}

async function commitImport(){if(!pendingImport)return;
    const generation = previewGeneration;
    const body = pendingImport;
    pendingImport = null;
    $("confirm-import").disabled = true;
    try {
        const result = await post("/api/import", body);
        if (generation === previewGeneration) $("import-preview").textContent = result.inserted+" 项已导入 / "+result.unchanged+" 项保持不变";
        config=await api("/api/config");const value=$("run").value;$("run").replaceChildren(node("option","全部 run"));$("run").firstChild.value="";for(const run of config.runs){const o=node("option",run);o.value=run;$("run").append(o);}$("run").value=value;for(const id of ["before","after"]){if($(id)){$(id).replaceChildren();for(const run of config.runs){const o=node("option",run);o.value=run;$(id).append(o);}}}if($("after")&&config.runs.length>1)$("after").selectedIndex=1;await refresh();}catch(e){$("message").textContent=zhError(e.message);}}
function groupTotal(group) {
    const cell = node("td");
    if (group) {
        cell.append(node("div", ms(group.total_duration_ns)),
                    node("small", group.known + " 项已知 / " + group.unknown + " 项未知 / " + group.count + " 项总数"));
    } else {
        cell.textContent = "未出现";
    }
    return cell;
}
async function compareRuns(){try{const data=await api("/api/compare?"+new URLSearchParams({before:$("before").value,after:$("after").value}));const table=node("table",undefined,"compare-table");const header=node("tr");for(const t of ["服务 / 操作","基线总耗时","候选总耗时","前后 P95 · 已知样本数","差值"]){header.append(node("th",t));}table.append(header);for(const r of data.groups){const row=node("tr");row.append(node("td",r.service+" / "+r.name),groupTotal(r.before),groupTotal(r.after));row.append(node("td",(r.before?ms(r.before.p95_ns)+" ("+r.before.known+")":"未出现")+" / "+(r.after?ms(r.after.p95_ns)+" ("+r.after.known+")":"未出现")));const delta=node("td",ms(r.duration_delta_ns),r.duration_delta_ns>0?"positive":"negative");row.append(delta);table.append(row);}$("comparison").replaceChildren(table);}catch(e){$("message").textContent=zhError(e.message);}}
async function init(){try{config=await api("/api/config");for(const run of config.runs){for(const id of ["before","after"]){const o=node("option",run);o.value=run;$(id).append(o);}const option=node("option",run);option.value=run;$("run").append(option);}$("compare").addEventListener("click",compareRuns);if(config.runs.length>1)$("after").selectedIndex=1;$("preview").addEventListener("click",previewImport);$("confirm-import").addEventListener("click",commitImport);$("import-file").addEventListener("change",invalidatePreview);$("import-run").addEventListener("input",invalidatePreview);$("refresh").addEventListener("click",refresh);await refresh();}catch(e){$("message").textContent=zhError(e.message);}}
init();

// v3.10.0 · Actionable empty and populated onboarding

// Investigation controls operate only on the explicitly returned collection.
const ux = {filters: [], detail: [], actions: [], chosen: new Map(), focus: null, selected: null};
const identity = s => JSON.stringify([s.run_id,s.trace_id,s.span_id]);
const knownDuration = s => s.duration_ns !== null && s.duration_ns !== undefined;
function uxButton(id,text,fn,parent){const b=node("button",text);b.id=id;b.type="button";b.addEventListener("click",()=>Promise.resolve().then(fn).catch(e=>$("message").textContent=zhError(e.message)));parent.append(b);return b;}
const tools=node("section",undefined,"filters");tools.id="investigation-tools";document.querySelector(".workspace").before(tools);
const scope=node("p");scope.id="scope";tools.before(scope);
const originalRefresh=refresh;
async function refreshCollection(requestedFocus) {
    if (await originalRefresh(requestedFocus)) uxRender();
}
refresh = () => refreshCollection(ux.focus);
function uxRows(){return ux.filters.reduce((rows,filter)=>filter(rows),currentSpans.slice());}
function uxRender(){const rows=uxRows();$("spans").replaceChildren();for(const s of rows){const b=node("button",s.service+" / "+s.status+" · "+s.name+" · "+ms(s.duration_ns)+" · "+s.run_id+" / "+s.trace_id+" / "+s.span_id,"span-row");b.dataset.identity=identity(s);b.addEventListener("click",()=>showSpan(s,b));$("spans").append(b);}$("span-count").textContent=rows.length+" 项匹配 / "+currentSpans.length+" 项实际返回";$("scope").textContent="列表筛选仅作用于当前后端实际返回集合。上方概览对应后端响应。"+(rows.length?"打开 span 查看证据。":"没有匹配项。请清除筛选或导入本地文件。");for(const fn of ux.actions)fn(rows);}
let detailGeneration = 0;
showSpan = async function (span) {
    const generation = ++detailGeneration;
    const key = identity(span);
    ux.selected = null;
    ux.data = null;
    $("detail").textContent = "正在读取所选 span 的详情…";
    for (const row of document.querySelectorAll(".span-row")) {
        row.classList.toggle("active", row.dataset.identity === key);
    }
    try {
        const query = new URLSearchParams({run_id:span.run_id, trace_id:span.trace_id, span_id:span.span_id});
        const detail = await api("/api/span?" + query);
        if (generation !== detailGeneration) return;
        if (identity(detail.span) !== key) throw Error("返回详情的组合身份与请求不一致。");
        ux.selected = span;
        ux.data = detail;
        uxDetail();
    } catch (error) {
        if (generation !== detailGeneration) return;
        $("detail").textContent = "读取详情失败：" + zhError(error.message);
    }
};
function uxDetail(){if(!ux.data)return;const data=ux.data,s=data.span,d=$("detail");d.replaceChildren(node("h3",s.name),node("p",s.run_id+" / "+s.trace_id+" / "+s.span_id),node("p","观测状态："+data.health.status+" / 耗时："+ms(ux.selected.duration_ns)),node("p","自身耗时："+ms(data.self_time.self_ns)+" / 上界："+ms(data.self_time.self_upper_bound_ns)));d.append(node("p","异常事件数："+data.health.exception_events+" / 耗时未知的孩子："+data.self_time.unknown_children+" / 图诊断："+(data.self_time.diagnostics.join(", ")||"父节点图有效")));const extra=node("div");extra.id="detail-tools";d.append(extra);for(const fn of ux.detail)fn(data,extra);const attrs=node("pre",JSON.stringify(data.span.attributes||{},null,2));attrs.id="attributes";d.append(node("h3","属性"),attrs);const events=node("div");events.id="events";d.append(node("h3","事件"),events);for(const e of data.timeline){const item=node("div",e.name+" / "+(e.at_ns??"时间戳未知")+"\n"+JSON.stringify(e.attributes||{}),"event");item.dataset.exception=String(e.name==="exception");events.append(item);}if(!data.timeline.length)events.append(node("p","未报告事件。"));document.dispatchEvent(new Event("ux-detail"));}
const start=node("nav");start.id="getting-started";document.querySelector("header").after(start);uxButton("go-import","1 · 导入本地文件",()=>$("import-file").click(),start);uxButton("go-run","2 · 选择 run",()=>$("run").focus(),start);uxButton("go-span","3 · 打开首个返回的 span",()=>{if(uxRows().length)return showSpan(uxRows()[0]);$("message").textContent="尚无 span。请选择文件，预览后明确确认导入。";},start);

// v3.11.0 · Downloadable synthetic trace for deliberate import

const SYNTHETIC_TRACE={"format": "tracetrellis/1", "spans": [{"run_id": "baseline", "trace_id": "trace-01", "span_id": "root", "service": "gateway", "name": "POST /answer", "start_ns": 1000000000, "end_ns": 1120000000, "status": "ok", "attributes": {"user.email": "demo@example.invalid"}}, {"run_id": "baseline", "trace_id": "trace-01", "span_id": "search", "service": "search", "name": "retrieve", "start_ns": 1010000000, "end_ns": 1050000000, "parent_id": "root", "status": "ok", "events": [{"name": "cache.miss", "at_ns": 1011000000, "attributes": {"query": "synthetic question"}}]}, {"run_id": "baseline", "trace_id": "trace-01", "span_id": "model", "service": "model", "name": "complete", "start_ns": 1030000000, "end_ns": 1110000000, "parent_id": "root", "status": "ok", "attributes": {"gen_ai.usage.input_tokens": 120, "gen_ai.usage.output_tokens": 45}}, {"run_id": "baseline", "trace_id": "trace-01", "span_id": "unknown", "service": "worker", "name": "background", "start_ns": null, "end_ns": null, "parent_id": "root"}, {"run_id": "candidate", "trace_id": "trace-01", "span_id": "root", "service": "gateway", "name": "POST /answer", "start_ns": 2000000000, "end_ns": 2160000000, "status": "error"}, {"run_id": "candidate", "trace_id": "trace-01", "span_id": "search", "service": "search", "name": "retrieve", "start_ns": 2010000000, "end_ns": 2050000000, "parent_id": "root", "status": "ok"}, {"run_id": "candidate", "trace_id": "trace-01", "span_id": "model", "service": "model", "name": "complete", "start_ns": 2030000000, "end_ns": 2150000000, "parent_id": "root", "status": "error", "attributes": {"gen_ai.usage.input_tokens": 130}, "events": [{"name": "exception", "at_ns": 2149000000, "attributes": {"exception.type": "Timeout", "exception.message": "synthetic timeout"}}]}]};

function uxDownload(name,content,type="application/json"){const url=URL.createObjectURL(new Blob([content],{type}));const a=node("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
uxButton("sample-trace","下载合成 trace JSON",()=>uxDownload("synthetic-trace.json",JSON.stringify(SYNTHETIC_TRACE,null,2)),$("getting-started"));

// v3.12.0 · Composite run/trace focus and exit

ux.detail.push((data,box)=>{uxButton("focus-trace",ux.focus?"退出 trace 聚焦":"聚焦此 run / trace",async()=>{if(ux.focus){await refreshCollection(null);uxDetail();return;}const s=data.span;const shown=detailGeneration,generation=++collectionGeneration;const all=await api("/api/spans?"+new URLSearchParams({run:s.run_id}));if(shown!==detailGeneration||generation!==collectionGeneration)return;appliedControls={run:s.run_id,service:"",status:"",min_ms:""};ux.focus={run:s.run_id,trace:s.trace_id};currentSpans=all.spans.filter(r=>r.trace_id===s.trace_id);uxRender();uxDetail();},box);});

// v3.13.0 · Instant operation search in returned spans

const nameSearch=node("input");nameSearch.id="operation-search";nameSearch.placeholder="在返回的 span 中搜索操作名";nameSearch.setAttribute("aria-label","搜索操作名");tools.append(nameSearch);nameSearch.addEventListener("input",uxRender);ux.filters.push(rows=>rows.filter(s=>s.name.toLowerCase().includes(nameSearch.value.toLowerCase())));

// v3.14.0 · Explicit error-only filter

let errorsOnly=false;const errorsButton=uxButton("errors-only","只看错误：关闭",()=>{errorsOnly=!errorsOnly;errorsButton.textContent="只看错误："+(errorsOnly?"开启":"关闭");uxRender();},tools);ux.filters.push(rows=>errorsOnly?rows.filter(s=>s.status==="error"):rows);

// v3.15.0 · Known duration ranking with separate unknowns

let durationSort=false;uxButton("duration-sort","按耗时降序排列",()=>{durationSort=!durationSort;uxRender();},tools);ux.filters.push(rows=>durationSort?rows.sort((a,b)=>{if(!knownDuration(a))return knownDuration(b)?1:identity(a).localeCompare(identity(b));if(!knownDuration(b))return -1;const x=BigInt(a.duration_ns),y=BigInt(b.duration_ns);return x===y?identity(a).localeCompare(identity(b)):x>y?-1:1;}):rows);ux.actions.push(rows=>{let marker=false;for(let i=0;i<rows.length;i++)if(durationSort&&!knownDuration(rows[i])&&!marker){$("spans").children[i].before(node("h3","未知耗时 · 不参与耗时排名"));marker=true;}});

// v3.16.0 · Unknown-duration evidence filter

let unknownOnly=false;const unknownButton=uxButton("unknown-only","只看未知耗时：关闭",()=>{unknownOnly=!unknownOnly;unknownButton.textContent="只看未知耗时："+(unknownOnly?"开启":"关闭");uxRender();},tools);ux.filters.push(rows=>unknownOnly?rows.filter(s=>!knownDuration(s)):rows);

// v3.17.0 · Observed service counts and selector

const observedService=node("select");observedService.id="observed-service";observedService.setAttribute("aria-label","返回集合中已观察的服务");tools.append(observedService);observedService.addEventListener("change",uxRender);ux.filters.push(rows=>observedService.value&&currentSpans.some(s=>s.service===observedService.value)?rows.filter(s=>s.service===observedService.value):rows);ux.actions.push(()=>{const old=observedService.value,counts=new Map();for(const s of currentSpans)counts.set(s.service,(counts.get(s.service)||0)+1);observedService.replaceChildren(node("option","全部已观察服务"));observedService.firstChild.value="";for(const [service,count] of [...counts].sort()){const o=node("option",service+" ("+count+" 项实际返回)");o.value=service;observedService.append(o);}if(counts.has(old))observedService.value=old;});

// v3.18.0 · Deterministic longest-known-span navigation

const longestButton=uxButton("open-longest","打开已知耗时最长的 span",()=>{const rows=uxRows().filter(knownDuration).sort((a,b)=>{const x=BigInt(a.duration_ns),y=BigInt(b.duration_ns);return x===y?identity(a).localeCompare(identity(b)):x>y?-1:1;});if(rows.length)return showSpan(rows[0]);},tools);ux.actions.push(rows=>longestButton.disabled=!rows.some(knownDuration));

// v3.19.0 · Verified parent navigation in same run/trace

ux.detail.push((data,box)=>uxButton("open-parent","打开同 run / trace 的父节点",async()=>{const s=data.span;if(!s.parent_id){$("message").textContent="未观察到父节点标识。";return;}const all=await api("/api/spans?"+new URLSearchParams({run:s.run_id}));if(ux.data!==data)return;const parent=all.spans.find(p=>p.trace_id===s.trace_id&&p.span_id===s.parent_id);if(parent)return showSpan(parent);$("message").textContent="同一 run / trace 中缺少该父节点。";},box));

// v3.20.0 · Direct child navigation

ux.detail.push((data,box)=>uxButton("list-children","列出直接孩子",async()=>{const s=data.span,all=await api("/api/spans?"+new URLSearchParams({run:s.run_id}));if(ux.data!==data)return;const children=all.spans.filter(c=>c.trace_id===s.trace_id&&c.parent_id===s.span_id);const list=node("div");list.id="children";for(const c of children)uxButton("child-"+children.indexOf(c),c.name+" / "+c.span_id,()=>showSpan(c),list);if(!children.length)list.append(node("p","此 run / trace 未观察到直接孩子。"));$("children")?.remove();box.append(list);},box));

// v3.21.0 · Exception-only event view

let exceptionOnly=false;function eventFilter(){for(const e of document.querySelectorAll("#events .event"))e.hidden=exceptionOnly&&e.dataset.exception!=="true";}document.addEventListener("ux-detail",eventFilter);ux.detail.push((data,box)=>uxButton("exception-only","事件范围："+(exceptionOnly?"仅异常":"全部"),()=>{exceptionOnly=!exceptionOnly;uxDetail();},box));

// v3.22.0 · Attribute key search and clear

let attributeQuery="";function attributeFilter(){if($("attributes"))$("attributes").textContent=JSON.stringify(Object.fromEntries(Object.entries(ux.data.span.attributes||{}).filter(([k])=>k.toLowerCase().includes(attributeQuery.toLowerCase()))),null,2);}document.addEventListener("ux-detail",attributeFilter);ux.detail.push((data,box)=>{const input=node("input");input.id="attribute-search";input.placeholder="搜索属性键";input.setAttribute("aria-label","搜索属性键");input.value=attributeQuery;input.addEventListener("input",()=>{attributeQuery=input.value;attributeFilter();});box.append(input);uxButton("clear-attributes","清除属性搜索",()=>{attributeQuery="";uxDetail();},box);});

// v3.23.0 · Composite identity export

ux.detail.push((data,box)=>uxButton("export-identity","导出组合标识",()=>uxDownload("span-identity.json",JSON.stringify({run_id:data.span.run_id,trace_id:data.span.trace_id,span_id:data.span.span_id},null,2)),box));

// v3.24.0 · Session investigation selection

let chosenOnly=false;const chosenView=uxButton("chosen-only","调查清单：关闭",()=>{chosenOnly=!chosenOnly;chosenView.textContent="调查清单："+(chosenOnly?"开启":"关闭");uxRender();},tools);ux.filters.push(rows=>chosenOnly?[...ux.chosen.values()]:rows);ux.detail.push((data,box)=>uxButton("choose-span",ux.chosen.has(identity(data.span))?"移出调查清单":"加入调查清单",()=>{if(ux.data!==data||!ux.selected||identity(ux.selected)!==identity(data.span))return;const key=identity(data.span);if(ux.chosen.has(key))ux.chosen.delete(key);else ux.chosen.set(key,{...ux.selected});uxRender();uxDetail();},box));


ux.actions.push(rows=>{if(chosenOnly){$("span-count").textContent=rows.length+" 项会话调查选择";$("scope").textContent="当前显示会话调查清单，按已存储的 run / trace / span 组合身份保留选择；后端和列表筛选暂不限制此清单。";}});

// v3.25.0 · Minimal selected evidence export

function conciseSpan(s){return {run_id:s.run_id,trace_id:s.trace_id,span_id:s.span_id,service:s.service,name:s.name,status:s.status??"unknown",duration_ns:s.duration_ns??null};}uxButton("export-investigation","导出所选证据",()=>uxDownload("trace-investigation.json",JSON.stringify({scope:"会话调查选择；省略属性与事件正文",spans:[...ux.chosen.values()].map(conciseSpan)},null,2)),tools);

// v3.26.0 · Two-span known/unknown comparison

uxButton("compare-selected","对照两个已选 span",()=>{const selected=[...ux.chosen.values()];if(selected.length!==2){$("message").textContent="请恰好选择两个 span 进行对照。";return;}const [a,b]=selected;const delta=knownDuration(a)&&knownDuration(b)?String(BigInt(b.duration_ns)-BigInt(a.duration_ns)):null;const result=node("pre",JSON.stringify({before:conciseSpan(a),after:conciseSpan(b),duration_delta_ns:delta,scope:"已选组合身份；未知耗时不参与差值"},null,2));result.id="span-comparison";$("span-comparison")?.remove();tools.after(result);},tools);

// v3.27.0 · Preserved run-switch filters and clear

$("run").addEventListener("change",()=>refreshCollection(null));uxButton("clear-all","清除全部列表筛选",async()=>{$("run").value="";$("service").value="";$("status").value="";$("min-ms").value="";nameSearch.value="";errorsOnly=false;errorsButton.textContent="只看错误：关闭";unknownOnly=false;unknownButton.textContent="只看未知耗时：关闭";durationSort=false;observedService.value="";chosenOnly=false;chosenView.textContent="调查清单：关闭";await refreshCollection(null);},tools);

// v3.28.0 · Printable scoped known/unknown handoff

function traceScope(){return {collection:chosenOnly?"按存储组合身份保留的会话调查选择":"当前后端实际返回集合",retained_backend_controls:{...appliedControls,run:appliedControls.run||"实际返回的全部 run"},register_filters:chosenOnly?{suspended_for_saved_selection:true}:{operation:nameSearch.value,errors_only:errorsOnly,unknown_duration_only:unknownOnly,observed_service:observedService.value},focus:ux.focus,investigation_selection:chosenOnly,service_rate_focus:rateService===null?null:uxRows().map(identity)};}uxButton("print-scope","准备可打印范围摘要",()=>{const rows=uxRows(),report=node("section");report.id="print-summary";report.append(node("h2","Trace 调查交接摘要"),node("pre",JSON.stringify({scope:traceScope(),returned_count:currentSpans.length,matching_count:rows.length,known_duration:rows.filter(knownDuration).length,unknown_duration:rows.filter(s=>!knownDuration(s)).length,known_status:rows.filter(s=>["ok","error","unset"].includes(s.status)).length,unknown_status:rows.filter(s=>!["ok","error","unset"].includes(s.status)).length,limits:"仅反映本地存储的观测，不声称覆盖完整远端 trace；不含属性或事件正文。"},null,2)));uxButton("print-now","打印摘要",()=>window.print(),report);$("print-summary")?.remove();tools.after(report);},tools);

// v3.29.0 · Service failure rates with valid denominator

let rateService = null;
let rateTableOpen = false;
const rateFilter = rows => rateService === null ? rows : rows.filter(span => span.service === rateService);
ux.filters.push(rateFilter);

function renderRates() {
    if (!rateTableOpen) return;
    const rows = ux.filters.filter(filter => filter !== rateFilter)
        .reduce((items, filter) => filter(items), currentSpans.slice());
    const groups = new Map();
    for (const span of rows) {
        if (!groups.has(span.service)) groups.set(span.service, []);
        groups.get(span.service).push(span);
    }
    const box = node("section");
    box.id = "service-failures-table";
    box.append(node("h3", "服务失败率 · 仅以已知 ok/error 状态为有效分母"));
    for (const [index,service] of [...groups.keys()].sort().entries()) {
        const items = groups.get(service);
        const failed = items.filter(span => span.status === "error").length;
        const known = items.filter(span => span.status === "ok" || span.status === "error").length;
        const rate = known ? (failed / known * 100).toFixed(1) + "%" : "失败率未知";
        const label = service + " / " + failed + " 项失败 / " + known + " 项已知 / " +
            (items.length - known) + " 项未设置或未知 / " + rate;
        uxButton("service-rate-" + index, label, () => { rateService = service; uxRender(); }, box);
    }
    $("service-failures-table")?.remove();
    tools.after(box);
}
uxButton("service-failures", "汇总已观察服务失败率", () => { rateTableOpen = true; renderRates(); }, tools);
uxButton("clear-rate-scope", "清除服务失败率聚焦", () => { rateService = null; uxRender(); }, tools);
$("clear-all").addEventListener("click", () => { rateService = null; });
ux.actions.push(rows => {
    renderRates();
    if (rateService !== null) $("scope").textContent += " 服务失败率证据聚焦：" + rows.length + " 个组合身份。清除服务失败率聚焦可返回。";
});

// 中文界面仅翻译产品文案，用户输入及机器字段保持原样。
function zhError(message){if(/[\u3400-\u9fff]/.test(message))return message;if(/environment must map/.test(message))return "环境必须使用合法的显式合成变量名并映射 JSON 值。";if(/JSON|Unexpected token|Unexpected end|Expecting|property name|position|line [0-9]/i.test(message))return "JSON 格式错误，请检查引号、逗号、括号与字段类型。";console.info("后端校验诊断",message);return "输入未通过校验，请检查文件结构、必填字段、数值范围和所选版本。";}
const untranslatedApi=api;api=async function(...args){try{return await untranslatedApi(...args);}catch(error){throw Error(zhError(error.message));}};

const parentWindowActions = [];
const windowKey = span => ({run_id: span.run_id, trace_id: span.trace_id, span_id: span.span_id});
const windowIdentity = span => Object.values(windowKey(span)).join(" / ");
const nsLabel = value => value === null ? "未知" : value + " ns";
const later = (a, b) => a > b ? a : b;
const earlier = (a, b) => a < b ? a : b;

function windowData(data) {
    const start = data.parent.start_ns === null ? null : BigInt(data.parent.start_ns);
    const end = data.parent.end_ns === null ? null : BigInt(data.parent.end_ns);
    const children = data.children.map(child => {
        const a = child.start_ns === null ? null : BigInt(child.start_ns);
        const b = child.end_ns === null ? null : BigInt(child.end_ns);
        const interval = a === null || b === null || start === null || end === null || start === end
            ? null : [later(start, a), earlier(end, b)];
        return {...child, a, b, interval: interval && interval[0] < interval[1] ? interval : null};
    });
    const intervals = children.filter(child => child.interval).map(child => child.interval);
    const covered = start === null || end === null ? null : windowLength(mergeWindowRanges(intervals));
    return {parent: data.parent, total: covered === null ? null : end - start,
        children, start, end, intervals, covered,
        unknown: children.filter(child => child.a === null || child.b === null).length,
        ignoredSelf: data.self_links};
}

function mergeWindowRanges(intervals) {
    const merged = [];
    for (const [start, end] of [...intervals].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)) {
        const prior = merged.at(-1);
        if (prior && start <= prior[1]) prior[1] = later(prior[1], end);
        else merged.push([start, end]);
    }
    return merged;
}

const windowLength = intervals => intervals.reduce((sum, [start, end]) => sum + end - start, 0n);

async function getParentWindow(parent) {
    return windowData(await api("/api/parent-window?" + new URLSearchParams(windowKey(parent))));
}

async function openParentWindow(detail, toolsBox) {
    const data = await getParentWindow(detail.span);
    if (ux.data !== detail || !toolsBox.isConnected) return;
    toolsBox.querySelector("#parent-window-panel")?.remove();
    const box = node("section");
    box.id = "parent-window-panel";
    const controls = node("div", undefined, "parent-window-controls");
    const result = node("section");
    result.id = "pw-result";
    result.setAttribute("aria-live", "polite");
    box.append(
        node("h4", "父窗与直接孩子"),
        node("p", windowIdentity(data.parent)),
        node("p", "已观测孩子覆盖 " + nsLabel(data.covered) + " / 父窗 " + nsLabel(data.total)),
        node("p", data.children.length + " 个直接孩子（同 run / trace 的已存储范围）。缺端点 " +
            data.unknown + "。未覆盖仅指没有已观测可计时孩子覆盖。"),
        controls, result
    );
    if (data.ignoredSelf) box.append(node("p", "自指关系 " + data.ignoredSelf + "，未计为直接孩子。"));
    for (const add of parentWindowActions) add(data, controls, result);
    toolsBox.append(box);
}

ux.detail.push((detail, box) => {
    uxButton("parent-window", "检查父窗覆盖", () => openParentWindow(detail, box), box);
});

const activeWindowActions = new WeakMap();
function windowAction(controls, result, id, label, calculate) {
    return uxButton("pw-" + id, label, async () => {
        const operation = Symbol(id);
        activeWindowActions.set(result, operation);
        const isCurrent = () => activeWindowActions.get(result) === operation && result.isConnected;
        result.replaceChildren();
        try {
            await calculate(isCurrent);
        } catch (error) {
            if (isCurrent()) result.textContent = zhError(error.message);
        }
    }, controls);
}

function windowText(result, lines) {
    for (const line of lines) result.append(node("p", line));
}

function windowInput(controls, id, caption, initial = "") {
    const label = node("label", caption);
    const input = node("input");
    input.id = "pw-" + id;
    input.value = initial;
    label.append(input);
    controls.append(label);
    return input;
}

function windowInteger(input) {
    const text = input.value.trim();
    if (!/^-?\d{1,80}$/.test(text)) throw Error("请输入整数纳秒或整数门槛。");
    return BigInt(text);
}

function requireWindow(data) {
    if (data.covered === null) throw Error("父窗缺端点，计算结果未知。");
}

function windowGaps(start, end, intervals) {
    const gaps = [];
    let cursor = start;
    for (const [a, b] of mergeWindowRanges(intervals)) {
        if (cursor < a) gaps.push([cursor, a]);
        cursor = b;
    }
    if (cursor < end) gaps.push([cursor, end]);
    return gaps;
}

const rangeText = ([start, end]) => start + " → " + end + "（" + nsLabel(end - start) + "）";

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "gaps", "列出已观察空隙", () => {
        requireWindow(data);
        const gaps = windowGaps(data.start, data.end, data.intervals);
        windowText(result, gaps.length ? gaps.map(rangeText) : ["父窗无已观察空隙。"]);
    });
});

function concurrencySegments(intervals) {
    const events = new Map();
    for (const [a, b] of intervals) {
        events.set(a, (events.get(a) ?? 0) + 1);
        events.set(b, (events.get(b) ?? 0) - 1);
    }
    const segments = [];
    let previous;
    let active = 0;
    for (const [time, change] of [...events].sort(([a], [b]) => a < b ? -1 : 1)) {
        if (active > 0) segments.push({range: [previous, time], active});
        active += change;
        previous = time;
    }
    return segments;
}

const windowPeak = data => concurrencySegments(data.intervals).reduce((peak, segment) => Math.max(peak, segment.active), 0);

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "peak", "计算峰值并发", () => {
        requireWindow(data);
        result.textContent = "峰值并发 " + windowPeak(data);
    });
});

let addWindowParticipants = null;
parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "overlap", "列出并发窗口", () => {
        requireWindow(data);
        const segments = concurrencySegments(data.intervals).filter(segment => segment.active >= 2);
        if (!segments.length) windowText(result, ["没有已观察并发窗口。"]);
        for (const [index, segment] of segments.entries()) {
            const row = node("p", rangeText(segment.range) + " · 并发 " + segment.active + " ");
            if (addWindowParticipants) addWindowParticipants(data, result, row, index, segment.range);
            result.append(row);
        }
    });
});

addWindowParticipants = (data, result, row, index, [start, end]) => {
    uxButton("pw-window-" + index, "检查参与孩子", () => {
        const participants = result.querySelector("#pw-participants") ?? node("section");
        participants.id = "pw-participants";
        participants.replaceChildren();
        windowText(participants, data.children.filter(child => child.interval &&
            child.interval[0] <= start && child.interval[1] >= end).map(windowIdentity));
        row.after(participants);
    }, row);
};

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "clipped", "核对边界裁切", () => {
        requireWindow(data);
        const rows = data.children.filter(child => child.a !== null && child.b !== null &&
            (child.a < data.start || child.b > data.end));
        const label = child => windowIdentity(child) + "：左 " +
            nsLabel(later(0n, earlier(data.start, child.b) - child.a)) + " / 右 " +
            nsLabel(later(0n, child.b - later(data.end, child.a)));
        windowText(result, rows.length ? rows.map(label) : ["未观察到越界孩子。"]);
    });
});

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "outside", "定位父窗外的孩子", () => {
        requireWindow(data);
        const rows = [];
        for (const child of data.children) {
            if (child.a === null || child.b === null) continue;
            const where = child.b < data.start ? "左侧分离" :
                child.a > data.end ? "右侧分离" :
                child.b === data.start && child.a === data.end ? "同一零长边界" :
                child.b === data.start ? "贴左边界" : child.a === data.end ? "贴右边界" : null;
            if (where) rows.push(windowIdentity(child) + "：" + where);
        }
        windowText(result, rows.length ? rows : ["未观察到完整落在父窗外或与边缘相接的孩子。"]);
    });
});

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "missing", "定位缺少时间的孩子", () => {
        const missing = data.children.filter(child => child.a === null || child.b === null);
        const label = child => windowIdentity(child) + "：" +
            (child.a === null && child.b === null ? "缺起止" : child.a === null ? "缺开始" : "缺结束");
        windowText(result, missing.length ? missing.map(label) : ["直接孩子没有缺少端点。"]);
    });
});

function longestWindowGap(data) {
    return windowGaps(data.start, data.end, data.intervals).reduce((longest, gap) =>
        !longest || gap[1] - gap[0] > longest[1] - longest[0] ? gap : longest, null);
}

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "longest", "定位最长已观察空隙", () => {
        requireWindow(data);
        const longest = longestWindowGap(data);
        windowText(result, [longest ? rangeText(longest) + " · 并列时取最早一段" :
            data.total === 0n ? "零长父窗，无可计量空隙。" : "父窗已被已观察可计时孩子覆盖。"]);
    });
});

function windowRatio(numerator, total) {
    if (total === 0n || total === null) return nsLabel(numerator) + " / " + nsLabel(total) + "（占比未知）";
    const basisPoints = numerator * 10000n / total;
    const fraction = (basisPoints % 100n).toString().padStart(2, "0").replace(/0+$/, "");
    const percent = (basisPoints / 100n).toString() + (fraction ? "." + fraction : "");
    return nsLabel(numerator) + " / " + nsLabel(total) + "（" + percent + "%）";
}

parentWindowActions.push((data, controls, result) => {
    const threshold = windowInput(controls, "minimum", "最低并发数", "2");
    windowAction(controls, result, "threshold", "计算达到门槛的时长", () => {
        requireWindow(data);
        const minimum = windowInteger(threshold);
        if (minimum < 1n) throw Error("并发门槛至少为 1。");
        const ranges = concurrencySegments(data.intervals).filter(segment => BigInt(segment.active) >= minimum);
        windowText(result, [windowRatio(windowLength(ranges.map(segment => segment.range)), data.total)]);
    });
});

function windowGroups(data, field) {
    const groups = new Map();
    for (const child of data.children) {
        const group = groups.get(child[field]) ?? [];
        if (child.interval) group.push(child.interval);
        groups.set(child[field], group);
    }
    return groups;
}

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "services", "汇总各服务覆盖", () => {
        requireWindow(data);
        const groups = windowGroups(data, "service");
        const lines = [...groups].map(([name, ranges]) => name + "：" + nsLabel(windowLength(mergeWindowRanges(ranges))));
        windowText(result, ["只计已知区间。不同服务可能覆盖同一段。", ...lines]);
    });
});

parentWindowActions.push((data, controls, result) => {
    const groups = windowGroups(data, "service");
    function selectService(id, caption) {
        const label = node("label", caption);
        const select = node("select");
        select.id = "pw-service-" + id;
        select.append(node("option", "选择服务"));
        select.firstChild.value = "";
        for (const service of groups.keys()) {
            const option = node("option", service);
            option.value = service;
            select.append(option);
        }
        label.append(select);
        controls.append(label);
        return select;
    }
    const left = selectService("left", "第一个服务");
    const right = selectService("right", "第二个服务");
    windowAction(controls, result, "service-overlap", "计算两服务重叠", () => {
        requireWindow(data);
        if (!left.value || !right.value || left.value === right.value) throw Error("请选择两个不同的服务。");
        const intervals = [...mergeWindowRanges(groups.get(left.value)), ...mergeWindowRanges(groups.get(right.value))];
        const segments = concurrencySegments(intervals).filter(segment => segment.active === 2).map(segment => segment.range);
        windowText(result, [left.value + " / " + right.value + " · 重叠 " + nsLabel(windowLength(segments)), ...segments.map(rangeText)]);
    });
});

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "repeated", "计算并发重复计时", () => {
        requireWindow(data);
        const sum = windowLength(data.intervals);
        windowText(result, ["已裁切孩子时长之和 " + nsLabel(sum) + " / 覆盖并集 " +
            nsLabel(data.covered) + " / 重复计时 " + nsLabel(sum - data.covered)]);
    });
});

parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "operations", "按操作汇总裁切时长", () => {
        requireWindow(data);
        const groups = windowGroups(data, "name");
        const rows = [];
        for (const [name, ranges] of groups) {
            let exclusive = 0n;
            const own = mergeWindowRanges(ranges);
            const other = mergeWindowRanges([...groups].filter(([key]) => key !== name).flatMap(([, intervals]) => intervals));
            for (const [start, end] of own) {
                const clipped = other.map(([a, b]) => [later(start, a), earlier(end, b)]).filter(([a, b]) => a < b);
                exclusive += end - start - windowLength(clipped);
            }
            rows.push(name + "：孩子时长之和 " + nsLabel(windowLength(ranges)) +
                " / 并集 " + nsLabel(windowLength(own)) + " / 独占 " + windowRatio(exclusive, data.total));
        }
        windowText(result, ["时长之和逐孩子累计。并集逐操作合并。独占排除其他操作的已知覆盖，占比以父窗为分母。", ...rows]);
    });
});

parentWindowActions.push((data, controls, result) => {
    const input = windowInput(controls, "offset", "相对时间（ns）", "0");
    windowAction(controls, result, "point", "查点位活跃孩子", () => {
        requireWindow(data);
        const offset = windowInteger(input);
        if (offset < 0n || offset >= data.total) {
            windowText(result, ["查询时刻位于父窗外。父窗终点不计入。"]);
            return;
        }
        const point = data.start + offset;
        const matches = data.children.filter(child => child.interval && child.interval[0] <= point && point < child.interval[1]);
        windowText(result, matches.length ? matches.map(windowIdentity) : ["该点没有已观察活跃孩子。"]);
    });
});

parentWindowActions.push((data, controls, result) => {
    const from = windowInput(controls, "from", "起始偏移（ns）", "0");
    const until = windowInput(controls, "until", "终止偏移（ns）", data.total?.toString());
    windowAction(controls, result, "subwindow", "检查局部覆盖", () => {
        requireWindow(data);
        const a = windowInteger(from);
        const b = windowInteger(until);
        if (b < a) throw Error("终止偏移须大于或等于起始偏移。");
        const l = earlier(data.total, later(0n, a));
        const r = earlier(data.total, later(0n, b));
        const start = data.start + l;
        const end = data.start + r;
        const clipped = data.intervals.map(([x, y]) => [later(start, x), earlier(end, y)]).filter(([x, y]) => x < y);
        const covered = windowLength(mergeWindowRanges(clipped));
        windowText(result, ["输入 " + a + " → " + b + " ns／裁切后 " + l + " → " + r + " ns",
            "覆盖 " + nsLabel(covered) + " / 空隙 " + nsLabel(end - start - covered),
            ...windowGaps(start, end, clipped).map(rangeText)]);
    });
});

function parentWindowSummary(data) {
    const valid = data.covered !== null;
    return {
        format: "tracetrellis/parent-window/1", parent: windowKey(data.parent),
        start_ns: data.parent.start_ns, end_ns: data.parent.end_ns,
        duration_ns: data.total?.toString() ?? null, covered_ns: data.covered?.toString() ?? null,
        observed_gaps: valid ? windowGaps(data.start, data.end, data.intervals).map(range => range.map(String)) : null,
        observed_peak: valid ? windowPeak(data) : null, direct_children: data.children.length,
        unknown_children: data.unknown, ignored_self_links: data.ignoredSelf,
        scope: "stored_direct_children_same_run_and_trace", interval: "half_open",
    };
}

parentWindowActions.push((data, controls) => {
    uxButton("pw-export", "导出无属性值的诊断摘要", () =>
        uxDownload("parent-window-summary.json", JSON.stringify(parentWindowSummary(data), null, 2)), controls);
});

const windowLocationInput = node("input");
windowLocationInput.type = "file";
windowLocationInput.accept = ".json,application/json";
windowLocationInput.id = "pw-locate-file";
windowLocationInput.setAttribute("aria-label", "父窗定位摘要文件");
tools.append(windowLocationInput);
uxButton("pw-locate", "重新定位摘要的父窗", async () => {
    const file = windowLocationInput.files[0];
    if (!file || file.size > 1024 * 1024) throw Error("请选择 1 MiB 以内的父窗定位摘要。");
    const generation = detailGeneration;
    const value = JSON.parse(await file.text());
    if (value?.format !== "tracetrellis/parent-window/1" ||
        !["run_id", "trace_id", "span_id"].every(key => typeof value.parent?.[key] === "string" && value.parent[key])) {
        throw Error("定位摘要缺少有效的 run、trace 或 span 标识。");
    }
    const parent = windowKey(value.parent);
    let data;
    try {
        data = await getParentWindow(parent);
    } catch (error) {
        if (generation === detailGeneration) $("message").textContent = "当前数据库未找到摘要父窗，或读取失败。";
        return;
    }
    if (generation !== detailGeneration || windowLocationInput.files[0] !== file) return;
    const duration_ns = data.total?.toString() ?? null;
    await showSpan({...parent, duration_ns});
    if (ux.data && identity(ux.data.span) === identity(parent)) await openParentWindow(ux.data, $("detail-tools"));
}, tools);

let pinnedParentWindow = null;
parentWindowActions.push((data, controls, result) => {
    windowAction(controls, result, "pin", "设为对照父窗", () => {
        pinnedParentWindow = windowKey(data.parent);
        result.textContent = "已选对照 " + windowIdentity(pinnedParentWindow);
    });
    windowAction(controls, result, "compare", "对照两个父窗", async isCurrent => {
        if (!pinnedParentWindow || identity(pinnedParentWindow) === identity(data.parent)) {
            throw Error("先设定一个父窗，再打开另一父窗。");
        }
        const baseline = await getParentWindow(pinnedParentWindow);
        if (!isCurrent()) return;
        const label = row => windowIdentity(row.parent) + " · " + windowRatio(row.covered, row.total) +
            " / 峰值 " + (row.covered === null ? "未知" : windowPeak(row)) + " / 缺端点 " + row.unknown;
        windowText(result, [label(baseline), label(data)]);
    });
});

parentWindowActions.push((data, controls, result) => {
    const input = windowInput(controls, "gap-limit", "最大允许空隙（ns）", "0");
    windowAction(controls, result, "gate", "定位当前 trace 的超限父窗", async isCurrent => {
        const limit = windowInteger(input);
        if (limit < 0n) throw Error("最大允许空隙不能小于零。");
        const current = windowKey(data.parent);
        const response = await api("/api/parent-window?" + new URLSearchParams({...current, scope: "trace"}));
        if (!isCurrent()) return;
        const windows = response.parents.map(windowData);
        windowText(result, ["范围：同 run / trace 的 " + windows.length + " 个已存储父窗，门槛 " + nsLabel(limit) +
            "。只对已观察可计时覆盖判定，缺端点保留。"]);
        let exceeded = 0;
        for (const row of windows) {
            if (row.covered === null) {
                windowText(result, [windowIdentity(row.parent) + " · 父窗端点缺失，空隙未知 / 缺端点 " + row.unknown]);
                continue;
            }
            const gap = longestWindowGap(row);
            if (!gap || gap[1] - gap[0] <= limit) continue;
            exceeded++;
            const p = node("p", windowIdentity(row.parent) + " · " + rangeText(gap) +
                " / 已观察覆盖 " + nsLabel(row.covered) + " / 缺端点 " + row.unknown + " ");
            uxButton("pw-exceeded-" + exceeded, "检查父窗", async () => {
                const span = {...row.parent, duration_ns: row.total?.toString() ?? null};
                await showSpan(span);
                if (ux.data && identity(ux.data.span) === identity(span)) await openParentWindow(ux.data, $("detail-tools"));
            }, p);
            result.append(p);
        }
        if (!exceeded) windowText(result, ["已观察范围内没有超限空隙。"]);
    });
});
