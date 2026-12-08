// Run: node tests/record-model.test.cjs
const fs=require("node:fs");
const path=require("node:path");
function runChecks(html){
 const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
 const elements={};
 for(const [,id] of html.matchAll(/\bid="([^"]+)"/g)){
  elements[id]={id,value:"",innerHTML:"",textContent:"",checked:false,hidden:false,disabled:false,clientWidth:1000,style:{setProperty(){}},events:{},addEventListener(k,fn){this.events[k]=fn;},setAttribute(){},querySelectorAll(){return [];},focus(){}};
 }
 elements["class-custom"].value="1組";elements["blank-count"].value="30";elements.mirror.checked=true;
 const document={getElementById(id){if(!elements[id])throw Error("Missing element: "+id);return elements[id];},documentElement:{style:{setProperty(){}}}};
 let prints=0;const window={addEventListener(){},print(){prints++;}};
 let confirmResult=true;const api=new Function("document","window","clearTimeout","setTimeout","confirm",script+"\nreturn {items,papers,state,parseRoster,paginate,makePlan,escapeHtml,render,getPlan:()=>plan};")(document,window,()=>{},fn=>{fn();return 1;},()=>confirmResult);
 const cases=[];
 function check(name,condition){if(!condition)throw Error("FAIL "+name);cases.push(name);}
 const {items,papers,parseRoster,makePlan}=api;
 check("8 official items",items.length===8);
 check("15 recording columns",items.reduce((n,i)=>n+i.cols.length,0)===15);
 check("upper body and reach attempts",items.find(i=>i.id==="situp").cols.length===1&&items.find(i=>i.id==="reach").cols.length===2);
 check("initial default blank roster",api.getPlan().length===1&&api.getPlan()[0].entries.length===30&&api.getPlan()[0].entries.every(e=>!e.name));
 check("default print enabled",!elements["print-button"].disabled);
 check("plain text",parseRoster("田中 花子\r\n\r\n佐藤 太郎").entries.length===2);
 check("Excel TSV and original number",parseRoster("出席番号\t氏名\t性別\n12\t山田 花子\t女").entries[0].number==="12");
 check("CSV quoted name",parseRoster('番号,氏名\n3,"Smith, Jane"').entries[0].name==="Smith, Jane");
 check("header column lookup",parseRoster("学年,氏名,番号\n1,鈴木,5").entries[0].number==="5");
 check("duplicate names and numbers",parseRoster("1,山田\n1,山田").duplicateNames===1&&parseRoster("1,山田\n1,山田").duplicateNumbers===1);
 check("HTML safety",api.escapeHtml('<img src=x onerror="x">').includes("&lt;img"));
 const sample=Array.from({length:41},(_,i)=>({name:"児童"+(i+1),number:String(i+1)}));
 check("B4 normal pagination",makePlan(sample,"class",[],papers.b4,"standard").map(p=>p.entries.length).join(",")==="30,11");
 check("B4 compact pagination",makePlan(sample,"class",[],papers.b4,"compact").map(p=>p.entries.length).join(",")==="40,1");
 check("A4 compact pagination",makePlan(sample,"class",[],papers.a4,"compact").map(p=>p.entries.length).join(",")==="30,11");
 check("A3 compact 41 on one",makePlan(sample,"class",[],papers.a3,"compact").length===1);
 check("long name rows",makePlan([{name:"長".repeat(60),number:"1"}],"class",[],papers.b4,"standard")[0].rowHeight===18);
 check("long name cards",makePlan([{name:"長".repeat(60),number:"1"}],"individual",[],papers.a4,"standard")[0].capacity===2);
 check("long header pagination",makePlan(sample,"class",[],papers.b4,"standard",true)[0].capacity===28);
 elements.roster.value=sample.map(e=>e.name).join("\n");api.render();
 check("render 41 pupils across two sheets",api.getPlan().length===2&&elements.pages.innerHTML.includes("児童41"));
 elements.average.checked=true;api.render();
 check("class summary only last sheet",(elements.pages.innerHTML.match(/学級集計（全員）/g)||[]).length===1);
 api.state.mode="station";api.state.selected=["grip","run"];api.render();
 check("station mode four pages",api.getPlan().length===4&&elements.pages.innerHTML.includes("50m走 記録用紙"));
 api.state.selected=[];api.render();check("no selection prevents printing",elements["print-button"].disabled&&api.getPlan().length===0);
 api.state.mode="individual";api.render();check("individual mode 41 names",api.getPlan().length===11&&elements.pages.innerHTML.includes("個人記録カード")&&(elements.pages.innerHTML.match(/class="student-card"/g)||[]).length===41);
 elements.roster.value='<img src=x onerror="x">';api.render();check("roster markup escaped in render",!elements.pages.innerHTML.includes("<img src=x")&&elements.pages.innerHTML.includes("&lt;img"));
 elements.roster.value=Array.from({length:301},(_,i)=>"児童"+i).join("\n");api.render();check("overflow blocks print",elements["print-button"].disabled);
 elements.roster.value="";elements["blank-count"].value="0";api.render();check("invalid blank count blocks print",elements["print-button"].disabled);
 elements["blank-count"].value="1";api.render();elements["print-button"].events.click();check("print invokes browser only with valid plan",prints===1);
 check("3 artifact previews",["class","station","individual"].every(mode=>elements["sample-"+mode].innerHTML.includes("mini-sheet")));
 check("distinct preview examples",elements["sample-class"].innerHTML!==elements["sample-station"].innerHTML&&elements["sample-individual"].innerHTML.includes("mini-cards"));
 api.state.mode="class";api.state.paper="b4";elements.roster.value="児童A\n児童B";api.render();
 check("print label includes output scope",elements["print-button"].textContent.includes("2人分")&&elements["print-button"].textContent.includes("B4"));
 confirmResult=false;elements.clear.events.click();check("cancel clear preserves roster",elements.roster.value==="児童A\n児童B");
 confirmResult=true;elements.clear.events.click();check("confirmed clear removes roster",elements.roster.value===""&&!elements["undo-clear"].hidden);
 elements["undo-clear"].events.click();check("undo restores roster",elements.roster.value==="児童A\n児童B"&&elements["undo-clear"].hidden);
 elements.clear.events.click();elements.roster.value="児童C";elements.roster.events.input();check("new input discards old undo",elements["undo-clear"].hidden&&elements.roster.value==="児童C");
 api.state.mode="station";api.state.selected=[];api.render();check("disabled print explains remedy",elements["print-button"].disabled&&elements["print-reason"].textContent.includes("種目を1つ以上"));
 api.state.selected=["run"];api.render();check("valid print clears explanation",!elements["print-button"].disabled&&elements["print-reason"].textContent==="");
 check("entry cards use visible action wording",["学級全員の記録用紙を作る","測定場所ごとの記録用紙を作る","児童一人ひとりの記録カードを作る"].every(x=>html.includes(x)));
 return cases;
}
const cases=runChecks(fs.readFileSync(path.join(__dirname,"..","index.html"),"utf8"));
console.log(cases.length+" checks passed");
for(const c of cases)console.log("PASS "+c);
