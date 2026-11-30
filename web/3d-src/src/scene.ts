import {estateBoundary,estateHouses,estatePoint} from './estate.js';
import * as THREE from '../vendor/three.module.js';
import {OrbitControls} from '../vendor/OrbitControls.js';
import {direction,sunpos} from './model.js';
import {fromPixel,home,roofY,satellite,siteGroups,trees,type HipRoof,type SitePanel,type RoofLayout,type Mounting} from './site.js';
import type {Vector} from './types.js';

const DEG=Math.PI/180;
const target=new THREE.Vector3(0,2.25,0);
const sunOrigin=new THREE.Vector3(0,5.6,0);
const sunRadius=12.0;

function mesh(geometry: THREE.BufferGeometry,color: number,roughness=0.86) {
  const object=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({color,roughness}));
  object.castShadow=object.receiveShadow=true;
  return object;
}
function box(w:number,h:number,d:number,color:number) {
  return mesh(new THREE.BoxGeometry(w,h,d),color);
}
function place(object:THREE.Object3D,x:number,y:number,z:number) {
  object.position.set(x,y,z);return object;
}
function building(r:HipRoof,color:number,{featured=false,twoStorey=false,flat=false} = {}) {
  const g=new THREE.Group();
  const {hx,hz,eave,ridgeY,ridgeHalf}=r;
  g.add(place(box(hx*2-.38,eave,hz*2-.38,featured?0xd1d2cb:0xc3bcaa),0,eave/2,0));
  g.add(place(box(hx*2,.16,hz*2,0x807965),0,eave-.07,0));
  if (flat) {
    g.add(place(box(hx*2,.20,hz*2,color),0,eave-.10,0));
    const parapet = ridgeY - eave;
    for (const side of [-1,1]) {
      g.add(place(box(hx*2,parapet,.22,0xb3a992),0,eave+parapet/2,side*(hz-.11)));
      g.add(place(box(.22,parapet,hz*2-.44,0xb3a992),side*(hx-.11),eave+parapet/2,0));
    }
  } else {
    const vertices=[
      [-hx,eave,-hz],[hx,eave,-hz],[-ridgeHalf,ridgeY,0],[ridgeHalf,ridgeY,0],[-hx,eave,hz],[hx,eave,hz],
    ];
    const faces=[[0,3,1,0,2,3],[2,5,3,2,4,5],[0,4,2],[1,3,5]];
    const hip=new THREE.BufferGeometry();
    hip.setAttribute('position',new THREE.Float32BufferAttribute(faces.flat(2).flatMap(i=>vertices[i]),3));
    hip.computeVertexNormals();
    const roof=mesh(hip,color);
    roof.material.side=THREE.DoubleSide;
    g.add(roof);
  }
  if (twoStorey) {
    g.add(place(box(hx*2-.29,.10,hz*2-.29,0xab9e8e),0,3.28,0));
    for (const y of [1.8,4.7]) for (const v of [-.55,0,.55]) for (const side of [-1,1]) {
      g.add(place(box(1.3,1.05,.05,0x657883),v*hx,y,side*(hz-.17)));
      g.add(place(box(.05,1.05,1.3,0x657883),side*(hx-.17),y,v*hz));
    }
  }
  if(featured) {
    const courses: number[]=[];
    for(let t=.09;t<.99;t+=.085) {
      const x=THREE.MathUtils.lerp(hx,ridgeHalf,t),z=hz*(1-t),y=THREE.MathUtils.lerp(eave,ridgeY,t)+.014;
      courses.push(-x,y,z,x,y,z,-x,y,-z,x,y,-z);
    }
    const detail=new THREE.BufferGeometry().setAttribute('position',new THREE.Float32BufferAttribute(courses,3));
    g.add(new THREE.LineSegments(detail,new THREE.LineBasicMaterial({color:0x6e6556,transparent:true,opacity:.30})));
    g.add(place(box(ridgeHalf*2,.09,.14,0x8e826e),0,ridgeY,0));
    for(const x of [-4.2,-2.1,2.3,4.35]) {
      g.add(place(box(1.22,1.0,.07,0xefeee4),x,1.64,hz-.18));
      g.add(place(box(1.07,.85,.08,0x536b72),x,1.64,hz-.13));
      g.add(place(box(.055,.85,.09,0xcfd3cd),x,1.64,hz-.10));
    }
    g.add(place(box(.94,2.1,.1,0x665b4d),0,1.05,hz-.15));
  }
  return g;
}
function addPanel(g:THREE.Group,p:SitePanel) {
  const a=p.az*DEG,t=p.tilt*DEG;
  const normal=new THREE.Vector3(Math.sin(t)*Math.sin(a),Math.cos(t),-Math.sin(t)*Math.cos(a));
  const across=new THREE.Vector3(Math.cos(a),0,Math.sin(a));
  const along=across.clone().cross(normal);
  const panel=new THREE.Group();
  panel.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(across,normal,along));
  const frame=box(p.width,.048,p.length,0xbcc6cc);
  panel.add(frame);
  const cells=box(p.width-.045,.012,p.length-.045,0x182b47);
  cells.material.roughness=.39;
  panel.add(place(cells,0,.026,0));
  const grids:number[]=[];
  const rows=p.halfCut?24:6;
  const cols=p.halfCut?6:2;
  for(let k=1;k<rows;k++) {
    const z=p.length*(k/rows-.5);
    grids.push(-p.width/2+.03,.033,z,p.width/2-.03,.033,z);
  }
  for(let k=1;k<cols;k++) {
    const x=p.width*(k/cols-.5);
    grids.push(x,.033,-p.length/2+.03,x,.033,p.length/2-.03);
  }
  // The brighter center seam is inside one glass/module frame, not a second frame.
  if(p.halfCut) panel.add(place(box(p.width-.047,.002,.020,0xa2a9ad),0,.033,0));
  panel.add(new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position',
    new THREE.Float32BufferAttribute(grids,3)),new THREE.LineBasicMaterial({color:0x7492a4,transparent:true,opacity:.44})));
  g.add(place(panel,p.x,p.y,p.z));
  if(!p.rack) {
    for(const offset of [-.28,.28]) {
      const rail=box(p.width+.035,.036,.042,0x8f9ca4);
      panel.add(place(rail,0,-.049,offset*p.length));
      for(const side of [-.34,.34]) {
        const tip=new THREE.Vector3(side*p.width,-.066,offset*p.length).applyQuaternion(panel.quaternion).add(panel.position);
        const gap=tip.y-roofY(tip.x,tip.z);
        if(gap>.015) g.add(place(box(.045,gap,.065,0x6d777d),tip.x,tip.y-gap/2,tip.z));
      }
    }
  }
  if(p.rack) for(const [u,v] of [[-.3,-.27],[.3,.27]]) {
    const contact=new THREE.Vector3(p.x,p.y,p.z).addScaledVector(across,u*p.width).addScaledVector(along,v*p.length);
    const x=THREE.MathUtils.clamp(contact.x,-home.hx+.06,home.hx-.06);
    const base=roofY(x,contact.z);
    const foot=new THREE.Vector3(x,base,contact.z);
    const span=contact.clone().sub(foot);
    if(span.y>0) {
      const leg=box(.045,span.length(),.045,0x69757b);
      leg.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),span.clone().normalize());
      g.add(leg);leg.position.copy(foot).lerp(contact,.5);
    }
  }
}
function tree(height:number,r:number,i:number) {
  const g=new THREE.Group();
  g.add(place(mesh(new THREE.CylinderGeometry(.10,.21,height*.72,8),0x665d45),0,height*.36,0));
  for(const [j,dx,dz,dy] of [[0,0,0,0],[1,.53,.12,-.16],[2,-.48,.17,-.21],[3,.08,-.46,-.16]]) {
    const crown=mesh(new THREE.IcosahedronGeometry(1,2),[0x617f43,0x718d4f,0x577847,0x82975a][(i+j)%4]);
    crown.scale.set(r*(j===0?.83:.65),r*.63,r*(j===0?.83:.65));
    g.add(place(crown,dx*r,height-r*.64+dy*r,dz*r));
  }
  return g;
}
function dispose(group:THREE.Group) {
  group.traverse(obj=>{
    if(obj instanceof THREE.Mesh || obj instanceof THREE.Line) {
      obj.geometry.dispose();
      const materials:THREE.Material[]=Array.isArray(obj.material)?obj.material:[obj.material];
      materials.forEach(m=>m.dispose());
    }
  });
  group.removeFromParent();
}

export function createScene(container:HTMLElement) {
  const scene=new THREE.Scene();
  scene.background=new THREE.Color(0xb7dff6);
  const haze=new THREE.FogExp2(0xb7dff6,.0026);
  scene.fog=haze;
  const camera=new THREE.PerspectiveCamera(42,1,.1,1400);
  const renderer=new THREE.WebGLRenderer({antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  container.append(renderer.domElement);
  const controls=new OrbitControls(camera,renderer.domElement);
  controls.enableDamping=true;
  controls.minDistance=14;controls.maxDistance=980;controls.maxPolarAngle=Math.PI*.48;
  const compass=document.createElement('div');
  compass.className='compass';
  compass.setAttribute('aria-label','Projected true north');
  const needle=document.createElement('span');
  needle.textContent='↑';compass.append(needle);
  const north=document.createElement('b');
  north.textContent='N';compass.append(north);container.append(compass);

  const hemi=new THREE.HemisphereLight(0xf0f7ff,0xe4d6b7,1.32);
  const light=new THREE.DirectionalLight(0xfff3d9,2.15);
  light.castShadow=true;
  light.shadow.mapSize.set(4096,4096);
  const shadow=light.shadow.camera;
  shadow.left=shadow.bottom=-38;shadow.right=shadow.top=38;
  shadow.near=5;shadow.far=114;shadow.updateProjectionMatrix();
  light.shadow.normalBias=.045;light.shadow.bias=-.00016;
  scene.add(hemi,light,light.target);

  const size=satellite.size*satellite.metresPerPixel;
  // PUBLIC BUILD: no satellite imagery; a plain lawn/street ground.
  const [gx,gz]=[0,0];
  const imagery=new THREE.Mesh(new THREE.PlaneGeometry(size,size),new THREE.MeshLambertMaterial({color:0x8c9a6e}));
  imagery.rotation.x=-Math.PI/2;
  scene.add(place(imagery,gx,-.024,gz));
  const shadowPlane=new THREE.Mesh(new THREE.PlaneGeometry(size,size),new THREE.ShadowMaterial({opacity:.43,depthWrite:false}));
  shadowPlane.rotation.x=-Math.PI/2;shadowPlane.receiveShadow=true;
  scene.add(place(shadowPlane,gx,-.015,gz));

  const casters: THREE.Object3D[] = [];
  const [villageX,villageZ]=estatePoint(260,300);
  const villagePlane=new THREE.Mesh(new THREE.PlaneGeometry(1792*1.2,1792*1.2),new THREE.MeshLambertMaterial({color:0x7d8a62}));
  villagePlane.rotation.x=-Math.PI/2;
  scene.add(place(villagePlane,villageX+(896-855)*1.2,-.85,villageZ+(896-1006)*1.2));
  const outline = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(
    estateBoundary.map(([u,v])=>{const [x,z]=estatePoint(u,v);return new THREE.Vector3(x,.07,z);})
  ),new THREE.LineBasicMaterial({color:0xffdc82,depthTest:true}));
  outline.visible=false;scene.add(outline);
  const raycaster = new THREE.Raycaster();
  const houses=new Map<string,{root:THREE.Group;mirror:boolean}>();
  function estateMesh(mirror:boolean,featured=false) {
    const g=building(home,0xb2a18a,{featured});
    const x=(mirror?1:-1)*(home.hx+.07);
    g.add(place(box(1.55,3.55,5.6,0xecebe4),x,1.775,.20));
    g.add(place(box(1.67,.10,5.72,0x93908a),x,3.60,.20));
    for(const side of [-1,1]) {
      g.add(place(box(1.67,.24,.12,0xecebe4),x,3.70,.20+side*2.8));
      g.add(place(box(.12,.24,5.6,0xecebe4),x+side*.775,3.70,.20));
    }
    return g;
  }
  for(const h of estateHouses) {
    const root=new THREE.Group();
    root.rotation.y=-(h.bearing-90)*DEG;
    scene.add(place(root,h.x,0,h.z));
    casters.push(root);
    if(!h.estate) root.add(place(box(h.width,4.3,h.depth,0xb4afa3),0,2.15,0));
    else {
      houses.set(h.id,{root,mirror:h.mirror});
      root.add(estateMesh(h.mirror));
    }
  }
  for(const [i,[px,py,h,r]] of trees.entries()) {
    const [x,z]=fromPixel(px,py);
    const canopy = place(tree(h,r,i),x,0,z);
    scene.add(canopy);casters.push(canopy);
  }
  const plot=new THREE.Group();
  houses.set('Our house',{root:plot,mirror:false});
  plot.add(estateMesh(false,true));
  scene.add(plot);
  let panels=new THREE.Group();
  plot.add(panels);

  const disc=new THREE.Sprite(new THREE.SpriteMaterial({color:0xffffff,transparent:true,depthWrite:false}));
  const canvas=document.createElement('canvas');canvas.width=canvas.height=96;
  const ctx=canvas.getContext('2d');
  if(ctx) {
    const glow=ctx.createRadialGradient(48,48,18,48,48,47);
    glow.addColorStop(0,'#fff6bb');glow.addColorStop(.40,'#ffcf45');
    glow.addColorStop(.45,'rgba(255,187,30,.42)');glow.addColorStop(1,'rgba(255,187,30,0)');
    ctx.fillStyle=glow;ctx.fillRect(0,0,96,96);
    disc.material.map=new THREE.CanvasTexture(canvas);
    disc.material.map.colorSpace=THREE.SRGBColorSpace;
  }
  disc.scale.set(1.45,1.45,1);
  const lineGeometry=new THREE.BufferGeometry().setFromPoints([sunOrigin,sunOrigin]);
  const line=new THREE.Line(lineGeometry,new THREE.LineBasicMaterial({color:0xdc8808,transparent:true,opacity:.85}));
  const path=new THREE.Line(new THREE.BufferGeometry(),
    new THREE.LineBasicMaterial({color:0xffbd24,transparent:true,opacity:.55}));
  scene.add(disc,line,path);
  const MONTH_COLORS=[0x4a7bd1,0x5a9bd6,0x4fb3a9,0x7cc36a,0xc9c84a,0xe2563b,0xe0703c,0xd9a33f,0x9fc34f,0x58b8a0,0x5c8fd6,0x3d5fc4];
  const compare=new THREE.Group();scene.add(compare);
  const MONTH_TH=['ม.ค.','ก.พ.','มี.ค.','เม.ย.','พ.ค.','มิ.ย.','ก.ค.','ส.ค.','ก.ย.','ต.ค.','พ.ย.','ธ.ค.'];
  function labelSprite(text:string,color:number,at:THREE.Vector3,scale:number,wide=false){
    const c=document.createElement('canvas');c.width=wide?448:256;c.height=96;const g=c.getContext('2d')!;
    const hex='#'+color.toString(16).padStart(6,'0');
    g.fillStyle='rgba(16,22,18,.86)';g.beginPath();(g as CanvasRenderingContext2D).roundRect(6,10,c.width-12,76,38);g.fill();
    g.strokeStyle=hex;g.lineWidth=6;g.stroke();
    g.fillStyle='#ffffff';g.font='700 46px system-ui,sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(text,c.width/2,50);
    const tex=new THREE.CanvasTexture(c);tex.colorSpace=THREE.SRGBColorSpace;
    const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,transparent:true,depthTest:false,depthWrite:false,sizeAttenuation:false}));
    sp.scale.set(.034*scale*(c.width/96),.034*scale,1);  sp.position.copy(at);sp.renderOrder=10;return sp;  // fixed screen size
  }
  function clearCompare(){for(const c of [...compare.children]){(c as THREE.Mesh).geometry?.dispose();const m=(c as THREE.Mesh).material as THREE.SpriteMaterial;m?.map?.dispose();m?.dispose();compare.remove(c);}}
  function setCompare(months:number[],year:number,minute:number){
    clearCompare();
    // Months with (almost) the same sun declination share one path (Jan/Nov, Feb/Oct, Mar/Sep, Apr/Aug, May/Jul):
    // draw each path, but label each distinct path once, at both ends, with all its month names.
    const paths=months.map(mo=>{const day=new Date(year,mo-1,21),pts:THREE.Vector3[]=[];
      for(let m=0;m<1440;m+=4){const s=sunpos(day,m);if(s.alt<=0)continue;const v=direction(s.alt,s.az,0);
        pts.push(sunOrigin.clone().addScaledVector(new THREE.Vector3(v.x,v.y,v.z),sunRadius));}
      return {mo,day,pts,peak:pts.reduce((a,b)=>b.y>a.y?b:a,pts[0])};});
    const groups:{mos:number[];pts:THREE.Vector3[]}[]=[];
    for(const p of paths){
      compare.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(p.pts),new THREE.LineBasicMaterial({color:MONTH_COLORS[p.mo-1],transparent:true,opacity:.95})));
      const s=sunpos(p.day,minute);
      if(s.alt>0){const v=direction(s.alt,s.az,0);
        const dot=new THREE.Mesh(new THREE.SphereGeometry(.38,16,12),new THREE.MeshBasicMaterial({color:MONTH_COLORS[p.mo-1]}));
        dot.position.copy(sunOrigin).addScaledVector(new THREE.Vector3(v.x,v.y,v.z),sunRadius);compare.add(dot);}
      const g=groups.find(g=>g.pts.length&&p.peak&&g.pts.reduce((a,b)=>b.y>a.y?b:a,g.pts[0]).distanceTo(p.peak)<.6);
      if(g)g.mos.push(p.mo);else groups.push({mos:[p.mo],pts:p.pts});
    }
    // Label at 09:00 and 15:00, where the month paths are furthest apart (azimuth swings ~70 deg Jun -> Dec).
    const at=(mo:number,minute:number)=>{const s=sunpos(new Date(year,mo-1,21),minute);if(s.alt<=2)return null;const v=direction(s.alt,s.az,0);
      return sunOrigin.clone().addScaledVector(new THREE.Vector3(v.x,v.y,v.z),sunRadius).add(new THREE.Vector3(0,.45,0));};
    for(const g of groups){
      const text=g.mos.map(m=>MONTH_TH[m-1]).join(' / '),color=MONTH_COLORS[g.mos[0]-1],wide=g.mos.length>1;
      for(const minute of [540,900]){const p=at(g.mos[0],minute);if(p)compare.add(labelSprite(text,color,p,wide?1:.9,wide));}
    }
    schedule();
  }
  function shadeFor(sun:Vector){
    scene.updateMatrixWorld(true);
    const dir=new THREE.Vector3(sun.x,sun.y,sun.z);
    return siteGroups(lastPhoto,lastMount).map(group=>({group,shaded:sun.y<=0?group.panels.length:group.panels.filter(panel=>{
      const center=panels.localToWorld(new THREE.Vector3(panel.x,panel.y,panel.z));
      raycaster.set(center,dir);return raycaster.intersectObjects(casters,true).length>0;}).length}));
  }
  let lastPhoto:RoofLayout='birthday',lastMount:Mounting={standOffCm:12,tilt:25};

  let frame=0,panelKey='',currentDate='';
  function schedule() {
    if(frame) return;
    frame=requestAnimationFrame(()=>{
      frame=0;
      controls.update();
      const base=controls.target.clone().project(camera);
      const tip=controls.target.clone().add(new THREE.Vector3(0,0,-3)).project(camera);
      const dx=(tip.x-base.x)*container.clientWidth;
      const dy=-(tip.y-base.y)*container.clientHeight;
      needle.style.transform=`rotate(${Math.atan2(dx,-dy)/DEG}deg)`;
      renderer.render(scene,camera);
    });
  }
  function setShadowExtent(extent:number) {
    shadow.left=shadow.bottom=-extent;shadow.right=shadow.top=extent;
    shadow.near=.5;shadow.far=extent*4+160;shadow.updateProjectionMatrix();
  }
  let overviewMode=false, solarVector=new THREE.Vector3(0,1,0);
  function positionSun() {
    light.target.position.copy(overviewMode?controls.target:new THREE.Vector3());
    light.position.copy(light.target.position).addScaledVector(solarVector,overviewMode?285:90);
  }
  function reset() {
    overviewMode=false;haze.density=.0026;outline.visible=false;setShadowExtent(38);
    const distance=container.clientWidth<700?33:24;
    camera.position.set(-distance*.82,distance+2,distance*.70);
    controls.target.copy(target);positionSun();controls.update();schedule();
  }
  function estateView() {
    overviewMode=true;haze.density=.00052;outline.visible=true;setShadowExtent(183);
    const [x,z]=estatePoint(409,290);
    controls.target.set(x,1,z);
    const distance=Math.min(850,415/Math.min(1,camera.aspect));
    camera.position.set(x-distance*.03,distance,z+distance*.24);
    positionSun();controls.update();schedule();
  }
  controls.addEventListener('change',schedule);
  const observer=new ResizeObserver(()=>{
    const w=Math.max(1,container.clientWidth),h=Math.max(1,container.clientHeight);
    renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();schedule();
  });
  observer.observe(container);
  reset();

  // Only the house rotates. Satellite, neighbours, north, and solar vectors stay geographic.
  function update({photo,heading,sun,daylight,date,mount}:{photo:RoofLayout;heading:number;sun:Vector;daylight:boolean;date:Date;mount:Mounting}) {
    const groups=siteGroups(photo,mount);lastPhoto=photo;lastMount=mount;
    const key=`${photo}/${mount.standOffCm}/${mount.tilt}`;
    if(key!==panelKey) {
      dispose(panels);panels=new THREE.Group();plot.add(panels);
      for(const group of groups) for(const panel of group.panels) addPanel(panels,panel);
      panelKey=key;
    }
    plot.rotation.y=-heading*DEG;
    const solar=new THREE.Vector3(sun.x,sun.y,sun.z);
    light.visible=disc.visible=line.visible=daylight;
    light.intensity=daylight?1.75+Math.max(0,solar.y)*.52:0;
    hemi.intensity=daylight?1.28:.75;
    solarVector.copy(solar);positionSun();
    disc.position.copy(sunOrigin).addScaledVector(solar,sunRadius);
    lineGeometry.attributes.position.setXYZ(1,disc.position.x,disc.position.y,disc.position.z);
    lineGeometry.attributes.position.needsUpdate=true;lineGeometry.computeBoundingSphere();
    const stamp=date.toDateString();
    if(stamp!==currentDate) {
      const points=[];
      for(let minute=0; minute<1440; minute+=4) {
        const s=sunpos(date,minute);
        if(s.alt<=0) continue;
        const v=direction(s.alt,s.az,0);
        points.push(sunOrigin.clone().addScaledVector(new THREE.Vector3(v.x,v.y,v.z),sunRadius));
      }
      path.geometry.dispose();path.geometry=new THREE.BufferGeometry().setFromPoints(points);
      currentDate=stamp;
    }
    schedule();
    scene.updateMatrixWorld(true);
    return groups.map(group => ({
      group,
      shaded: daylight ? group.panels.filter(panel => {
        const center = panels.localToWorld(new THREE.Vector3(panel.x,panel.y,panel.z));
        raycaster.set(center,solar);
        return raycaster.intersectObjects(casters,true).length>0;
      }).length : 0,
    }));
  }
  let press: {x:number;y:number}|undefined;
  const picker=new THREE.Raycaster();
  let highlight:THREE.BoxHelper|undefined;
  function mark(root:THREE.Group) {
    if(highlight){scene.remove(highlight);highlight.dispose();}
    highlight=new THREE.BoxHelper(root,0xffcb53);
    scene.add(highlight);schedule();
  }
  let onPick: ((id:string,mirror:boolean)=>void)|undefined;
  renderer.domElement.addEventListener('pointerdown',e=>{
    press=e.button===0?{x:e.clientX,y:e.clientY}:undefined;
  });
  renderer.domElement.addEventListener('pointerup',e=>{
    if(!press || Math.hypot(e.clientX-press.x,e.clientY-press.y)>5) return;
    press=undefined;
    const rect=renderer.domElement.getBoundingClientRect();
    picker.setFromCamera(new THREE.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),camera);
    const rows=[...houses];
    const hit=picker.intersectObjects(rows.map(([,row])=>row.root),true)[0];
    if(!hit) return;
    let root:THREE.Object3D|null=hit.object;
    while(root && root.parent!==scene) root=root.parent;
    const match=rows.find(([,row])=>row.root===root);
    if(match) {mark(match[1].root);onPick?.(match[0],match[1].mirror);}
  });
  function birthdayCamera() {
    const camera=new THREE.PerspectiveCamera();
    const p=new THREE.Matrix4().set(
      23.4468013,1.5130166,-6.3770284,472.3125440,
      -3.0382379,-18.5456028,15.0580664,333.6101337,
      -.0068908,-.0023647,-.0146921,1.0135259,
      0,0,0,1);
    // Pixel projection from the photographed roof landmarks, relative to the
    // house. Convert the 960×540 image coordinates into WebGL clip space.
    const projection=new THREE.Matrix4().set(
      2/960,0,-1,0, 0,-2/540,1,0, 0,0,1,-.12, 0,0,1,0
    ).multiply(p).multiply(new THREE.Matrix4().makeRotationY(-plot.rotation.y));
    const origin=new THREE.Vector3().applyMatrix4(p.clone().invert()).applyAxisAngle(
      new THREE.Vector3(0,1,0),plot.rotation.y);
    camera.position.copy(origin);camera.updateMatrixWorld(true);
    camera.projectionMatrix.copy(projection).multiply(camera.matrixWorld);
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    return camera;
  }
  function captureBirthday():string {
    const oldSize=renderer.getSize(new THREE.Vector2());
    const oldRatio=renderer.getPixelRatio();
    const visibility=[disc.visible,line.visible,path.visible];
    disc.visible=line.visible=path.visible=false;
    renderer.setPixelRatio(1);renderer.setSize(960,540,false);
    renderer.render(scene,birthdayCamera());
    const png=renderer.domElement.toDataURL('image/png');
    [disc.visible,line.visible,path.visible]=visibility;
    renderer.setPixelRatio(oldRatio);renderer.setSize(oldSize.x,oldSize.y,false);schedule();
    return png;
  }
  return {update,reset,estateView,captureBirthday,setCompare,shadeFor,onHousePick(fn:(id:string,mirror:boolean)=>void){onPick=fn;}};
}
