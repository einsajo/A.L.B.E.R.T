const $=id=>document.getElementById(id);
const messagesEl=$("messages"),input=$("message-input"),approval=$("approve-external"),sensitive=$("approve-sensitive"),errorEl=$("error-message"),conversationList=$("conversation-list"),privacyStatus=$("privacy-status");
let activeConversation=null;
async function api(path,options={}){const r=await fetch(path,{headers:{"Content-Type":"application/json",...(options.headers||{})},...options});const d=await r.json().catch(()=>({}));if(!r.ok){const e=new Error(typeof d.detail==="string"?d.detail:d.detail?.message||"Request failed");e.code=d.detail?.code;e.status=r.status;if(e.status===401&&!path.includes("/login")&&!path.includes("/me"))$("login-overlay").hidden=false;throw e;}return d;}
async function updateUsage(){try{const u=await api("/api/usage"),el=$("usage-status");if(u.external_disabled){el.textContent="External AI disabled by owner";return;}el.textContent=u.cap!=null?"External this month: "+u.total.toLocaleString()+" / "+u.cap.toLocaleString()+" tokens":"External this month: "+u.total.toLocaleString()+" tokens";}catch(e){}}
$("login-form").addEventListener("submit",async e=>{e.preventDefault();$("login-error").textContent="";try{await api("/api/login",{method:"POST",body:JSON.stringify({passphrase:$("passphrase").value})});$("passphrase").value="";await start();}catch(err){$("login-error").textContent=err.message;}});
$("logout-button").addEventListener("click",async()=>{await api("/api/logout",{method:"POST",body:"{}"}).catch(()=>{});location.reload();});
function node(tag,cls,txt){const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n;}
const MODE_LABELS={local_tools:"LOCAL · ON-DEVICE",external_openai:"EXTERNAL · OPENAI"};
function addMessage(role,content,mode){if(role==="assistant")lastAssistantReply=content;messagesEl.querySelector(".welcome")?.remove();const a=node("article","message "+role),l=node("div","message-label",role==="user"?"YOU":"A.L.B.E.R.T."),b=node("div","",content);a.append(l,b);if(role==="assistant"&&mode&&MODE_LABELS[mode])a.append(node("span","mode-badge "+mode,MODE_LABELS[mode]));messagesEl.append(a);messagesEl.scrollTop=messagesEl.scrollHeight;}
async function refreshConversations(){const xs=await api("/api/conversations");conversationList.replaceChildren();xs.forEach(x=>{const b=node("button","conversation",x.title);b.addEventListener("click",()=>openConversation(x.id));conversationList.append(b);});}
async function newConversation(){const x=await api("/api/conversations",{method:"POST",body:JSON.stringify({title:"New conversation"})});activeConversation=x.id;messagesEl.replaceChildren();await refreshConversations();}
async function openConversation(id){activeConversation=id;const xs=await api("/api/conversations/"+encodeURIComponent(id)+"/messages");messagesEl.replaceChildren();if(!xs.length){const w=node("div","welcome");w.append(node("div","welcome-icon","A"),node("h2","","How can I help?"),node("p","","English, മലയാളം, Manglish — speak naturally. Engineering calculations and library search run locally; say 'help' to see what works offline."));messagesEl.append(w);}else xs.forEach(x=>addMessage(x.role,x.content,x.mode));await refreshConversations();}
function showError(e){errorEl.textContent=e.message||"Something went wrong.";}
$("new-chat").addEventListener("click",()=>newConversation().catch(showError));
$("chat-form").addEventListener("submit",async e=>{e.preventDefault();errorEl.textContent="";const message=input.value.trim();if(!message)return;if(!activeConversation)await newConversation();addMessage("user",message);input.value="";const send=$("send-button");send.disabled=true;send.textContent="Working…";privacyStatus.textContent="Checking local tools first…";try{const x=await api("/api/chat",{method:"POST",body:JSON.stringify({conversation_id:activeConversation,message,approve_external:approval.checked||sessionExternal.checked,approve_sensitive:sensitive.checked})});const memNote=x.execution?.memory_hits?" · "+x.execution.memory_hits+(x.execution.memory_hits===1?" memory":" memories"):"";privacyStatus.textContent=x.execution?.mode==="local_tools"?"Handled locally on this device · nothing sent out":x.privacy?.redacted_categories?.length?"Privacy inspection complete · redacted: "+x.privacy.redacted_categories.join(", ")+" · OpenAI"+memNote:"Privacy inspection complete · OpenAI"+memNote;addMessage("assistant",x.reply,x.execution?.mode);await refreshConversations();if(x.execution?.external)updateUsage();}catch(err){if(err.code==="sensitive_confirmation_required"){sensitive.focus();errorEl.textContent=err.message+" Confirm only if you consent, then send again.";}else{if(err.status===403)approval.focus();showError(err);}privacyStatus.textContent="Request stopped · no response received";}finally{send.disabled=false;send.textContent="Send ↑";approval.checked=false;sensitive.checked=false;input.focus();}});
async function loadMemories(){const xs=await api("/api/memories"),list=$("memory-list");list.replaceChildren();if(!xs.length)list.append(node("p","empty-state","No saved memories yet."));xs.forEach(x=>{const card=node("article","data-card");card.append(node("div","data-meta",x.category),node("p","data-content",x.content));const actions=node("div","data-actions"),edit=node("button","quiet-button","Edit"),del=node("button","quiet-button danger","Delete");edit.onclick=async()=>{const content=prompt("Edit memory",x.content);if(content?.trim()){await api("/api/memories/"+x.id,{method:"PUT",body:JSON.stringify({category:x.category,content:content.trim()})});await loadMemories();}};del.onclick=async()=>{if(confirm("Delete this memory?")){await api("/api/memories/"+x.id,{method:"DELETE"});await loadMemories();}};actions.append(edit,del);card.append(actions);list.append(card);});}
$("memory-form").onsubmit=async e=>{e.preventDefault();try{await api("/api/memories",{method:"POST",body:JSON.stringify({category:$("memory-category").value,content:$("memory-content").value.trim()})});$("memory-content").value="";await loadMemories();}catch(err){alert(err.message);}};
async function loadKnowledge(){const xs=await api("/api/knowledge"),list=$("knowledge-list");list.replaceChildren();if(!xs.length)list.append(node("p","empty-state","Your local library is empty."));xs.forEach(x=>{const card=node("article","data-card");card.append(node("strong","data-title",x.title),node("div","data-meta",x.source_name+" · "+x.content_length+" characters"));const actions=node("div","data-actions"),read=node("button","quiet-button","Read"),del=node("button","quiet-button danger","Delete");read.onclick=async()=>{const d=await api("/api/knowledge/"+x.id),dlg=node("dialog","document-dialog");dlg.append(node("h3","",d.title),node("pre","document-body",d.content));const close=node("button","quiet-button","Close");close.onclick=()=>dlg.close();dlg.append(close);document.body.append(dlg);dlg.showModal();dlg.onclose=()=>dlg.remove();};del.onclick=async()=>{if(confirm("Delete this local document?")){await api("/api/knowledge/"+x.id,{method:"DELETE"});await loadKnowledge();}};actions.append(read,del);card.append(actions);list.append(card);});}
$("knowledge-form").onsubmit=async e=>{e.preventDefault();try{await api("/api/knowledge",{method:"POST",body:JSON.stringify({title:$("knowledge-title").value.trim(),source_name:$("knowledge-source").value.trim(),content:$("knowledge-content").value.trim()})});$("knowledge-title").value="";$("knowledge-content").value="";await loadKnowledge();}catch(err){alert(err.message);}};
async function searchLocal(){const q=$("local-search").value.trim();if(q.length<2)return;const x=await api("/api/search?q="+encodeURIComponent(q)),list=$("search-results");list.replaceChildren();list.append(node("div","section-label","MEMORY MATCHES"));x.memories.forEach(m=>{const c=node("article","data-card");c.append(node("div","data-meta",m.category),node("p","data-content",m.content));list.append(c);});list.append(node("div","section-label","KNOWLEDGE MATCHES"));x.documents.forEach(d=>{const c=node("article","data-card");c.append(node("strong","data-title",d.title),node("div","data-meta",d.source_name),node("p","data-content",d.excerpt));list.append(c);});if(!x.memories.length&&!x.documents.length)list.append(node("p","empty-state","No local matches found."));}
$("search-button").onclick=()=>searchLocal().catch(showError);$("local-search").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();searchLocal().catch(showError);}};
document.querySelectorAll(".view-tab").forEach(t=>t.onclick=async()=>{document.querySelectorAll(".view-tab").forEach(x=>x.classList.toggle("active",x===t));document.querySelectorAll(".view").forEach(x=>x.classList.toggle("active",x.id===t.dataset.view+"-view"));if(t.dataset.view==="memory")await loadMemories().catch(showError);if(t.dataset.view==="knowledge")await loadKnowledge().catch(showError);});
const UNITS={_v:"V",_a:"A",_ohm:"Ω",_w:"W",_f:"F",_s:"s",_mah:"mAh",_ma:"mA",_hours:"h"};
function num(v){const n=parseFloat(v);return Number.isFinite(n)?n:undefined;}
function fmtScaled(v,u){for(const[f,p]of[[1e9,"G"],[1e6,"M"],[1e3,"k"],[1,""],[1e-3,"m"],[1e-6,"µ"],[1e-9,"n"],[1e-12,"p"]]){if(Math.abs(v)>=f||f===1e-12)return`${+(v/f).toPrecision(4)} ${p}${u}`;}}
function fmtOutputs(o){return Object.entries(o).map(([k,v])=>{const s=Object.keys(UNITS).find(x=>k.endsWith(x));const label=k.replace(/_(v|a|ohm|w|f|s|mah|ma|hours)$/,"").replace(/_/g," ");return `${label} = ${s&&typeof v==="number"?fmtScaled(v,UNITS[s]):v}`;}).join("; ");}
function renderCalc(out,x){out.textContent=["Formula: "+x.formula,"Result: "+fmtOutputs(x.outputs),...x.assumptions.map(a=>"Note: "+a),...(x.safety?["Safety: "+x.safety]:[])].join("\n");}
document.querySelectorAll(".calc-form").forEach(f=>f.addEventListener("submit",async e=>{e.preventDefault();const out=f.parentElement.querySelector(".calc-result");const tool=f.dataset.tool;const d=Object.fromEntries(new FormData(f).entries());try{let payload;
if(tool==="resistor_network"){const values=d.values.split(",").map(s=>parseFloat(s.trim())).filter(Number.isFinite);if(values.length<2)throw new Error("Enter at least two resistor values, comma-separated.");payload={tool:d.mode==="series"?"series_resistance":"parallel_resistance",inputs:{resistances:values}};}
else if(tool==="voltage_divider"){const vin=num(d.vin),r1=num(d.r1),r2=num(d.r2);if([vin,r1,r2].some(x=>x===undefined))throw new Error("Fill Vin, R1, and R2 with numbers.");payload={tool,inputs:{vin,r1,r2}};}
else if(tool==="led_resistor"){const supply=num(d.supply_voltage);if(supply===undefined)throw new Error("Enter the supply voltage.");const inputs={supply_voltage:supply};const vf=num(d.forward_voltage);if(vf!==undefined)inputs.forward_voltage=vf;const ma=num(d.forward_current_ma);if(ma!==undefined)inputs.forward_current=ma/1000;payload={tool,inputs};}
else if(tool==="rc_time_constant"){const r=num(d.resistance),uf=num(d.capacitance_uf);if(r===undefined||uf===undefined)throw new Error("Fill resistance and capacitance with numbers.");payload={tool,inputs:{resistance:r,capacitance:uf/1e6}};}
else if(tool==="battery_runtime"){const c=num(d.capacity_mah),l=num(d.load_ma);if(c===undefined||l===undefined)throw new Error("Fill capacity and load with numbers.");payload={tool,inputs:{capacity_mah:c,load_ma:l}};}
else{const inputs={};["voltage","current","resistance","power"].forEach(k=>{const n=num(d[k]);if(n!==undefined)inputs[k]=n;});payload={tool,inputs};}
const x=await api("/api/engineering",{method:"POST",body:JSON.stringify(payload)});renderCalc(out,x);}catch(err){out.textContent=err.message;}}));

const sessionExternal=$("session-external");
sessionExternal.checked=sessionStorage.getItem("albertSessionExternal")==="1";
sessionExternal.addEventListener("change",()=>sessionStorage.setItem("albertSessionExternal",sessionExternal.checked?"1":"0"));

let recorder=null,recordedChunks=[],recordingStream=null,lastAssistantReply="";
const recordButton=$("record-button"),stopButton=$("stop-button"),voiceState=$("voice-state"),voiceNote=$("voice-note");
function setVoiceState(label,active=false){voiceState.textContent=label;voiceState.classList.toggle("active",active);}
function releaseMicrophone(){if(recordingStream){recordingStream.getTracks().forEach(t=>t.stop());recordingStream=null;}}
recordButton.addEventListener("click",async()=>{
 try{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw new Error("This browser does not support microphone recording. You can type instead.");
  if(!$("approve-audio").checked)throw new Error("First tick the audio-processing consent box. No recording will be sent without it.");
  const stream=await navigator.mediaDevices.getUserMedia({audio:true});
  recordingStream=stream;recordedChunks=[];
  const preferred=["audio/webm;codecs=opus","audio/webm","audio/mp4"].find(t=>MediaRecorder.isTypeSupported(t));
  recorder=new MediaRecorder(stream,preferred?{mimeType:preferred}:{});
  recorder.ondataavailable=e=>{if(e.data&&e.data.size)recordedChunks.push(e.data);};
  recorder.onerror=()=>{releaseMicrophone();setVoiceState("MIC OFF");voiceNote.textContent="Recording failed. You can type your message instead.";};
  recorder.onstop=async()=>{
   releaseMicrophone();setVoiceState("MIC OFF");recordButton.disabled=false;stopButton.disabled=true;
   $("approve-audio").checked=false;
   const blob=new Blob(recordedChunks,{type:recorder.mimeType||"audio/webm"});recordedChunks=[];
   if(!blob.size){voiceNote.textContent="No audio captured. Try again.";return;}
   voiceNote.textContent="Sending this recording to OpenAI for transcription under your consent…";
   try{
    const data=new FormData();data.append("audio",blob,"albert-recording.webm");data.append("consent_external_audio","true");
    const response=await fetch("/api/voice/transcribe",{method:"POST",body:data});
    const result=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(typeof result.detail==="string"?result.detail:"Transcription failed.");
    input.value=(input.value.trim()?input.value.trim()+" ":"")+result.transcript;input.focus();
    voiceNote.textContent="Transcription ready. Review the text, then press Send when you choose. Recording not stored.";
   }catch(err){voiceNote.textContent=err.message||"Transcription failed. Recording not stored.";}
  };
  recorder.start();recordButton.disabled=true;stopButton.disabled=false;setVoiceState("RECORDING",true);
  voiceNote.textContent="Recording is active. Press Stop to finish; nothing is sent until recording stops.";
 }catch(err){releaseMicrophone();voiceNote.textContent=err.message||"Microphone unavailable.";}
});
stopButton.addEventListener("click",()=>{if(recorder&&recorder.state!=="inactive")recorder.stop();});
$("speak-last").addEventListener("click",()=>{
 if(!lastAssistantReply){voiceNote.textContent="There is no assistant reply to speak yet.";return;}
 if(!("speechSynthesis" in window)){voiceNote.textContent="Speech playback is unavailable in this browser.";return;}
 window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(lastAssistantReply);
 utterance.lang=/[\u0D00-\u0D7F]/.test(lastAssistantReply)?"ml-IN":"en-IN";
 utterance.onstart=()=>{voiceNote.textContent="Speaking with a voice installed in this browser. Audio stays on this device.";};
 utterance.onend=()=>{voiceNote.textContent="Speech playback finished.";};
 utterance.onerror=()=>{voiceNote.textContent="Browser speech playback failed. Text chat remains available.";};
 window.speechSynthesis.speak(utterance);
});
$("stop-speech").addEventListener("click",()=>{if("speechSynthesis" in window)window.speechSynthesis.cancel();voiceNote.textContent="Speech playback stopped.";});
window.addEventListener("pagehide",()=>{releaseMicrophone();if(recorder&&recorder.state!=="inactive")recorder.stop();if("speechSynthesis" in window)window.speechSynthesis.cancel();});

async function start(){const me=await api("/api/me").catch(e=>{if(e.status===401)return null;throw e;});if(me===null){$("login-overlay").hidden=false;return;}$("login-overlay").hidden=true;$("logout-button").hidden=!me.auth_enabled;const h=await api("/api/health");$("provider-status").textContent=h.api_key_configured?"Local tools on · OpenAI configured":"Local tools on · no OpenAI key";await updateUsage();await refreshConversations();const xs=await api("/api/conversations");if(xs.length)await openConversation(xs[0].id);else await newConversation();}
start().catch(showError);
