import * as T from "three";
import {layout} from "./layout.js";
import {walk} from "./walk.js";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
import {RoomEnvironment} from "three/addons/environments/RoomEnvironment.js";

const $ = id=>document.getElementById(id);
const canvas=document.querySelector("canvas");
const V=T.Vector3;
const ease=x=>T.MathUtils.smoothstep(x,0,1);
const bob=([x,y,z])=>new V(x,z,-y);
const rig=JSON.parse($("rig").textContent);
const angle=Math.PI*2;

async function show(){
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
  renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=0.93;
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFShadowMap;
  // 直接解码到字节缓冲，避免在大场景里为每个字节建立普通数组元素。
  const encoded=$("model").textContent.trim();
  let bytes;
  if(Uint8Array.fromBase64)bytes=Uint8Array.fromBase64(encoded);
  else{
    const raw=atob(encoded);
    bytes=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
  }
  $("model").textContent="";
  const manager=new T.LoadingManager();
  manager.setURLModifier(url=>{
    if (!/^(blob:|data:)/.test(url)) throw Error("需要内嵌模型资源");
    return url;
  });
  const gltf=await new GLTFLoader(manager).parseAsync(bytes.buffer,"");
  const scene=new T.Scene(), model=gltf.scene;
  scene.add(model);
  if($("walk")) return walk(renderer,scene,model,rig);
  const room=new RoomEnvironment();
  const pmrem=new T.PMREMGenerator(renderer);
  scene.environment=pmrem.fromScene(room,0.04).texture;
  pmrem.dispose();
  room.dispose();
  const bounds=new T.Box3().setFromObject(model);
  const motion=JSON.parse($("rig").dataset.bounds);
  if(motion) for(const point of motion) bounds.expandByPoint(bob(point));
  const {center,radius:r}=bounds.getBoundingSphere(new T.Sphere());
  const camera=new T.PerspectiveCamera(34,1,r/100,r*100);
  const controls=new OrbitControls(camera,canvas);
  controls.target.copy(center);
  controls.minDistance=r*1.05;
  controls.maxDistance=r*50;
  controls.enablePan=false;
  const axis=new V(0.62,0.42,1);
  if (gltf.cameras.length) gltf.cameras[0].getWorldPosition(axis).sub(center);
  axis.normalize();

  const lamp=new T.DirectionalLight(0xffeee0,1.35);
  lamp.position.copy(center).add(new V(-3,5,3).multiplyScalar(r));
  lamp.target.position.copy(center);
  lamp.castShadow=true;
  Object.assign(lamp.shadow.camera,{left:-2*r,right:2*r,top:2*r,bottom:-2*r,near:r,far:12*r});
  lamp.shadow.camera.updateProjectionMatrix();
  lamp.shadow.mapSize.set(1024,1024);
  lamp.shadow.normalBias=r*0.002;
  lamp.shadow.radius=8;
  const floor=new T.Mesh(new T.PlaneGeometry(30*r,30*r),new T.ShadowMaterial({opacity:0.15}));
  floor.rotation.x=-Math.PI/2;
  floor.position.set(center.x,bounds.min.y-r*0.003,center.z);
  floor.receiveShadow=true;
  scene.add(lamp,lamp.target,floor);
  const parts=[];
  model.traverse(node=>{
    if (!node.isMesh) return;
    const box=new T.Box3().setFromObject(node);
    const mid=box.getCenter(new V());
    const spec=Object.hasOwn(rig,node.name)?rig[node.name]:{};
    const move=spec.move?bob(spec.move):mid.clone().sub(center).multiplyScalar(1.35);
    const pivot=spec.pivot?bob(spec.pivot):mid;
    const spin=spec.axis?bob(spec.axis).normalize():new V(0,1,0);
    node.castShadow=true;
    node.material=node.material.clone();
    const mat=node.material;
    const color=mat.color.clone();
    const end=spec.color?new T.Color(spec.color):color;
    $("part").add(new Option(node.name||"零件 "+(parts.length+1),parts.length));
    parts.push({node,box,move,pivot,spin,turns:spec.turns||0,swing:T.MathUtils.degToRad(spec.swing_deg||0),mat,color,end,
                pos:node.position.clone(),rot:node.quaternion.clone(),alpha:mat.opacity,transparent:mat.transparent});
  });
  $("count").textContent=parts.length+" 组";
  const meshes=parts.map(p=>p.node);
  const helper=new T.Box3Helper(new T.Box3(),0xe25124);
  helper.visible=false;
  scene.add(helper);
  const cutPlane=new T.Plane();
  const current=()=>parts[Number($("part").value)];
  const mm=box=>{
    const d=box.getSize(new V());
    return [d.x,d.z,d.y].map(v=>Number((v*1000).toFixed(2))).join(" × ")+" mm";
  };
  function select(index){
    $("part").value=String(index);
    const p=current();
    if(p?.group)editor.choose(p.group.id);
    $("material").textContent=p?.mat.name||"";
    $("color").disabled=!p;
    $("color").value=p?"#"+p.mat.color.getHexString():"#db4825";
    $("opacity").value=Math.round(100*(p?.mat.opacity??parts[0].mat.opacity));
    $("percent").textContent=$("opacity").value+"%";
    $("size").textContent=mm(p?.box||bounds);
    $("dim").textContent="X · Y · Z   "+$("size").textContent;
  }
  const pressed=id=>$(id).getAttribute("aria-pressed")==="true";
  const press=(id,on)=>$(id).setAttribute("aria-pressed",String(on));
  function draw(){
    const measure=pressed("measure");
    helper.visible=measure;
    $("dim").hidden=!measure;
    if(measure) helper.box.setFromObject(current()?.node||model);
    const cut=pressed("cut");
    if(cut){
      const n=bob({X:[1,0,0],Y:[0,1,0],Z:[0,0,1]}[$("axis").value]);
      cutPlane.set(n,-n.dot(center)+r*(1-Number($("plane").value)/50));
    }
    renderer.clippingPlanes=cut?[cutPlane]:[];
    renderer.render(scene,camera);
  }
  const extended=new T.Box3();
  for(const p of parts) extended.union(p.box.clone().translate(p.move));
  const travel=extended.getBoundingSphere(new T.Sphere()).radius;
  const shift=extended.getCenter(new V()).sub(center);
  const target=amount=>center.clone().addScaledVector(shift,amount);
  const distance=(amount=0)=>3.68*T.MathUtils.lerp(r,Math.max(r,travel),amount)/Math.min(1,camera.aspect);
  let applied=0;
  function pose(amount,phase=0,tint=null){
    applied=amount;
    for(const p of parts){
      const q=new T.Quaternion().setFromAxisAngle(p.spin,angle*p.turns*phase+p.swing*(1-Math.cos(angle*phase))/2);
      p.node.quaternion.copy(q).multiply(p.rot);
      p.node.position.copy(p.pos).sub(p.pivot).applyQuaternion(q).add(p.pivot).addScaledVector(p.move,amount);
      if(p.group){
        p.node.position.applyQuaternion(p.group.rotation).add(p.group.translation);
        p.node.quaternion.premultiply(p.group.rotation);
      }
      if(tint!==null&&p.end!==p.color) p.mat.color.copy(p.color).lerp(p.end,tint);
    }
    floor.material.opacity=0.12*(1-ease(amount*3));
    $("spread").value=amount*100;
    $("amount").textContent=Math.round(amount*100)+"%";
  }
  function spread(amount,phase=0){
    const last=applied;
    camera.position.sub(controls.target).multiplyScalar(distance(amount)/distance(last)).add(target(amount));
    controls.target.copy(target(amount));
    pose(amount,phase);
    controls.update();draw();
  }
  function resize(){
    const {clientWidth:w,clientHeight:h}=canvas;
    camera.aspect=w/h;
    camera.updateProjectionMatrix();
    renderer.setSize(w,h,false);
    controls.target.copy(target(applied));
    camera.position.copy(controls.target).addScaledVector(axis,distance(applied));
    controls.update();
    draw();
  }
  function tourFrame(t){
    const {frames,rotation,aspect}=config.tour;
    const [x,y,z,f]=frames[Math.round(t*frames.length)%frames.length];
    camera.position.set(x,y,z);
    camera.quaternion.fromArray(rotation);
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(Math.tan(f/2)*Math.max(1,aspect/camera.aspect)));
    camera.updateProjectionMatrix();
    draw();
  }
  let playing="",started=0;
  function play(mode){
    if(playing==="tour"){
      camera.fov=34;controls.enabled=true;resize();
    }
    playing=playing===mode?"":mode;
    if(playing==="tour"){pose(0);controls.enabled=false}
    $("tour").textContent=playing==="tour"?"退出导览":"特写导览";
    started=performance.now();
    for(const id of ["turn","play","drive","tour"]) press(id,playing===id);
    $("turn").textContent=playing==="turn"?"暂停旋转":"自动旋转";
    $("play").textContent=playing==="play"?"暂停拆装":"播放拆装";
    $("drive").textContent=playing==="drive"?"暂停联动":"机械联动";
    controls.autoRotate=playing==="turn";
    renderer.setAnimationLoop(!playing?null:now=>{
      if(playing==="tour")tourFrame(Math.max(0,now-started)*.001*config.tour.fps/config.tour.frames.length);
      else if(playing==="turn") controls.update();
      else {
        const t=((now-started)/6000)%1;
        if(playing==="drive") spread(applied,t);
        else spread(ease((1-Math.cos(angle*t))/2));
      }
    });
  }
  const config=JSON.parse($("layoutData").textContent);
  const editor=config?layout(config,parts,()=>{play("");pose(0);draw()}):null;
  controls.addEventListener("change",draw);
  window.addEventListener("resize",resize);
  $("tour").hidden=!config?.tour;
  $("tour").onclick=()=>play("tour");
  $("drive").hidden=!parts.some(p=>p.turns||p.swing);
  $("drive").onclick=()=>play("drive");
  $("turn").onclick=()=>play("turn");
  $("play").onclick=()=>play("play");
  let down;
  canvas.addEventListener("pointerdown",e=>{down=[e.clientX,e.clientY]});
  canvas.addEventListener("pointerup",e=>{
    if(!down||Math.hypot(down[0]-e.clientX,down[1]-e.clientY)>4)return;
    const rect=canvas.getBoundingClientRect();
    const ray=new T.Raycaster();
    ray.setFromCamera({x:2*(e.clientX-rect.left)/rect.width-1,y:1-2*(e.clientY-rect.top)/rect.height},camera);
    const hit=ray.intersectObjects(meshes,false).find(h=>!pressed("cut")||cutPlane.distanceToPoint(h.point)>=0);
    select(meshes.indexOf(hit?.object));draw();
  });
  $("part").onchange=()=>{select($("part").value);draw()};
  $("color").oninput=()=>{current().mat.color.set($("color").value);draw()};
  $("opacity").oninput=()=>{
    const alpha=Number($("opacity").value)/100;
    for(const p of current()?[current()]:parts){
      p.mat.opacity=alpha;p.mat.transparent=alpha<1||p.transparent;p.mat.depthWrite=alpha===1;p.mat.needsUpdate=true;
    }
    $("percent").textContent=$("opacity").value+"%";draw();
  };

  $("spread").oninput=()=>{
    if(playing)play("");
    const amount=Number($("spread").value)/100;
    spread(amount);
  };
  $("measure").onclick=()=>{press("measure",!pressed("measure"));draw()};
  $("cut").onclick=()=>{press("cut",!pressed("cut"));$("slice").hidden=!pressed("cut");draw()};
  $("axis").onchange=$("plane").oninput=draw;
  $("strength").oninput=$("environment").onchange=()=>{
    const k=$("environment").selectedIndex;
    lamp.color.setHex([0xffeee0,0xbcd9ff,0xffbb7c][k]);
    scene.environmentRotation.y=[0,1.7,3.4][k];
    scene.environmentIntensity=Number($("strength").value)/100;
    lamp.intensity=1.35*scene.environmentIntensity;
    $("power").textContent=$("strength").value+"%";draw();
  };
  $("reset").onclick=()=>{
    play("");press("cut",false);press("measure",false);$("slice").hidden=true;
    $("axis").selectedIndex=$("environment").selectedIndex=0;$("plane").value=50;$("strength").value=100;
    for(const p of parts){
      p.mat.color.copy(p.color);p.mat.opacity=p.alpha;p.mat.transparent=p.transparent;
      p.mat.depthWrite=true;p.mat.needsUpdate=true;
    }
    editor?.reset();pose(0);select(-1);$("strength").oninput();resize();
  };
  function expand(on){
    document.body.classList.toggle("expanded",on);
    $("full").textContent=on?"退出全屏":"全屏";
    resize();
  }
  $("full").onclick=async()=>{
    if(document.fullscreenElement) return document.exitFullscreen();
    if(document.body.classList.contains("expanded")) return expand(false);
    expand(true);
    try{await document.documentElement.requestFullscreen()}catch{
      // 浏览器拒绝独占全屏时，保留铺满当前窗口的画布。
    }
  };
  document.onfullscreenchange=()=>expand(Boolean(document.fullscreenElement));
  document.addEventListener("keydown",e=>{
    if(e.key==="Escape"&&!document.fullscreenElement) expand(false);
  });
  $("save").onclick=()=>{
    const ratio=renderer.getPixelRatio();
    renderer.setPixelRatio(1);
    const edge=Math.min(2560,renderer.capabilities.maxTextureSize);
    renderer.setSize(Math.round(edge*Math.min(camera.aspect,1)),Math.round(edge/Math.max(camera.aspect,1)),false);
    draw();
    const link=document.createElement("a");link.download="yf-3d.png";link.href=canvas.toDataURL();link.click();
    renderer.setPixelRatio(ratio);renderer.setSize(canvas.clientWidth,canvas.clientHeight,false);draw();
  };
  select(-1);resize();

  document.querySelector("output").hidden=true;
  // 视频按帧求值，独立于浏览器的刷新率。
  const background=document.createElement("canvas");
  background.width=background.height=512;
  const ctx=background.getContext("2d");
  const gradient=ctx.createRadialGradient(212,125,20,256,200,410);
  gradient.addColorStop(0,"#fffefb");
  gradient.addColorStop(1,"#c7c5bf");
  ctx.fillStyle=gradient;ctx.fillRect(0,0,512,512);
  const backdrop=new T.CanvasTexture(background);
  backdrop.colorSpace=T.SRGBColorSpace;
  window.yfFrame=(shot,t,w,h)=>{
    if(canvas.width!==w||canvas.height!==h){renderer.setPixelRatio(1);renderer.setSize(w,h,false);}
    camera.aspect=w/h;camera.updateProjectionMatrix();
    const sweep=ease(t), pulse=ease((1-Math.cos(angle*t))/2);
    const amount=shot==="explode"?sweep:shot==="assemble"?1-sweep:shot==="showcase"?pulse:0;
    pose(amount,shot==="mechanism"||shot==="showcase"?t:0,shot==="showcase"?pulse:0);
    scene.background=backdrop;
    scene.environmentRotation.y=shot==="showcase"?pulse*1.25:0;
    if(shot==="tour"){
      tourFrame(t);
      return canvas.toDataURL("image/jpeg",.97).split(",")[1];
    }
    const spherical=new T.Spherical().setFromVector3(axis);
    if(shot==="orbit") spherical.theta+=angle*t;
    if(shot==="dive") spherical.phi=T.MathUtils.lerp(0.18,1.39,sweep);
    if(shot==="showcase") spherical.theta+=0.30*Math.sin(angle*t)+0.74*pulse;
    const zoom=shot==="push"?1.45-0.57*sweep:shot==="pull"?0.88+0.57*sweep:1;
    spherical.radius=distance(amount)*zoom*(shot==="showcase"?0.91:1);
    const look=target(amount);
    camera.position.setFromSpherical(spherical).add(look);
    camera.lookAt(look);draw();
    return canvas.toDataURL("image/jpeg",0.97).split(",")[1];
  };
}
show().catch(err=>{document.querySelector("output").textContent="无法预览，请检查 WebGL 2 与模型资源"; console.error(err);});
