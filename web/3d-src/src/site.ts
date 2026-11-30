import type {GroupId, Panel, Photo} from './types.js';

export type RoofLayout = Photo | 'birthday';

export const satellite = {size: 1280, metresPerPixel: .30, homeX: 606, homeY: 696, bearing: 30};
export function fromPixel(px: number, py: number) {
  return [(px - satellite.homeX) * satellite.metresPerPixel, (py - satellite.homeY) * satellite.metresPerPixel] as const;
}

export type HipRoof = {hx: number; hz: number; eave: number; ridgeY: number; ridgeHalf: number};
export const home: HipRoof = {hx: 6.4, hz: 5.55, eave: 3, ridgeY: 5.60, ridgeHalf: 1.70};
export const trees = [
  [556,691,5.6,2.45], [545,654,6.8,2.6], [637,706,8.0,2.75],
  [657,750,5.8,2.1], [601,769,6.8,2.5], [548,736,5.5,2.4],
  [522,756,6.5,3.0], [568,658,5.3,1.6], [677,684,5.1,1.5],
  [615,641,5.0,2.2], [533,706,6.2,2.4], [474,733,6.0,3.3],
];
export function roofY(x: number, z: number) {
  return home.eave + (home.ridgeY - home.eave) *
    Math.max(0, Math.min(1 - Math.abs(z)/home.hz, (home.hx-Math.abs(x))/(home.hx-home.ridgeHalf)));
}

export const roofPitch = Math.atan2(home.ridgeY-home.eave,home.hz)*180/Math.PI;
export type Mounting = {standOffCm:number; tilt:number};
export const birthdayMount:Mounting={standOffCm:12,tilt:roofPitch};

export const birthdayModule = {width:1.13,length:2.28,watts:580};
const birthdayCounts = {A:3,B:7};
const modules = birthdayCounts.A+birthdayCounts.B;
export const birthdaySystem = {
  modules,
  kwp:modules*birthdayModule.watts/1000,
  area:modules*birthdayModule.width*birthdayModule.length,
};
export type SitePanel = Panel & {width: number; length: number; rack: boolean; halfCut: boolean};
export type ArrayLayout = {id: GroupId; label: string; panels: SitePanel[]};

function array(id: GroupId,label: string,cols: number,rows: number,
  cx: number, cz: number, az: number, tilt: number, width: number, length: number,
  rackHeight = 0): ArrayLayout {
  const panels: SitePanel[] = [];
  const a=az*Math.PI/180, t=tilt*Math.PI/180;
  for (let row=0; row<rows; row++) for (let col=0; col<cols; col++) {
    const u=(col-(cols-1)/2)*(width+.045), v=(row-(rows-1)/2)*(length+.045);
    const x=cx+u*Math.cos(a)+v*Math.cos(t)*Math.sin(a);
    const z=cz+u*Math.sin(a)-v*Math.cos(t)*Math.cos(a);
    panels.push({x,z,y:rackHeight ? rackHeight-v*Math.sin(t) : roofY(x,z)+.075,az,tilt,width,length,rack:rackHeight>0,halfCut:false});
  }
  return {id,label,panels};
}
// Front slope corners and array edges were traced in the 2024-04-22 photo
// and mapped back onto the shared roof plane. Keep both group centres; the
// apparent second row is the central seam of a single full-length module.
export function siteGroups(photo: RoofLayout, mount:Mounting=birthdayMount): ArrayLayout[] {
  const main=[
    array('A','A · Upper centre slope',birthdayCounts.A,1,.09,1.52,180,roofPitch,birthdayModule.width,birthdayModule.length),
    array('B','B · Lower centre slope',birthdayCounts.B,1,0,4.25,180,roofPitch,birthdayModule.width,birthdayModule.length),
  ].map(group=>({...group,panels:group.panels.map(panel=>({
    ...panel,halfCut:true,y:roofY(panel.x,panel.z)+.024+Math.max(mount.standOffCm/100,
      .025+panel.length/2*Math.abs(Math.sin((mount.tilt-roofPitch)*Math.PI/180))/Math.cos(roofPitch*Math.PI/180)),
    tilt:mount.tilt,
  }))}));
  if (photo === 'birthday') return main;
  return photo===1 ? [...main,array('R','R · Street rack',6,1,0,-4.10,0,22,1.1,1.75,4.47)] : [
    ...main,
    array('L1','L1 · Left, four wide',4,2,-5.22,-1.83,270,28,1.02,1.35,4.48),
    array('L2','L2 · Left, three wide',3,2,-5.22,2.11,270,28,1.02,1.35,4.48),
  ];
}
