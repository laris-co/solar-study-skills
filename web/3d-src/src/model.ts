import type {GroupId, Obstacle, PanelGroup, Photo, Vector} from './types.js';
// NOAA routine reused from ../sun-shadow.html; exact site coordinates and equation of time exposed.
const LAT=19.0,LON=99.0,TZ=7,R=Math.PI/180;
export function sunpos(date: Date,min: number){ // date: Date (y,m,d), min: minutes local
  const y=date.getFullYear(),m=date.getMonth()+1,d=date.getDate();
  const a=Math.floor((14-m)/12),yy=y+4800-a,mm=m+12*a-3;
  const jdn=d+Math.floor((153*mm+2)/5)+365*yy+Math.floor(yy/4)-Math.floor(yy/100)+Math.floor(yy/400)-32045;
  const jd=jdn-0.5+(min-TZ*60)/1440, T=(jd-2451545)/36525;
  const L0=(280.46646+T*(36000.76983+T*0.0003032))%360;
  const M=357.52911+T*(35999.05029-0.0001537*T);
  const e=0.016708634-T*(0.000042037+0.0000001267*T);
  const C=Math.sin(M*R)*(1.914602-T*(0.004817+0.000014*T))+Math.sin(2*M*R)*(0.019993-0.000101*T)+Math.sin(3*M*R)*0.000289;
  const tl=L0+C, om=125.04-1934.136*T, lam=tl-0.00569-0.00478*Math.sin(om*R);
  const eps0=23+(26+(21.448-T*(46.815+T*(0.00059-T*0.001813)))/60)/60;
  const eps=eps0+0.00256*Math.cos(om*R);
  const dec=Math.asin(Math.sin(eps*R)*Math.sin(lam*R))/R;
  const yv=Math.tan(eps*R/2)**2;
  const eqt=4/R*(yv*Math.sin(2*L0*R)-2*e*Math.sin(M*R)+4*e*yv*Math.sin(M*R)*Math.cos(2*L0*R)-0.5*yv*yv*Math.sin(4*L0*R)-1.25*e*e*Math.sin(2*M*R));
  const ts=((min+eqt+4*LON-60*TZ)%1440+1440)%1440;
  let ha=ts/4-180;
  const cz=Math.sin(LAT*R)*Math.sin(dec*R)+Math.cos(LAT*R)*Math.cos(dec*R)*Math.cos(ha*R);
  const zen=Math.acos(Math.max(-1,Math.min(1,cz)))/R, alt=90-zen;
  let az=Math.acos(Math.max(-1,Math.min(1,(Math.sin(LAT*R)*cz-Math.sin(dec*R))/(Math.cos(LAT*R)*Math.sin(zen*R)))))/R;
  az = ha>0 ? (az+180)%360 : (540-az)%360;
  return {alt,az,dec,eqt};
}
export function solarNoon(date: Date) {
  let noon = 720;
  for(let i=0;i<3;i++) noon=720-4*LON+60*TZ-sunpos(date,noon).eqt;
  return noon;
}
export function direction(alt: number,az: number,heading: number): Vector {
  const a=(az-heading)*R, h=alt*R;
  return {x:Math.cos(h)*Math.sin(a),y:Math.sin(h),z:-Math.cos(h)*Math.cos(a)};
}

const slope=Math.tan(18*R);
export const roof={hx:14,hz:7,eave:4,ridgeHalf:7,ridgeY:4+7*slope,tilt:18};
function array(id: GroupId,label: string,color: string,cols: number,rows: number,cx: number,cy: number,cz: number,az: number,tilt=18): PanelGroup {
  const a=az*R,t=tilt*R,panels=[];
  for(let r=0;r<rows;r++) for(let c=0;c<cols;c++) {
    const across=(c-(cols-1)/2)*1.16, down=(r-(rows-1)/2)*1.82;
    panels.push({x:cx+across*Math.cos(a)+down*Math.cos(t)*Math.sin(a),
      y:cy-down*Math.sin(t), z:cz+across*Math.sin(a)-down*Math.cos(t)*Math.cos(a),az,tilt});
  }
  return {id,label,color,panels,normal:direction(90-tilt,az,0)};
}
const main=[array('A','A · Centre, short','#288b94',3,2,-4.4,4+3.1*slope+.12,3.9,180),
  array('B','B · Centre, long','#476dc4',7,2,2.1,4+3.1*slope+.12,3.9,180)];
const configurations={1:[...main,array('R','R · Street rack','#cd8541',6,1,0,5.75,-5.7,180,22)],
  2:[...main,array('L1','L1 · Left, four wide','#9664ac',4,2,-12,4+2*slope+.65,-2.1,270),
    array('L2','L2 · Left, three wide','#c26e54',3,2,-12,4+2*slope+.65,2.2,270)]};
export const groups=(photo: Photo)=>configurations[photo];
let lastHeading: number | undefined;
let blocks: Obstacle[] = [];
export function obstacles(heading: number): readonly Obstacle[] {
  if(heading===lastHeading) return blocks;
  lastHeading=heading;
  const east=direction(0,90,heading);
  blocks=[
    {type:'east',x:east.x*23,y:4.5,z:east.z*23,w:8,h:9,d:8},
    {type:'front',x:-3,y:3,z:-35,w:12,h:6,d:7},
    {type:'back',x:3,y:2.6,z:35,w:13,h:5.2,d:7},
    {type:'tree',x:-17,y:6.5,z:-1,w:4,h:7,d:5},
    {type:'tree',x:16.7,y:7.5,z:4,w:4.3,h:8,d:4.5}
  ];
  return blocks;
}
// Ray / axis-aligned box slab test; distances measured forward from a panel centre.
export function blocked(p: Vector,v: Vector,b: Obstacle) {
  let near=0,far=Infinity;
  for(const [axis,size] of axes) {
    const delta=b[axis]-p[axis], half=b[size]/2;
    if(Math.abs(v[axis])<1e-9) {if(Math.abs(delta)>half) return false;continue;}
    const t1=(delta-half)/v[axis], t2=(delta+half)/v[axis];
    near=Math.max(near,Math.min(t1,t2)); far=Math.min(far,Math.max(t1,t2));
    if(far<near) return false;
  }
  return far>0;
}
const axes: ReadonlyArray<[keyof Vector, 'w' | 'h' | 'd']> = [['x','w'],['y','h'],['z','d']];
export function shadeCount(group: PanelGroup,sun: Vector,blocks: readonly Obstacle[]) {
  return group.panels.reduce((n,p)=>n+Number(blocks.some(b=>blocked(p,sun,b))),0);
}
// Relative direct-beam power only, not kW. Fixed atmospheric attenuation, equal panel weights.
export function simulate(date: Date,minute: number,photo: Photo,heading: number) {
  const {alt,az}=sunpos(date,minute);
  if(alt<=0) return 0;
  const v=direction(alt,az,heading), bs=obstacles(heading);
  const beam=Math.exp(-.14/Math.max(.01,v.y));
  let sum=0;
  for(const g of groups(photo)) {
    const n=g.normal,inc=Math.max(0,n.x*v.x+n.y*v.y+n.z*v.z);
    if(inc>0) sum+=(g.panels.length-shadeCount(g,v,bs))*inc;
  }
  return beam*sum;
}
