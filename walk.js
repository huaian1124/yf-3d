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
  const groups=new Map(),grain=surface(true),linen=surface(false);
  const lodge=!!room.annex,shore=room.shore;
  let weather,elapsed=0,lastShadow=-1;
  const door=new T.Group(),sash=new T.Group(),blinds=[];
  scene.add(door,sash);
  model.updateMatrixWorld();
  model.traverse(n=>{
    if(n.isLight)n.visible=false;
    if(!n.isMesh)return;
    if(shore&&/^(shore|pane|slider)_/.test(n.name))return;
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
    const k=[m.color.getHex(),m.roughness,m.metalness,m.emissive.getHex(),m.map?.uuid,m.normalMap?.uuid,m.emissiveIntensity].join("/");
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
    lamp.intensity=2.2+9*(1-day);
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
  function route(t){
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
    const speed=1.65*dt/Math.max(1,Math.hypot(front,side));
    const dx=(front*Math.sin(yaw)+side*Math.cos(yaw))*speed;
    const dy=(front*Math.cos(yaw)-side*Math.sin(yaw))*speed;
    if(free(x+dx,y))x+=dx;
    if(free(x,y+dy))y+=dy;
  }
  function draw(){
    camera.position.set(x,room.eye,-y);
    camera.rotation.set(pitch,-yaw,0,"YXZ");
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
    camera.updateProjectionMatrix();
    dirty=true;
  }
  function play(on){
    if(on&&phase>=1)phase=0;
    auto=on;
    $("tour").textContent=auto?"暂停漫游":phase>=1?"重新漫游":phase?"继续漫游":"自动漫游";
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
  $("tour").onclick=()=>play(!auto);
  $("home").onclick=()=>{
    phase=0;keys.clear();play(false);pose(0);dirty=true;
    if(shore){sliding=false;$("sash").textContent="开露台门"}
  };
  $("meter").onclick=()=>{stats=!stats;dirty=true};
  const held=["KeyW","KeyA","KeyS","KeyD","ArrowUp","ArrowDown","ArrowRight","ArrowLeft"];
  window.addEventListener("keydown",e=>{
    if(e.code==="Space"&&!["BUTTON","INPUT","SELECT"].includes(e.target.tagName)){e.preventDefault();if(!e.repeat)play(!auto)}
    if(e.target.tagName==="INPUT"||e.target.tagName==="SELECT")return;
    if(held.includes(e.code)){e.preventDefault();play(false);keys.add(e.code)}
  });
  window.addEventListener("keyup",e=>keys.delete(e.code));
  window.addEventListener("blur",()=>{keys.clear();play(false)});
  for(const b of document.querySelectorAll("[data-key]")){
    b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(b.dataset.key);play(false)};
    b.onlostpointercapture=()=>keys.delete(b.dataset.key);
  }
  let drag=null;
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];play(false)};
  canvas.onlostpointercapture=()=>drag=null;
  canvas.onpointermove=e=>{
    if(!drag)return;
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
      phase=Math.min(1,phase+dt/(shore?14:8));if(shore)route(phase);else pose(phase);
      if(phase>=1)play(false);
      dirty=true;
    }
    if(keys.size){move(dt);dirty=true}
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
