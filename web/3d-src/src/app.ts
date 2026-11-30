import {birthdayModule,birthdayMount,birthdaySystem} from './site.js';
import {direction, sunpos} from './model.js';
import {createScene} from './scene.js';
import {mountSunControls} from './components/sun-controls.js';
import {renderShade} from './components/shade.js';

function element(id: string): HTMLElement {
  const result = document.getElementById(id);
  if (!result) throw new Error(`Missing solar study element: ${id}`);
  return result;
}
const viewport = element('viewport');
const indicators = element('indicators');
const sunInfo = element('sunInfo');
const configuration = element('configuration');
let view: ReturnType<typeof createScene> | undefined;

try {
  view = createScene(viewport);
} catch (error) {
  viewport.textContent = '3D view unavailable: enable WebGL in this browser. Shade and comparison remain active.';
  console.warn('Unable to initialize the solar study viewport', error);
}

const standOff = element('standoff');
const tilt = element('tilt');
if (!(standOff instanceof HTMLInputElement && tilt instanceof HTMLInputElement)) {
  throw new Error('Missing mounting controls');
}
tilt.value=String(Math.round(birthdayMount.tilt*10)/10);
const proof = new URLSearchParams(location.search).has('birthday-proof');
const proofDate = element('date'), proofTime = element('time');
if(proof && proofDate instanceof HTMLInputElement && proofTime instanceof HTMLInputElement) {
  proofDate.value='2024-04-22';proofTime.value='1020';
}
const mountValue=(input:HTMLInputElement,fallback:number)=> Number.isFinite(input.valueAsNumber)
  ? Math.min(Number(input.max),Math.max(Number(input.min),input.valueAsNumber)) : fallback;
const repaint = mountSunControls(element('study'), ({date,time,heading,photo}) => {
  const {alt,az} = sunpos(date,time);
  const sun = direction(alt,az,0);
  const daylight = alt > 0;
  const results = view?.update({photo,heading,sun,daylight,date,mount:{standOffCm:mountValue(standOff,birthdayMount.standOffCm),tilt:mountValue(tilt,birthdayMount.tilt)}});
  sunInfo.textContent = `${daylight ? 'Sun up' : 'Below horizon'} · ${alt.toFixed(1)}° alt · ${az.toFixed(0)}° az`;
  configuration.textContent = photo === 'birthday' ? `Birthday 2024-04-22 · A + B · ${birthdaySystem.modules} × ${birthdayModule.watts} W = ${birthdaySystem.kwp} kWp · ${birthdaySystem.area.toFixed(1)} m² of modules` : photo === 1 ? 'Photo 1 · Six-panel raised street rack' : 'Photo 2 · Two racks on the left hip';
  if (results) renderShade(indicators, results, daylight);
  else indicators.textContent = 'Live shade estimates require the 3D scene.';
});
element('reset').onclick = () => view?.reset();

// Month compare: click months to add/remove; every selected month's sun path is drawn at once,
// the last clicked month drives the scene, and the table compares all of them at the same clock time.
const MONTHS=['ม.ค.','ก.พ.','มี.ค.','เม.ย.','พ.ค.','มิ.ย.','ก.ค.','ส.ค.','ก.ย.','ต.ค.','พ.ย.','ธ.ค.'];
const MC=['#4a7bd1','#5a9bd6','#4fb3a9','#7cc36a','#c9c84a','#e2563b','#e0703c','#d9a33f','#9fc34f','#58b8a0','#5c8fd6','#3d5fc4'];
const strip=element('months'),table=element('compare-table');
const picked=new Set<number>();let mainMonth=0;
const dateInput=element('date') as HTMLInputElement, timeInput=element('time') as HTMLInputElement;
strip.innerHTML=MONTHS.map((m,i)=>`<button data-m="${i+1}" style="--mc:${MC[i]}" aria-pressed="false">${m}</button>`).join('')+'<button class="all" data-m="13">ทั้งหมด</button><button class="clear" data-m="0">ล้าง</button>';
const dayLength=(d:Date)=>{let up=0;for(let m=0;m<1440;m+=5)if(sunpos(d,m).alt>0)up+=5;return up/60;};
function refreshCompare(){
  const year=Number(dateInput.value.slice(0,4))||2026, minute=timeInput.valueAsNumber;
  for(const b of strip.querySelectorAll<HTMLButtonElement>('button[data-m]')){const m=Number(b.dataset.m);
    b.setAttribute('aria-pressed',String(picked.has(m)));b.classList.toggle('main',m===mainMonth);}
  const months=[...picked].sort((a,b)=>a-b);
  view?.setCompare(months,year,minute);
  if(!months.length){table.replaceChildren();return;}
  const hh=String(Math.floor(minute/60)).padStart(2,'0')+':'+String(minute%60).padStart(2,'0');
  const rows=months.map(m=>{const d=new Date(year,m-1,21),{alt,az}=sunpos(d,minute),sh=view?.shadeFor(direction(alt,az,0))??[];
    const cell=(g:{group:{panels:unknown[]};shaded:number}|undefined)=>!g?'-':alt<=0?'กลางคืน':`${g.shaded}/${g.group.panels.length}`;
    return `<tr><td><i style="background:${MC[m-1]}"></i>${MONTHS[m-1]}</td><td>${alt>0?alt.toFixed(0)+'°':'—'}</td><td>${az.toFixed(0)}°</td><td>${cell(sh[0])}</td><td>${cell(sh[1])}</td><td>${dayLength(d).toFixed(1)} ชม.</td></tr>`;}).join('');
  table.innerHTML=`<table><thead><tr><th>วันที่ 21 · ${hh}</th><th>สูง</th><th>ทิศ</th><th>A ในเงา</th><th>B ในเงา</th><th>แดด</th></tr></thead><tbody>${rows}</tbody></table>`;
}
strip.onclick=e=>{const b=(e.target as HTMLElement).closest('button');if(!b)return;const m=Number(b.dataset.m);
  if(m===0){picked.clear();mainMonth=0;refreshCompare();return;}
  if(m===13){for(let i=1;i<=12;i++)picked.add(i);if(!mainMonth)mainMonth=new Date().getMonth()+1;refreshCompare();return;}
  if(picked.has(m)&&m===mainMonth){picked.delete(m);mainMonth=[...picked].at(-1)??0;}
  else{picked.add(m);mainMonth=m;dateInput.value=`${dateInput.value.slice(0,4)||'2026'}-${String(m).padStart(2,'0')}-21`;dateInput.dispatchEvent(new Event('input'));}
  refreshCompare();};
timeInput.addEventListener('input',refreshCompare);
dateInput.addEventListener('input',()=>{if(picked.size)refreshCompare();});
const playBtn=element('play');new MutationObserver(()=>{if(picked.size)refreshCompare();}).observe(element('timeOut'),{childList:true});
void playBtn;
// start with all 12 sun paths drawn (Nat 2026-11-30 "default start all"); "ล้าง" clears them.
for(let i=1;i<=12;i++)picked.add(i);mainMonth=new Date().getMonth()+1;refreshCompare();

element('estate').onclick = () => view?.estateView();
standOff.oninput=tilt.oninput=repaint;
element('mount-reset').onclick=()=>{
  standOff.value=String(birthdayMount.standOffCm);
  tilt.value=String(Math.round(birthdayMount.tilt*10)/10);
  repaint();
};
view?.onHousePick((id,mirror)=>{
  const selection=element('house-selection');
  selection.textContent=id+' · estate hip + side block'+(mirror?' (mirrored)':'');
  selection.hidden=false;
});
if(proof) {
  const capture=element('proof-capture');
  capture.hidden=false;
  capture.onclick=()=>{
    const png=view?.captureBirthday();
    if(!png) return;
    const img=document.createElement('img');img.id='proof-image';img.src=png;img.alt='Calibrated birthday roof render';
    element('proof-image').replaceWith(img);
  };
}
const fullscreen = element('fullscreen');
fullscreen.onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await element('study').requestFullscreen();
  } catch {
    fullscreen.textContent = 'Fullscreen unavailable';
  }
};
document.addEventListener('fullscreenchange', () => {
  fullscreen.textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
  fullscreen.setAttribute('aria-pressed', String(Boolean(document.fullscreenElement)));
});
