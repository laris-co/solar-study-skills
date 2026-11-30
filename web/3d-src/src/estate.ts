// PUBLIC BUILD: a synthetic housing-estate grid (identical lots, street axis 120 deg).
// It is NOT traced from imagery, so it does not reveal the real estate layout.
type Trace = [u:number,v:number,width:number,depth:number];
const rows: Trace[][] = [];
for (let r = -3; r <= 3; r++) {
  const v = 300 + r * 30 + (r > 0 ? 18 : 0);          // a lane between every two rows
  const row: Trace[] = [];
  for (let c = -4; c <= 5; c++) {
    const u = 260 + c * 34;
    if (r === 0 && c === 0) continue;                  // our house sits at the origin
    row.push([u, v, 22, 17]);
  }
  rows.push(row);
}
export const estateBoundary: [number,number][] = [[110,190],[450,190],[450,430],[110,430]];
const exterior: Trace[] = [];
export function estatePoint(u:number,v:number): [number,number] {
  const a=Math.PI/6,x=(u-260)*.60,z=(v-300)*.60;
  return [Math.cos(a)*x-Math.sin(a)*z,Math.sin(a)*x+Math.cos(a)*z];
}
export function inEstate(u:number,v:number) {
  return estateBoundary.reduce((inside,[x,y],i)=>{
    const [xj,yj]=estateBoundary[(i+estateBoundary.length-1)%estateBoundary.length];
    return ((y>v)!==(yj>v) && u<(xj-x)*(v-y)/(yj-y)+x) ? !inside : inside;
  },false);
}
export type EstateHouse = {id:string;x:number;z:number;bearing:number;width:number;depth:number;estate:boolean;mirror:boolean};
function footprint([u,v,w,d]:Trace): EstateHouse {
  const [x,z]=estatePoint(u,v),width=w*.60,depth=d*.60;
  // Side blocks flip with the lot orientation in the opposing rows. Local
  // exceptions come from the visible side returns in the z19 image.
  const mirror=Math.round((v-300)/30)%2!==0;
  return {id:`Roof ${u}–${v}`,x,z,bearing:120,width,depth,estate:inEstate(u,v),mirror};
}
export const estateHouses = [...rows.flat(),...exterior].map(footprint);
