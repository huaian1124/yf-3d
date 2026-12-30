import * as T from "three";
import {lakeshore} from "./shore.js";
import {EffectComposer} from "three/addons/postprocessing/EffectComposer.js";
import {RenderPass} from "three/addons/postprocessing/RenderPass.js";
import {GTAOPass} from "three/addons/postprocessing/GTAOPass.js";
import {SMAAPass} from "three/addons/postprocessing/SMAAPass.js";
import {OutputPass} from "three/addons/postprocessing/OutputPass.js";
import {mergeGeometries} from "three/addons/utils/BufferGeometryUtils.js";

// 使用固定种子的微纹理，视频逐帧渲染时保持纹理相位。
function surface(wood){
  const canvas=document.createElement("canvas");
  canvas.width=canvas.height=512;
  const ctx=canvas.getContext("2d"),pixels=ctx.createImageData(512,512);
  let seed=73;
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
  for(let y=0;y<512;y++){
    for(let x=0;x<512;x++){
      const a=x*Math.PI/256, b=y*Math.PI/256, wave=b*36+2*Math.sin(a+3*b)+Math.cos(a*2+6*b);
      const v=wood?236+9*Math.cos(wave)+4*Math.cos(wave*3)+12*(random()-.5):
                    233+25*(random()-.5)+7*Math.sin(a*128)*Math.sin(b*128);
      const i=4*(y*512+x);
      pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=v;pixels.data[i+3]=255;
    }
  }
  ctx.putImageData(pixels,0,0);
  const map=new T.CanvasTexture(canvas);
  map.wrapS=map.wrapT=T.RepeatWrapping;
  map.colorSpace=T.SRGBColorSpace;
  map.anisotropy=4;
  return map;
}

// 房间内的静态物件按外观合批。原始 GLB 仍保留每个网格。
export async function walk(renderer,scene,model,room){
  const canvas=renderer.domElement, $=id=>document.getElementById(id);
  const [w,d]=room.size, radius=room.radius;
  const camera=new T.PerspectiveCamera(58,1,.035,80);
  const controls={},diffusers={};
  if(room.switches){
    for(const [name,cfg] of Object.entries(room.observe.lamps)){
      for(const id of cfg.fixtures)diffusers[id]=name;
    }
  }
  const groups=new Map(),grain=surface(true),linen=surface(false);
  const lodge=!!room.annex,shore=room.shore;
  let weather,elapsed=0,lastShadow=-1;
  const door=new T.Group(),sash=new T.Group(),blinds=[];
  scene.add(door,sash);
  model.updateMatrixWorld();
  model.traverse(n=>{
    if(n.isLight)n.visible=false;
    if(!n.isMesh)return;
    if(shore&&/^(shore|headland|pane|slider)_/.test(n.name))return;
    if(diffusers[n.name]){
      const m=n.material=n.material.clone();
      m.color.setRGB(.42,.32,.18);m.emissive.setRGB(.92,.53,.2);m.emissiveIntensity=0;
      const ctrl=controls[diffusers[n.name]]??={};
      (ctrl.shades??=[]).push(m);
      return;
    }
    if(room.switches&&/^(key|pilot|spring)_/.test(n.name)){
      const [kind,key]=n.name.split("_");
      (controls[key]??={})[kind]=n;
      n.visible=kind!=="pilot";
      return;
    }
    if(room.lookout&&n.name==="binding_822"){
      // 静态封面与 UE 使用同一组支点，给亚像素接触处补充局部遮蔽。
      const cover=n.material=n.material.clone();
      cover.color.setRGB(.28,.079,.034);
      cover.onBeforeCompile=shader=>{
        shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>",`
          #include <color_fragment>
          vec2 p=(cameraPosition-(vec4(vViewPosition,0.)*viewMatrix).xyz).xz*100.+vec2(32.,74.);
          vec2 book=abs(vec2(.978148*p.x-.207912*p.y,.207912*p.x+.978148*p.y));
          float ed=min(19.-book.x,14.-book.y);
          float imprint=1.-smoothstep(.018,.046+fwidth(ed),min(abs(ed-.84),abs(ed-1.06)));
          vec2 rim=vec2(abs(p.x)-3.4,p.y-5.6),tip=vec2(abs(p.x)-5.4,p.y+7.8);
          float ao=.47*exp(-dot(rim*rim,vec2(1.5625,12.96)))+.45*exp(-dot(tip*tip,vec2(6.25,2.56)))+.16*exp(-dot(rim,rim)*.19);
          diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.5,.26,.094),imprint)*(1.-ao);
        `);
      };
      return;
    }
    if(room.lookout&&n.name.startsWith("cape_")){
      const geometry=n.geometry, pos=geometry.getAttribute("position"), colors=[];
      for(let i=0;i<pos.count;i++){
        const x=pos.getX(i),z=pos.getZ(i),h=pos.getY(i);
        const dry=T.MathUtils.smoothstep(h,-.65,.7);
        const tone=.7+.19*Math.sin(x*.73+z*.49)+.12*Math.cos(x*.54-z*1.8);
        colors.push((1-dry)*.41+dry*.09*tone,(1-dry)*.33+dry*.17*tone,(1-dry)*.25+dry*.085*tone);
      }
      geometry.setAttribute("color",new T.Float32BufferAttribute(colors,3));
      n.material=n.material.clone();
      n.material.color.setRGB(1,1,1);n.material.vertexColors=true;
    }
    const m=n.material;
    const wood=m.userData.bob_shader==="wood";
    if(m.map)m.map.anisotropy=4;
    if(!m.map&&(wood||/^(rug|sofa)_/.test(n.name))){
      const pos=n.geometry.getAttribute("position"),uv=[];
      for(let i=0;i<pos.count;i++){
        const x=pos.getX(i),y=pos.getY(i),z=pos.getZ(i);
        uv.push(wood?(x+.23*y)/1.9:2*(x+.4*y),wood?(z+.45*y):2*(z+y));
      }
      n.geometry.setAttribute("uv",new T.Float32BufferAttribute(uv,2));
      m.map=wood?grain:linen;
    }
    n.castShadow=n.receiveShadow=true;
    const k=[m.color.getHex(),m.roughness,m.metalness,m.emissive.getHex(),m.map?.uuid,m.normalMap?.uuid,m.emissiveIntensity,!!n.geometry.attributes.color,m.transmission].join("/");
    if(!groups.has(k))groups.set(k,[]);
    groups.get(k).push(n);
  });
  if(lodge){
    for(const [key,batch] of groups){
      groups.set(key,batch.filter(n=>{
        if(/^(entry|doorstrip)_/.test(n.name)){door.attach(n);return false}
        if(n.name.startsWith("sash_")){sash.attach(n);return false}
        if(n.name.startsWith("blind_")){
          n.geometry.computeBoundingBox();
          const pivot=n.geometry.boundingBox.getCenter(new T.Vector3());
          n.geometry.translate(-pivot.x,-pivot.y,-pivot.z);
          n.position.copy(pivot);
          blinds.push({n,pivot});
          return false;
        }
        return true;
      }));
    }
  }
  // 固定家具与光源只需绘制一次阴影。对照测试使用相同机位和分辨率。
  const baseline=location.hash==="#baseline";
  if(!baseline){
    for(const batch of groups.values()){
      if(batch.length<2)continue;
      const merged=mergeGeometries(batch.map(n=>n.geometry.clone().applyMatrix4(n.matrixWorld)));
      if(!merged)continue;
      const node=new T.Mesh(merged,batch[0].material);
      node.castShadow=node.receiveShadow=true;
      scene.add(node);
      for(const old of batch)old.removeFromParent();
    }
    renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.needsUpdate=true;
  }
  renderer.setPixelRatio(1);
  renderer.toneMappingExposure=1.12;
  scene.background=new T.Color(0xe1eced);
  const sun=new T.DirectionalLight(0xffe4c1,3.7);
  sun.position.set(-9,5.6,4.4);
  sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-6,right:6,top:5,bottom:-5,near:.1,far:23});
  if(shore){
    sun.target.position.set(-w/2-2.4,0,0);scene.add(sun.target);
    Object.assign(sun.shadow.camera,{left:-10,right:10,top:8,bottom:-8,far:36});
  }
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.mapSize.set(2048,2048);
  sun.shadow.bias=-.00018;
  sun.shadow.normalBias=.012;
  const lamp=new T.PointLight(0xffce83,5,3.8);
  let readingOn=true;
  lamp.position.set(room.lamp[0],room.lamp[2],-room.lamp[1]);
  const hemi=new T.HemisphereLight(0xfff8eb,0xe5c8b8,1.55);
  scene.add(sun,lamp,hemi);
  let composer,ssao,clock=15,cycling=false,opening=false,raised=false,sliding=false,lift=0;
  if(lodge){
    const sky=await new T.TextureLoader().loadAsync("data:image/jpeg;base64,"+$("sky").textContent);
    sky.mapping=T.EquirectangularReflectionMapping;
    sky.colorSpace=T.SRGBColorSpace;
    scene.background=scene.environment=sky;
    scene.backgroundRotation.y=scene.environmentRotation.y=195*Math.PI/180;
    scene.fog=new T.FogExp2(shore?0xb6c4cf:0xe2c7a4,shore?.009:.022);
    const hall=new T.PointLight(0xffce8f,7,5);
    hall.position.set(0,2.28,d/2+1.62);
    scene.add(hall);
    const buffer=new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType,samples:4});
    composer=new EffectComposer(renderer,buffer);
    composer.addPass(new RenderPass(scene,camera));
    ssao=new GTAOPass(scene,camera,512,512,{}, {radius:.38,thickness:.22,samples:8,scale:1.4},{samples:8,radius:5});
    ssao.blendIntensity=.82;
    composer.addPass(ssao);
    if(shore){
      weather=lakeshore(scene,model,room,camera,composer,ssao);
      $("weather").hidden=false;
      $("sash").textContent="开露台门";
    }
    composer.addPass(new OutputPass());
    composer.addPass(new SMAAPass());
    renderer.info.autoReset=false;
    document.querySelector("aside").hidden=false;
    document.querySelector("header b").textContent="湖畔书房";
    document.title="湖畔书房 · YF 3D";
    $("door").onclick=()=>{
      if(opening&&Math.abs(y+d/2+.17)<.55){$("door").textContent="请退离门口";return}
      opening=!opening;
      $("door").textContent=opening?"关门":"开门";
    };
    $("sash").onclick=()=>{
      if(shore)play(false);
      if(shore&&sliding&&Math.abs(x+w/2+.12)<.43){$("sash").textContent="请退离门口";return}
      sliding=!sliding;$("sash").textContent=shore?(sliding?"关露台门":"开露台门"):(sliding?"关窗":"开窗");
    };
    $("shade").onclick=()=>{raised=!raised;$("shade").textContent=raised?"放帘":"收帘"};
    $("cycle").onclick=()=>{cycling=!cycling;$("cycle").textContent=cycling?"暂停时间":"昼夜循环"};
    $("hour").oninput=()=>{cycling=false;$("cycle").textContent="昼夜循环";clock=Number($("hour").value);light()};
  }
  function light(){
    const sunHeight=Math.sin((clock-6)*Math.PI/12);
    const day=T.MathUtils.smoothstep(sunHeight,-.12,.24);
    const warm=1-T.MathUtils.smoothstep(sunHeight,0,.9);
    sun.position.set(13*Math.cos((clock-6)*Math.PI/12),Math.max(1,7.2*sunHeight),4.1);
    if(shore)sun.position.x+=sun.target.position.x;
    sun.color.setRGB(1,1-.62*warm,.87-.68*warm);
    sun.intensity=day*4.1;
    hemi.color.setHex(0xaac9ff).lerp(new T.Color(0xffeedc),day);
    hemi.intensity=.23+day*.72+(shore?.14*(1-day):0);
    scene.backgroundIntensity=(shore?.018+.06*(1-day):.018)+day*1.5;
    scene.environmentIntensity=.1+day*.4;
    if(!room.switches)lamp.intensity=readingOn?2.2+9*(1-day):0;
    renderer.toneMappingExposure=1.17;
    renderer.shadowMap.needsUpdate=true;
    $("hour").value=clock;
    $("clock").textContent=String(Math.floor(clock)).padStart(2,"0")+":"+String(Math.floor(clock*60)%60).padStart(2,"0");
    dirty=true;
  }
  // 柔和接触阴影补足家具下方的环境遮蔽。
  const pad=document.createElement("canvas");
  pad.width=pad.height=128;
  const ctx=pad.getContext("2d"),g=ctx.createRadialGradient(64,64,0,64,64,64);
  g.addColorStop(0,"#180f09ac");g.addColorStop(.56,"#180f0950");g.addColorStop(1,"#180f0900");
  ctx.fillStyle=g;ctx.fillRect(0,0,128,128);
  const ao=new T.MeshBasicMaterial({map:new T.CanvasTexture(pad),transparent:true,depthWrite:false});
  for(const [name,[l,f,r,t]] of Object.entries(room.bounds)){
    const plane=new T.Mesh(new T.PlaneGeometry((r-l)*1.42,(t-f)*1.42),ao);
    plane.rotation.x=-Math.PI/2;
    plane.position.set((l+r)/2,name==="table"?.016:.002,-(f+t)/2);
    scene.add(plane);
  }

  let x,y,yaw,pitch,phase=0,auto=false,dirty=true,stats=false,exporting=false;
  const keys=new Set(),path=room.path;
  function pose(t){
    const u=t*t*(3-2*t);
    x=T.MathUtils.lerp(path[0][0],path[1][0],u);
    y=T.MathUtils.lerp(path[0][1],path[1][1],u);
    const [a,b,c]=room.target;
    yaw=Math.atan2(a-x,b-y);
    pitch=Math.atan2(c-room.eye,Math.hypot(a-x,b-y));
  }
  let guideFocus=null;
  function route(t){
    if(room.trail&&!exporting){
      const {points,views}=room.trail,sec=t*points.at(-1)[0];
      const i=Math.max(1,points.findIndex(p=>p[0]>=sec));
      const a=points[i-1],b=points[i],k=T.MathUtils.smoothstep(sec,a[0],b[0]);
      const f=(sec-a[0])/(b[0]-a[0]),vel=room.trail.velocity;
      const value=j=>T.MathUtils.lerp(a[j],b[j],k)+f*(1-f)*(b[0]-a[0])*
        ((1-f)*vel[i-1][j-1]-f*vel[i][j-1]);
      x=value(1)/100;y=-value(2)/100;
      yaw=T.MathUtils.degToRad(value(3)+90);pitch=T.MathUtils.degToRad(value(4));
      if(!sliding){sliding=true;$("sash").textContent="关露台门"}
      guideFocus(views.find(([lo,hi])=>sec>=lo&&sec<hi),sec);
      return;
    }
    const u=T.MathUtils.smoothstep(t,0,1);
    const dist=w/2+shore.length-1.25;
    x=.65-dist*(.24*t+.76*u);
    y=path[0][1]*(1-T.MathUtils.smoothstep(x*-1,-.65,w/2-.4));
    yaw=T.MathUtils.lerp(-.14,-1.58,T.MathUtils.smoothstep(-x,-.48,w/2+.27));
    pitch=-.085-.12*Math.sin(t*Math.PI);
    sash.position.z=shore.opening*T.MathUtils.smoothstep(-x,.55,w/2-.45);
    sliding=sash.position.z>0;
    $("sash").textContent=sliding?"关露台门":"开露台门";
  }
  function free(a,b){
    if(shore&&a< -w/2+radius){
      const out=-a-w/2;
      if(out<.24+radius)return sliding&&sash.position.z>=shore.opening-.03&&Math.abs(b)<shore.opening/2-radius;
      if(out<2.70-radius)return Math.abs(b)<d/2-radius-.08;
      if(room.lookout){
        if(a<=-31.55+radius)return false;
        if(a> -21.8-radius)return Math.abs(b)<.82-radius;
        if(Math.abs(b)>=3.07-radius)return false;
        if(Math.abs(a+26.7)<1.14+radius&&Math.abs(b)>2.23-radius)return false;
        return !(a< -30.5+radius&&Math.abs(b+1.72)<.19+radius);
      }
      return out<shore.length-radius&&Math.abs(b)<shore.half_width-radius-.16;
    }
    if(lodge&&b< -d/2+radius){
      if(Math.abs(a)>w/2-radius||b< -d/2-room.annex+radius)return false;
      if(b> -d/2-.28-radius)return opening&&door.position.x>1.27&&Math.abs(a-.65)<.63-radius;
      return !(Math.abs(a)<1.05+radius&&b< -d/2-2.24+radius);
    }
    return Math.abs(a)<=w/2-radius && Math.abs(b)<=d/2-radius &&
      !Object.values(room.bounds).some(([l,f,r,t])=>a>l-radius&&a<r+radius&&b>f-radius&&b<t+radius);
  }
  function move(dt){
    const down=(a,b)=>Number(keys.has(a)||keys.has(b));
    const front=down("KeyW","ArrowUp")-down("KeyS","ArrowDown");
    const side=down("KeyD","ArrowRight")-down("KeyA","ArrowLeft");
    const speed=(room.lookout&&keys.has("ShiftLeft")?3.65:1.65)*dt/Math.max(1,Math.hypot(front,side));
    const dx=(front*Math.sin(yaw)+side*Math.cos(yaw))*speed;
    const dy=(front*Math.cos(yaw)-side*Math.sin(yaw))*speed;
    if(free(x+dx,y))x+=dx;
    if(free(x,y+dy))y+=dy;
  }
  function draw(){
    camera.position.set(x,room.eye,-y);
    camera.rotation.set(pitch,-yaw,0,"YXZ");
    if(focus){
      const [[a,b,h],[u,v,z]]=views[focus];
      const dx=a-u,dy=v-b,dz=h-z;
      const radius=Math.hypot(dx,dy,dz);
      const az=Math.atan2(dy,dx)+T.MathUtils.degToRad(turn);
      const el=Math.asin(dz/radius)-T.MathUtils.degToRad(tilt);
      const d=radius*Math.cos(el),rx=d*Math.cos(az),ry=radius*Math.sin(el),rz=d*Math.sin(az);
      if(focus==="Read"){
        camera.position.set(u+rx,z+ry,-v+rz);
        camera.lookAt(u,z,-v);
      }else{
        camera.position.set(a,h,-b);
        camera.lookAt(a-rx,h-ry,-b-rz);
      }
    }
    if(transition){
      const f=T.MathUtils.smoothstep(elapsed-transition.start,0,transition.duration);
      camera.position.lerp(transition.position,1-f);
      camera.quaternion.slerp(transition.rotation,1-f);
      camera.fov=T.MathUtils.lerp(transition.fov,focusFov(),f);
      camera.updateProjectionMatrix();
      if(f>=1)transition=null;
    }
    if(weather){
      if(elapsed-lastShadow>.12||elapsed<lastShadow){renderer.shadowMap.needsUpdate=true;lastShadow=elapsed}
      weather(elapsed,sash.position.z,sun.intensity/4.1);
    }
    if(composer){renderer.info.reset();composer.render()}
    else renderer.render(scene,camera);
    if(exporting){
      canvas.dataset.triangles=renderer.info.render.triangles;
      canvas.dataset.draws=renderer.info.render.calls;
    }
    dirty=false;
  }
  function resize(width,height){
    renderer.setSize(width,height,false);
    if(composer){
      composer.setSize(width,height);
      ssao.setSize(Math.ceil(width*.65),Math.ceil(height*.65));
    }
    camera.aspect=width/height;
    if(focus)camera.fov=focusFov();
    camera.updateProjectionMatrix();
    dirty=true;
  }
  function play(on){
    if(on&&phase>=1)phase=0;
    auto=on;
    $("tour").textContent=auto?"暂停漫游":phase>=1?"重新漫游":phase?"继续漫游":"自动漫游";
  }
  let updateHint=null;
  let focus=null,transition=null,turn=0,tilt=0,zoom=1;
  const views={
    Read:[[-.21,.46,.73],[-.32,.74,.596],28],
    SeatA:[[-26.7,2.45,1.12],[-39,-12,.5],58],
    SeatB:[[-26.7,-2.45,1.12],[-39,12,.5],58],
    Scope:[[-31.45,-1.72,1.44],[-73,10,3.2],15]
  };
  function setFocus(next){
    if(next===focus)return;
    transition={position:camera.position.clone(),rotation:camera.quaternion.clone(),
      fov:camera.fov,start:elapsed,duration:next ? .35 : .28};
    focus=next;turn=tilt=0;zoom=1;
  }
  function focusFov(){
    if(!focus)return 58;
    // 竖屏也要完整保留两侧镜腿。
    const base=focus==="Read"?Math.max(28,T.MathUtils.radToDeg(2*Math.atan(.35/camera.aspect))):views[focus][2];
    return T.MathUtils.radToDeg(2*Math.atan(Math.tan(T.MathUtils.degToRad(base/2))/zoom));
  }
  function aim(dx,dy,factor){
    if(!focus)return;
    const kind=focus.startsWith("Seat")?"Seat":focus;
    const [limit,min,max,low,high]=room.observe.limits[kind];
    const speed=(kind==="Scope" ? .45 : 1)/zoom;
    turn=T.MathUtils.clamp(turn+dx*speed,-limit,limit);
    tilt=T.MathUtils.clamp(tilt+dy*speed,min,max);
    zoom=T.MathUtils.clamp(zoom*factor,low,high);
    camera.fov=focusFov();camera.updateProjectionMatrix();dirty=true;
  }
  if(room.lookout){
    camera.far=205;
    document.querySelector("footer span").textContent="WASD 移动 · Shift 快走 · 面向物体按 E";
    const {spots,minDot,moves}=room.observe, targets=Object.entries(spots);
    const panels=room.lookout&&room.switches?room.observe.switches:{};
    const lights={},pairs={};
    const actions={Gate:()=>$("sash").click()};
    for(const key of ["ReadLamp","DeckLamp","WestLamp"]){
      if(!room.switches){
        if(key==="ReadLamp"){lights[key]=lamp;continue}
        const [a,b]=spots[key],bulb=new T.PointLight(0xffc881,0,7);
        bulb.position.set(a/100,2.45,b/100);scene.add(bulb);
        lights[key]=bulb;
        continue;
      }
      const cfg=room.observe.lamps[key];
      pairs[key]=cfg.positions.map(([a,b,h])=>{
        const bulb=key==="ReadLamp"?lamp:new T.PointLight(0xffc881);
        bulb.position.set(a/100,h/100,b/100);
        // 保持点光源数量恒定，首次按键不必为每组灯重新编译所有可见材质。
        bulb.intensity=0;bulb.distance=cfg.radius/100;
        if(bulb!==lamp)scene.add(bulb);
        return bulb;
      });
      lights[key]=pairs[key][0];
    }
    const lit=name=>lights[name].intensity>0;
    for(const name of Object.keys(lights)){
      const panel=panels[name];
      const parts=controls[name];
      if(panel&&(!parts?.key||!parts?.pilot||!parts?.spring||parts.shades?.length!==room.observe.lamps[name].fixtures.length))throw Error("缺少灯控 "+name);
      const moving=panel?[parts.key,parts.spring].map(n=>[n,n.position.clone()]):[];
      actions[name]=()=>{
        const on=!lit(name);
        if(!panel){
          if(name==="ReadLamp"){readingOn=on;light()}
          else lights[name].intensity=on?28:0;
          return;
        }
        const [a,b,h]=panel.axis,d=on?-.0038*panel.scale:0;
        for(const [item,home] of moving)item.position.copy(home).add(new T.Vector3(d*a,d*h,d*b));
        parts.pilot.visible=on;
        for(const l of pairs[name])l.intensity=on?room.observe.lamps[name].web:0;
        for(const m of parts.shades)m.emissiveIntensity=on?1:0;
        renderer.shadowMap.needsUpdate=true;
      };
    }
    // 包围盒取自原始模型，使用与 UE 相同的厘米坐标和实际门扇偏移。
    const barriers=Object.entries(room.observe.barriers).map(([id,[lo,hi]])=>
      [id,new T.Box3(new T.Vector3(...lo),new T.Vector3(...hi))]);
    const ray=new T.Ray(),point=new T.Vector3(),box=new T.Box3();
    function blocked(key,dx,dy,dz){
      ray.origin.set(100*x,-100*y,100*room.eye);
      ray.direction.set(dx,dy,dz);
      const distance=ray.direction.length();
      ray.direction.normalize();
      for(const [id,bounds] of barriers){
        box.copy(bounds);
        if(id==="slider_73"){
          if(key==="Gate")continue;
          box.min.y+=sash.position.z*100;
          box.max.y+=sash.position.z*100;
        }
        if(box.containsPoint(ray.origin)||
           (ray.intersectBox(box,point)&&point.distanceTo(ray.origin)<distance))return true;
      }
      return false;
    }
    guideFocus=(stop,sec)=>{
      setFocus(stop?.[2]??null);
      if(!focus)return;
      const [start,end]=stop,[dx,dy,m]=moves[focus];
      const k=T.MathUtils.smoothstep(sec,start+.42,end-.16);
      turn=k*dx;tilt=k*dy;zoom=1+k*(m-1);
      camera.fov=focusFov();camera.updateProjectionMatrix();
    };
    const use=$("use");
    function nearest(){
      let found=null,score=-2;
      const fx=Math.sin(yaw)*Math.cos(pitch),fy=-Math.cos(yaw)*Math.cos(pitch),fz=Math.sin(pitch);
      for(const [key,[a,b,h,r]] of targets){
        const dx=a-100*x,dy=b+100*y,dz=h-100*room.eye;
        const dist=Math.hypot(dx,dy);
        if(dist>=r)continue;
        const panel=panels[key];
        if(panel&&dx*panel.axis[0]+dy*panel.axis[1]+dz*panel.axis[2]>=0)continue;
        const dot=dist<24&&!panel&&actions[key]?1:(fx*dx+fy*dy+fz*dz)/Math.max(.01,Math.hypot(dx,dy,dz));
        const rank=dot-.18*dist/r;
        if(dot>=minDot&&rank>score&&!blocked(key,dx,dy,dz)){score=rank;found=key}
      }
      return found;
    }
    function prompt(){
      const s=focus||nearest();
      const label=focus?"E · 返回漫游":s?"E · "+(lights[s]?spots[s][4].replace("开关",lit(s)?"关闭":"打开"):spots[s][4]):"";
      if(use.textContent!==label){
        use.hidden=!s;
        use.textContent=label;
        use.classList.toggle("returning",!!focus);
        $("tools").hidden=!focus;
        $("scale").hidden=!!focus?.startsWith("Seat");
      }
      if(focus){
        const v=zoom.toFixed(2)+"×";
        if($("power").textContent!==v)$("power").textContent=v;
      }
    }
    function lens(factor){
      if(!focus)return;
      play(false);
      if(!factor){zoom=1;turn=tilt=0}
      aim(0,0,factor||1);
    }
    $("minus").onclick=()=>lens(1/1.15);
    $("plus").onclick=()=>lens(1.15);
    $("reset-view").onclick=()=>lens(0);
    canvas.addEventListener("wheel",e=>{
      if(!focus||e.ctrlKey)return;
      e.preventDefault();lens(Math.exp(-T.MathUtils.clamp(e.deltaY,-150,150)*.0014));
    },{passive:false});
    use.onclick=()=>{
      keys.clear();play(false);
      const s=nearest();
      if(focus)setFocus(null);
      else if(actions[s])actions[s]();
      else setFocus(s);
      dirty=true;prompt();use.blur();
    };
    for(const id of ["props","home"]){
      $(id).addEventListener(id==="props"?"change":"click",()=>{
        // 直接选观察点时不穿越墙体做长距离插值。
        focus=transition=null;
        camera.fov=58;camera.updateProjectionMatrix();
      },true);
    }
    window.addEventListener("keydown",e=>{
      if(e.ctrlKey||e.altKey||e.metaKey)return;
      if(e.code==="KeyE"&&!e.repeat&&!use.hidden)use.click();
      if(focus&&e.code==="KeyR")lens(0);
      if(focus&&["Equal","Minus","NumpadAdd","NumpadSubtract"].includes(e.code))
        lens(["Equal","NumpadAdd"].includes(e.code)?1.12:1/1.12);
    });
    room.prop_views??=[];
    room.prop_views.push(
      {label:"茶几 · 眼镜",eye:[-.59,-.18],target:[-.32,.74,.596]},
      {label:"栈桥 · 远岬",eye:[-17.8,0],target:[-63,12,2.5]},
      {label:"平台 · 长椅",eye:[-26.7,1.3],target:[-26.7,2.45,.56]},
      {label:"平台 · 望远镜",eye:[-29.75,-1.72],target:[-30.9,-1.72,1.43]}
    );
    if(room.switches){
      for(const [key,label,eye] of [
        ["ReadLamp","阅读灯 · 灯杆开关",[1.47,1.42]],
        ["DeckLamp","露台 · 门柱开关",[-3.94,2.32]],
        ["WestLamp","平台 · 桥桩开关",[-21.75,.29]]
      ]){
        const [a,b,h]=spots[key];
        room.prop_views.push({label,eye,target:[a/100,-b/100,h/100]});
      }
    }
    updateHint=prompt;
  }
  const props=$("props");
  if(room.prop_views?.length&&props){
    for(const v of room.prop_views){
      if(free(...v.eye))props.add(new Option(v.label,room.prop_views.indexOf(v)));
    }
    props.hidden=props.options.length===1;
    props.onchange=()=>{
      if(!props.value)return;
      const v=room.prop_views[Number(props.value)];
      if(!free(...v.eye))return;
      keys.clear();phase=0;play(false);[x,y]=v.eye;
      const [a,b,h]=v.target;
      yaw=Math.atan2(a-x,b-y);
      pitch=Math.atan2(h-room.eye,Math.hypot(a-x,b-y));
      props.selectedIndex=0;props.blur();dirty=true;
    };
  }
  $("tour").onclick=()=>{
    if(!auto&&focus&&guideFocus)guideFocus();
    play(!auto);
  };
  $("home").onclick=()=>{
    phase=0;keys.clear();play(false);pose(0);dirty=true;
    if(shore){sliding=false;$("sash").textContent="开露台门"}
  };
  $("meter").onclick=()=>{stats=!stats;dirty=true};
  const held=["KeyW","KeyA","KeyS","KeyD","ArrowUp","ArrowDown","ArrowRight","ArrowLeft"];
  if(room.lookout)held.push("ShiftLeft");
  window.addEventListener("keydown",e=>{
    if(e.code==="Space"&&!["BUTTON","INPUT","SELECT"].includes(e.target.tagName)){e.preventDefault();if(!e.repeat)play(!auto)}
    if(e.target.tagName==="INPUT"||e.target.tagName==="SELECT")return;
    if(!e.repeat&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&/^Key[WASD]$/.test(e.code))startLook();
    if(held.includes(e.code)&&(!e.repeat||keys.has(e.code))){e.preventDefault();play(false);keys.add(e.code)}
  });
  window.addEventListener("keyup",e=>keys.delete(e.code));
  for(const b of document.querySelectorAll("[data-key]")){
    b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(b.dataset.key);play(false)};
    b.onlostpointercapture=()=>keys.delete(b.dataset.key);
  }
  let look="idle",drag=null,mouseX=null,mouseY;
  // 跨过窗口或工具栏时，浏览器的首个 movement 可能包含画布外的整段路程。
  canvas.onmouseenter=canvas.onmouseleave=()=>{mouseX=null};
  const hint=$("look");
  function limitedLook(){
    if(look!=="pending")return;
    look="limited";
    hint.textContent="未锁定 · 仅画面内转头 · 单击重试";
  }
  function startLook(){
    if(exporting||look==="pending"||document.pointerLockElement)return;
    look="pending";mouseX=null;
    hint.textContent="正在锁定鼠标…";
    if(!canvas.requestPointerLock)return limitedLook();
    // 只在主动按键或点击时申请。浏览器可能用事件或 Promise 通知失败。
    try{canvas.requestPointerLock()?.catch(limitedLook)}catch{limitedLook()}
  }
  document.addEventListener("pointerlockerror",limitedLook);
  function stopLook(){
    look="idle";drag=null;mouseX=null;keys.clear();play(false);
    hint.textContent="视角已固定 · 按 WASD 或单击画面继续";
    if(document.pointerLockElement===canvas)document.exitPointerLock();
  }
  window.addEventListener("keydown",e=>{if(e.key==="Escape")stopLook()});
  window.addEventListener("blur",stopLook);
  document.addEventListener("pointerlockchange",()=>{
    if(document.pointerLockElement===canvas){
      if(look==="idle")document.exitPointerLock();
      else{
        look="locked";
        hint.textContent="连续环视 · Esc 释放鼠标";
      }
    }else if(look==="locked")stopLook();
  });
  canvas.onpointerdown=e=>{
    if(e.button!==0)return;
    play(false);
    if(e.pointerType==="mouse"){
      startLook();
      mouseX=e.clientX;mouseY=e.clientY;
      return;
    }
    canvas.setPointerCapture(e.pointerId);
    drag=[e.clientX,e.clientY];
  };
  canvas.onmousemove=e=>{
    if(auto||exporting||drag){mouseX=null;return}
    let dx=e.movementX,dy=e.movementY;
    if(look==="locked"&&document.pointerLockElement===canvas){
      // 忽略单个事件中超过约 45 度的异常俯仰，保留横向连续转身。
      if(Math.abs(dy)>390)dy=0;
    }else if(look==="limited"){
      if(e.clientX<0||e.clientY<0||e.clientX>=innerWidth||e.clientY>=innerHeight){
        mouseX=null;return;
      }
      dx=mouseX===null?0:e.clientX-mouseX;
      dy=mouseX===null?0:e.clientY-mouseY;
      mouseX=e.clientX;mouseY=e.clientY;
    }else return;
    if(!dx&&!dy)return;
    if(focus)aim(dx*.12,-dy*.12,1);
    else{
      yaw+=dx*.002;
      pitch=T.MathUtils.clamp(pitch-dy*.002,-1.35,1.35);
      dirty=true;
    }
  };
  canvas.onlostpointercapture=()=>drag=null;
  canvas.onpointermove=e=>{
    if(!drag||e.pointerType==="mouse")return;
    if(focus){
      aim((e.clientX-drag[0])*.18,(drag[1]-e.clientY)*.18,1);
      drag=[e.clientX,e.clientY];return;
    }
    yaw-=(e.clientX-drag[0])*.004;
    pitch=T.MathUtils.clamp(pitch+(e.clientY-drag[1])*.004,-1.35,1.35);
    drag=[e.clientX,e.clientY];dirty=true;
  };
  const fit=()=>resize(canvas.clientWidth,canvas.clientHeight);
  window.addEventListener("resize",fit);
  fit();pose(0);if(lodge)light();draw();
  let last=performance.now(),start=last,count=0,fps="—";
  function tick(now){
    if(exporting)return;
    const dt=Math.min(.05,Math.max(0,(now-last)/1000));
    last=now;
    if(shore){elapsed+=dt;dirty=true}
    if(lodge){
      if(cycling){clock=(clock+dt*.5)%24;light()}
      if(lift!==Number(raised)){
        lift=T.MathUtils.clamp(lift+(raised?1:-1)*dt*1.6,0,1);
        for(const {n,pivot} of blinds){
          n.rotation.z=-lift*22*Math.PI/180;
          n.position.y=pivot.y+lift*(room.size[2]-.39-pivot.y)*.75;
        }
        renderer.shadowMap.needsUpdate=dirty=true;
      }
      for(const [obj,axis,goal] of [[door,"x",opening?1.32:0],[sash,"z",sliding?(d-.1)/4:0]]){
        if(obj.position[axis]===goal)continue;
        const delta=goal-obj.position[axis];
        obj.position[axis]+=T.MathUtils.clamp(delta,-2*dt,2*dt);
        renderer.shadowMap.needsUpdate=dirty=true;
      }
    }
    if(auto){
      phase=Math.min(1,phase+dt/(room.trail?.points.at(-1)[0]??(shore?14:8)));if(shore)route(phase);else pose(phase);
      if(phase>=1)play(false);
      dirty=true;
    }
    if(keys.size&&focus){
      if(["KeyW","KeyA","KeyS","KeyD"].some(k=>keys.has(k)))setFocus(null);
      else aim((keys.has("ArrowRight")-keys.has("ArrowLeft"))*dt*48,
               (keys.has("ArrowUp")-keys.has("ArrowDown"))*dt*34,1);
    }
    if(keys.size&&!focus){move(dt);dirty=true}
    if(updateHint)updateHint();
    if(dirty){
      draw();count++;
      if(now-start>500){fps=Math.round(1000*count/(now-start));start=now;count=0}
      $("meter").textContent=stats?fps+" FPS · "+renderer.info.render.calls+" 次绘制 · "+x.toFixed(2)+" / "+y.toFixed(2)+" m":"性能";
    }else{start=now;count=0;fps="—"}
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  window.yfFrame=(shot,t,width,height)=>{
    if(shot!=="walk"&&!(shore&&shot==="bank"))throw Error("需要漫游镜头");
    exporting=true;
    if(canvas.width!==width||canvas.height!==height)resize(width,height);
    if(shore&&shot==="bank"){
      // 由木柱旁横移至另一侧，视线转过远水与两侧岸线。
      const u=T.MathUtils.smoothstep(t,0,1);
      elapsed=t*8;
      x=-w/2-1.25;
      y=(2*u-1)*Math.min(2.30,d/2-radius-.2);
      yaw=-Math.PI/2+1.21*(2*u-1);
      pitch=-.18-.045*Math.sin(Math.PI*t);
      sash.position.z=shore.opening;
    }else if(shore){elapsed=t*14;route(t)}else if(lodge){
      door.position.x=.28+1.04*T.MathUtils.smoothstep(t,0,.22);
      renderer.shadowMap.needsUpdate=t<=.24;
      pose(Math.max(0,(t-.32)/.68));
      y-=2.05*(1-T.MathUtils.smoothstep(t,0,.38));
    }else pose(t);
    draw();
    return canvas.toDataURL("image/jpeg",.97).split(",")[1];
  };
  document.querySelector("output").hidden=true;
}
