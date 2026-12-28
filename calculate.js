"use strict";
// Calendar arithmetic uses ISO dates in UTC. The reference date is always Korean.
const iso = d => d.toISOString().slice(0,10);
const valid = s => /^\d{4}-\d\d-\d\d$/.test(s) && +s.slice(0,4)>0 &&
  Number.isFinite(Date.parse(s)) && iso(new Date(s)) === s;
const step = (s,n) => {
  const d = new Date(s);
  const day = d.getUTCDate();
  d.setUTCDate(1);
  d.setUTCMonth(d.getUTCMonth()+n);
  const last = new Date(d); last.setUTCMonth(last.getUTCMonth()+1,0);
  d.setUTCDate(Math.min(day,last.getUTCDate()));
  return iso(d);
};
function origin(label, start) {
  if (!label) return null;
  if (label > start.slice(0,label.length)) throw Error("제조일이 받은 날보다 늦어요.");
  let d = label;
  if (/^\d{4}$/.test(d)) d+="-12-31";
  if (/^\d{4}-\d\d$/.test(d) && valid(d+"-01")) {
    const end = new Date(d+"-01"); end.setUTCMonth(end.getUTCMonth()+1,0);
    d=iso(end);
  }
  if (!valid(d)) throw Error("제조일은 2022, 2022-11 또는 2022-11-05처럼 적어 주세요.");
  return d;
}
function compute(p, rules, today) {
  const item=rules.품목[p.item], start=p.delivered || p.bought;
  if(!item || !valid(start) || !valid(p.bought) || start<p.bought || start>today)
    throw Error("구입일과 받은 날을 확인해 주세요.");
  if(!/^(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})$/.test(p.price))
    throw Error("가격은 원 단위 숫자로 적어 주세요.");
  const price=Number(p.price.replaceAll(",",""));
  if(!price) throw Error("산 값은 0원보다 커야 해요.");
  const partYears=Math.max(item.부품년,Number(p.parts||0));
  const wy=Math.max(item.보증년,Number(p.warranty||0));
  const life=12*partYears, warranty=step(start,wy*12);
  const made=origin((p.made||"").trim().replace(/[./]/g,"-"),start);
  const end=made && step(made,life), days=end && (Date.parse(end)-Date.parse(today))/86400000;
  let months=(Number(today.slice(0,4))-Number(start.slice(0,4)))*12+
    Number(today.slice(5,7))-Number(start.slice(5,7));
  if (step(start,months)>today) months--;
  let reason="", amount=null;
  if(p.status!=="부품 없음") reason=p.status==="수리 가능"?"수리비와 수리 후 보증기간을 먼저 확인해 보세요.":"서비스센터에 수리 가능 여부와 부품 재고를 먼저 확인해 보세요.";
  else if(!made) reason="제조일을 확인해 주세요. 산 날만으로는 부품보유기간을 알 수 없어요.";
  else if(days<0) reason="예상 기한이 지났어요. 보증서에 더 긴 부품보유기간이 있는지 확인해 보세요.";
  else if(p.bought<rules.과거기준검토일) reason="개정 전 구매한 제품이에요. 적용 기준을 1372에 확인하세요.";
  else if(p.fault) reason="고장 원인을 확인해 주세요. 소비자 과실이라면 수리비가 발생할 수 있어요.";
  else if(today<=warranty) amount=price;
  else {
    const rate=100*Math.max(0,life-months)+rules.가산율퍼센트*life;
    amount=Number(BigInt(price)*BigInt(rate)/BigInt(100*life));
  }
  return {price,life,months,end,days,warranty,wy,partYears,reason,amount,
          core:item.핵심부품, coreEnd:item.핵심보증년 && step(start,item.핵심보증년*12)};
}
function calendar(item,end) {
  const dt = s => s.replaceAll("-","");
  const next=iso(new Date(Date.parse(end)+86400000));
  return ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Fixday//KR//KO","BEGIN:VEVENT",
    "UID:"+crypto.randomUUID()+"@fixday.local","DTSTAMP:"+new Date().toISOString().replace(/[-:]/g,"").replace(/\.\d+Z/,"Z"),
    "DTSTART;VALUE=DATE:"+dt(end),"DTEND;VALUE=DATE:"+dt(next),"SUMMARY:"+item+" 부품보유 예상 만료일",
    "BEGIN:VALARM","TRIGGER:-P30D","ACTION:DISPLAY","DESCRIPTION:부품 재고 확인",
    "END:VALARM","END:VEVENT","END:VCALENDAR",""].join("\r\n");
}
if(typeof module!=="undefined") module.exports={compute,calendar};
else {
  const form=document.querySelector("#calc"), result=document.querySelector("#result");
  const methods=result.querySelector("details").cloneNode(true);
  const rules=JSON.parse(document.querySelector("#criteria").textContent);
  const paths=JSON.parse(document.querySelector("#paths").textContent);
  const root=new URL(".",document.currentScript.src);
  const today=()=>iso(new Date(Date.now()+9*3600000));
  const won=n=>n.toLocaleString("ko-KR");
  const dot=s=>s.replaceAll("-",".");
  const elem=(tag,text="",cls="")=>{
    const n=document.createElement(tag); n.textContent=text; n.className=cls; return n;
  };
  function pair(parent,key,value,cls=""){
    const row=elem("div","",cls);
    row.append(elem("dt",key),elem("dd",value)); parent.append(row);
  }
  function show(p,r,date){
    const sheet=elem("article","","receipt"), top=elem("div","","row");
    const name=[p.brand.trim(),p.item].filter(Boolean).join(" ");
    top.append(elem("strong","내 수리 접수증"),elem("time",date));
    const head=elem("div","","row");
    head.append(elem("h2",name),elem("span","참고용","stamp"));
    sheet.append(top,elem("div","","dash"),head);
    let request="해당 모델의 제조일과 부품보유기간, 수리 가능 여부를 확인해 주세요. 부품이 없다면 사유와 교환·환급 기준을 서면으로 부탁드립니다.";
    if(p.status==="수리 가능") request="부품비 포함 견적, 무상수리 대상 여부와 수리 후 보증기간을 알려 주세요.";
    if(r.amount!==null) {
      const price=elem("div",won(r.amount),"amount");
      price.append(elem("em","원"));
      const inWarranty=date<=r.warranty;
      sheet.append(elem("div","제조사에 요청해 볼 금액","muted"),price,
        elem("p",inWarranty?"완제품 보증기간 안이라 교환 또는 구입가 환급을 요청할 수 있어요.":
          won(r.price)+"원 × "+Math.max(0,r.life-r.months)+"/"+r.life+" + 구입가의 "+rules.가산율퍼센트+"%","formula"),
        elem("p","받은 날부터 "+r.months+"개월 사용 · 내용연수 "+r.life+"개월","help"));
      request="정상 사용 중 고장이 발생했고 부품이 없어 수리가 어렵다고 안내받았습니다. 제조 표시 "+p.made+
        " 기준으로 부품보유 예상 기한은 "+r.end+"입니다. 소비자분쟁해결기준 별표 Ⅱ 5. ① 5)에 따라 "+
        (inWarranty?"제품 교환 또는 구입가 환급":"정액 감가상각 잔액에 구입가의 "+rules.가산율퍼센트+"%를 더한 환급")+
        "을 검토해 주세요. 예상 환급액은 "+won(r.amount)+"원입니다. 적용 기준과 처리 절차를 서면으로 부탁드립니다.";
    } else sheet.append(elem("h3","먼저 확인해 주세요"),elem("p",r.reason));
    const dl=elem("dl");
    pair(dl,"구입일",p.bought);
    pair(dl,"완제품 보증 "+r.wy+"년",dot(r.warranty)+"까지");
    pair(dl,"부품보유 "+r.partYears+"년",r.end?dot(r.end)+"까지":"제조일 필요");
    if(r.end)pair(dl,"부품보유 예상 기한",r.days<0?"기한 지남":r.days===0?"오늘까지":r.days+"일 남음","highlight");
    sheet.append(elem("div","","dash"),dl);
    if(r.core)sheet.append(elem("p","핵심부품 "+r.core+(r.coreEnd?" 무상수리 기준은 "+dot(r.coreEnd)+"까지예요.":""),"help"));
    sheet.append(elem("p","정상 사용 중 하자에 대한 합의·권고 기준이에요. 제조사 보증서에 더 긴 기간이 있는지 확인하세요.","help"),methods);
    if(r.end && r.days>=0){
      const button=elem("button","기한을 달력에 저장하기 ↓","secondary");
      button.onclick=()=>{
        const a=elem("a");
        a.href=URL.createObjectURL(new Blob([calendar(p.item,r.end)],{type:"text/calendar;charset=utf-8"}));
        a.download="parts-"+r.end+".ics";document.body.append(a);a.click();a.remove();
        setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      };
      sheet.append(button);
    }
    const section=elem("section","","letter"), msg=elem("p","안녕하세요. "+p.bought+"에 "+won(r.price)+"원에 구입한 "+name+" 수리 건으로 문의드립니다. "+request);
    msg.id="letter";
    const copy=elem("button","문의 글 복사하기","secondary");copy.dataset.copy="letter";
    const help=elem("p","해결이 어렵다면 구입 증빙과 접수 내역을 준비하고 ","help"), tel=elem("a","1372");
    tel.href="tel:1372";help.append(tel,"로 전화하세요. 통화료는 발신자 부담이에요.");
    section.append(elem("h2","제조사에 보낼 글"),msg,copy,help);
    result.replaceChildren(sheet,section);
  }
  let serial=0;
  async function updateEvidence(item) {
    const id=++serial;
    const old=document.querySelector(".research");
    if(old.dataset.item===item) return;
    old.replaceChildren(elem("p","관련 답변을 불러오는 중이에요."));old.dataset.item="";
    const url=new URL("items/"+paths[item]+"/",root);
    try{
      const res=await fetch(url,{signal:AbortSignal.timeout(6000)});
      if(!res.ok)throw Error();
      const block=new DOMParser().parseFromString(await res.text(),"text/html").querySelector(".research");
      if(block?.dataset.item!==item)throw Error();
      if(id===serial)old.replaceWith(block);
    }catch{
      if(id===serial){
        const link=elem("a",item+" 페이지에서 다시 확인하기");link.href=url;
        old.replaceChildren(elem("p","AI 답변을 불러오지 못했어요. 계산 결과는 그대로 이용할 수 있어요."),link);
      }
    }
  }
  form.onsubmit=event=>{
    event.preventDefault();
    const p=Object.fromEntries(new FormData(form));
    try{const date=today();show(p,compute(p,rules,date),date);updateEvidence(p.item);}
    catch(e){const alert=elem("section",e.message);alert.setAttribute("role","alert");result.replaceChildren(alert);}
    result.focus({preventScroll:true});result.scrollIntoView({block:"start"});
  };
  form.querySelectorAll("input[type=date]").forEach(input=>input.max=today());
  form.querySelector(".primary").disabled=false;
}
