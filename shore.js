import * as T from "three";
import {Reflector} from "three/addons/objects/Reflector.js";
import {ShaderPass} from "three/addons/postprocessing/ShaderPass.js";

// 地面附近用非均匀密度积分。场景深度限制采样距离，室内不累加湖雾。
function mist(camera,depth,time,x){
  const pass=new ShaderPass({
    uniforms:{tDiffuse:{value:null},depth:{value:depth},invProjection:{value:camera.projectionMatrixInverse},
      eyeMatrix:{value:camera.matrixWorld},shore:{value:x},time,day:{value:1},strength:{value:1}},
    vertexShader:"varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}",
    fragmentShader:`
      varying vec2 st;
      uniform sampler2D tDiffuse,depth;
      uniform mat4 invProjection,eyeMatrix;
      uniform float time,shore,day,strength;
      void main(){
        vec4 c=texture2D(tDiffuse,st);
        vec4 v=invProjection*vec4(st*2.-1.,texture2D(depth,st).x*2.-1.,1.);
        vec3 eye=eyeMatrix[3].xyz;
        vec3 ray=mat3(eyeMatrix)*v.xyz/v.w;
        float span=min(length(ray),46.);
        vec3 dir=normalize(ray);
        if(strength>0.&&min(eye.x,eye.x+dir.x*span)<shore){
          float sum=0.;
          for(int i=0;i<16;i++){
            vec3 p=eye+dir*span*(float(i)+.5)/16.;
            float wave=sin(p.x*.56+p.z*.36+time*.17)*sin(p.z*.61-time*.24)+.38*sin(p.x*1.7+p.z*.19+time*.27);
            float mass=exp(-max(0.,p.y+.30-wave*.28)*1.5);
            sum+=mass*smoothstep(1.,6.,shore-p.x)*(.85+.22*wave);
          }
          float scatter=.25+.75*pow(max(0.,dot(dir,normalize(vec3(-1.,.18,-.3)))),6.);
          vec3 tint=mix(vec3(.066,.108,.17),vec3(.79,.86,.93)+vec3(.33,.21,.09)*scatter,day);
          c.rgb=mix(c.rgb,tint,1.-exp(-sum*span*.0017*strength));
        }
        gl_FragColor=c;
      }`
  });
  // ShaderPass 会复制传入的纹理和矩阵，深度与机位须引用当前帧。
  Object.assign(pass.uniforms,{depth:{value:depth},invProjection:{value:camera.projectionMatrixInverse},eyeMatrix:{value:camera.matrixWorld},time});
  return pass;
}

export function lakeshore(scene,model,room,camera,composer,ssao){
  const [w,d,h]=room.size,x=-w/2;
  const time={value:0},wind={value:1};
  const groups=new Map(),beacons=[],foliage=[];
  for(let i=0;i<5;i++){
    for(const side of [-1,1]){
      const bulb=new T.PointLight(0xffbc70,0,2.55,2);
      bulb.position.set(x-3.95-i*1.56,.79,side*.935);
      scene.add(bulb);
      beacons.push(bulb);
    }
  }
  let water;
  model.traverse(node=>{
    if(!node.isMesh)return;
    if(node.name.startsWith("lake_")){
      const m=node.material;
      water=m.normalMap;
      node.scale.x*=2;
      node.scale.z*=2;
      water.repeat.set(2,2);
      m.fog=false;
      m.transparent=true;
      m.onBeforeCompile=shader=>{
        shader.fragmentShader=shader.fragmentShader.replace("#include <opaque_fragment>",`
          // 还原世界空间射线，使远水交界固定在岸边方向。
          vec3 ray=-(vec4(vViewPosition,0.)*viewMatrix).xyz;
          float bank=1.-smoothstep(.46,.78,-ray.x/max(length(ray.xz),.01));
          diffuseColor.a=1.-smoothstep(${room.lookout?"99.,141.":"mix(26.5,110.,bank),mix(59.,144.,bank)"},length(ray));
          #include <opaque_fragment>
        `);
      };
    }
    if(/^(pane|slider)_/.test(node.name))node.visible=false;
    if(!/^(shore|headland)_/.test(node.name))return;
    const key=node.geometry.uuid+"/"+node.material.uuid;
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(node);
  });
  // 实例按变体共享网格。风自湖面吹向室内，根部位移为零。
  for(const nodes of groups.values()){
    // 只对高面数批次按地面位置分区，避免小物件增加过多绘制调用。
    if(location.hash==="#whole"||nodes.length*(nodes[0].geometry.index?.count||0)<450000){
      addBatch(nodes);
      continue;
    }
    const cells=new Map();
    for(const n of nodes){
      const m=n.matrixWorld.elements;
      const key=Math.floor(m[12]/8)+"/"+Math.floor(m[14]/8);
      if(!cells.has(key))cells.set(key,[]);
      cells.get(key).push(n);
    }
    for(const cell of cells.values())addBatch(cell);
  }
  function addBatch(batch){
    const {geometry,material}=batch[0];
    const plant=new T.InstancedMesh(geometry,material,batch.length);
    batch.forEach((node,i)=>{plant.setMatrixAt(i,node.matrixWorld);node.removeFromParent()});
    if(batch[0].name.startsWith("headland_fir_")){
      // 远树的枝隙已经建模，保留单面深度写入，过滤远处细纹。
      material.onBeforeCompile=shader=>{
        shader.fragmentShader=shader.fragmentShader.replace("#include <color_fragment>",`
          #include <color_fragment>
          vec3 q=cameraPosition-(vec4(vViewPosition,0.)*viewMatrix).xyz;
          float coarse=sin(4.4*q.x+3.3*q.z-8.*q.y)*cos(7.2*q.z-5.4*q.y);
          float tips=cos(17.3*q.z+23.*q.x)*sin(26.*q.y-8.*q.x);
          float cover=.59+.205*coarse+.29*tips*(1.-smoothstep(.045,.21,length(fwidth(q))));
          diffuseColor.rgb*=.58+.85*cover;
        `);
      };
      material.customProgramCacheKey=()=>"ridge-fir";
    }else if(!material.name.startsWith("rock")){
      // 风场顶点着色器会把枝梢移出静态包围球，给可见性测试预留摆幅。
      plant.computeBoundingSphere();
      geometry.computeBoundingBox();
      plant.boundingSphere.radius+=Math.max(0,geometry.boundingBox.max.y)*.15*
        Math.max(...batch.map(n=>n.matrixWorld.getMaxScaleOnAxis()));
      const bend=shader=>{
        Object.assign(shader.uniforms,{shoreTime:time,windStrength:wind});
        shader.vertexShader="uniform float shoreTime,windStrength;\n"+shader.vertexShader.replace("#include <begin_vertex>",`
          #include <begin_vertex>
          vec3 p=(instanceMatrix*vec4(position,1.)).xyz;
          float gust=sin(p.x*1.42+p.z*.81-shoreTime*1.85)+.35*sin(p.z*3.3-shoreTime*3.7);
          float amp=max(0.,position.y)*(.056+.015*sin(p.x*1.8))*windStrength;
          vec3 sway=vec3(amp*gust,0.,amp*.38*sin(p.x+shoreTime*2.1));
          transformed+=transpose(mat3(instanceMatrix))*sway/max(.2,length(instanceMatrix[0].xyz));
        `);
      };
      material.onBeforeCompile=bend;
      material.customProgramCacheKey=()=>"shore-wind";
      const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:material.map,alphaTest:.47,side:T.DoubleSide});
      depth.onBeforeCompile=bend;
      plant.customDepthMaterial=depth;
      // 环境遮蔽与湖雾共用这次深度。枝梢位置和叶片镂空必须与主画面一致。
      const normals=new T.MeshNormalMaterial({side:material.side,allowOverride:false});
      normals.onBeforeCompile=shader=>{
        bend(shader);
        if(!material.alphaTest)return;
        shader.uniforms.leaves={value:material.map};
        shader.uniforms.cutoff={value:material.alphaTest};
        shader.vertexShader="varying vec2 leafUV;\n"+shader.vertexShader.replace("#include <uv_vertex>",
          "#include <uv_vertex>\nleafUV=uv;");
        shader.fragmentShader="uniform sampler2D leaves;uniform float cutoff;varying vec2 leafUV;\n"+
          shader.fragmentShader.replace("#include <clipping_planes_fragment>",
          "#include <clipping_planes_fragment>\nif(texture2D(leaves,leafUV).a<cutoff)discard;");
      };
      normals.customProgramCacheKey=()=>material.alphaTest?"wind-cutout":"wind-solid";
      foliage.push({plant,material,normals});
    }
    plant.castShadow=!batch[0].name.startsWith("headland_fir_");
    plant.receiveShadow=true;
    scene.add(plant);
  }

  const glass=new Reflector(new T.PlaneGeometry(d,h-.32),{textureWidth:768,textureHeight:432,clipBias:.001,multisample:0});
  glass.position.set(x-.093,(h-.32)/2,0);
  const mat=glass.material;
  mat.transparent=true;
  mat.depthWrite=false;
  mat.uniforms.slide={value:0};
  mat.uniforms.gap={value:room.shore.opening};
  mat.vertexShader="varying vec3 surfacePoint;\n"+mat.vertexShader.replace("void main() {","void main() {surfacePoint=(modelMatrix*vec4(position,1.)).xyz;");
  mat.fragmentShader="varying vec3 surfacePoint;uniform float slide,gap;\n"+mat.fragmentShader.replace(/gl_FragColor = vec4\( blendOverlay.*;/,`
    if(abs(surfacePoint.z)<gap*.5 && (surfacePoint.z<slide-gap*.5||surfacePoint.z>slide+gap*.5)) discard;
    if(abs(surfacePoint.z)>gap*.5 && surfacePoint.y<.32) discard;
    float f=1.-abs(normalize(surfacePoint-cameraPosition).x);
    gl_FragColor=vec4(base.rgb*vec3(.92,.96,1.)+.015,.075+.50*pow(f,3.));
  `);
  scene.add(glass);
  const render=glass.onBeforeRender;
  glass.onBeforeRender=function(r,s,c,...rest){
    if(!s.overrideMaterial)render.call(this,r,s,c,...rest);
  };
  // 玻璃不写入环境遮蔽和雾使用的深度。
  const normal=ssao.render.bind(ssao);
  ssao.render=(...args)=>{
    glass.visible=false;
    for(const item of foliage)item.plant.material=item.normals;
    try{normal(...args)}finally{
      for(const item of foliage)item.plant.material=item.material;
      glass.visible=true;
    }
  };
  const fog=mist(camera,ssao.depthTexture,time,x);
  composer.addPass(fog);
  let active=true;
  document.getElementById("weather").onclick=e=>{
    active=!active;
    e.target.textContent=active?"风雾开":"风雾关";
    fog.uniforms.strength.value=wind.value=Number(active);
  };
  return (seconds,slide,day)=>{
    time.value=seconds;
    fog.uniforms.day.value=day;
    // 跨越黄昏只改变亮度，保持着色器的灯光数量不变。
    for(const bulb of beacons)bulb.intensity=1.45*(1-day);
    glass.rotation.y=camera.position.x>glass.position.x?Math.PI/2:-Math.PI/2;
    mat.uniforms.slide.value=slide;
    water.offset.set(seconds*.018,seconds*.006);
  };
}
