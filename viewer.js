import * as THREE from "three";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
import {RoomEnvironment} from "three/addons/environments/RoomEnvironment.js";

async function show() {
  const renderer = new THREE.WebGLRenderer({canvas: document.querySelector("canvas"), antialias:true, alpha:true});
  renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.24;
  const bytes = Uint8Array.from(atob(document.querySelector("#model").textContent.trim()), c=>c.charCodeAt(0));
  const manager = new THREE.LoadingManager();
  manager.setURLModifier(url => {
    if (!/^(blob:|data:)/.test(url)) throw new Error("需要内嵌模型资源");
    return url;
  });
  const gltf = await new GLTFLoader(manager).parseAsync(bytes.buffer,"");
  const scene = new THREE.Scene();
  scene.add(gltf.scene);
  const room = new RoomEnvironment();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(room,0.04).texture;
  pmrem.dispose();
  room.dispose();
  const bounds = new THREE.Box3().setFromObject(scene);
  const {center,radius} = bounds.getBoundingSphere(new THREE.Sphere());
  const camera = new THREE.PerspectiveCamera(36,1,radius/100,radius*100);
  const controls = new OrbitControls(camera,renderer.domElement);
  controls.target.copy(center);
  controls.minDistance = radius*1.05;
  controls.maxDistance = radius*12;
  controls.enablePan = false;
  const axis = new THREE.Vector3(0.62,0.42,1);
  if (gltf.cameras.length) gltf.cameras[0].getWorldPosition(axis).sub(center);
  function fit(){
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    camera.position.copy(center).addScaledVector(axis.normalize(),radius*3.55/Math.min(1,camera.aspect));
    controls.update();
    renderer.setSize(innerWidth,innerHeight,false);
    renderer.render(scene,camera);
  }
  controls.addEventListener("change",()=>renderer.render(scene,camera));
  window.addEventListener("resize",fit);
  document.querySelector("#reset").onclick=fit;
  document.querySelector("#turn").onclick=e=>{
    controls.autoRotate=!controls.autoRotate;
    e.currentTarget.setAttribute("aria-pressed",String(controls.autoRotate));
    e.currentTarget.textContent=controls.autoRotate?"暂停旋转":"自动旋转";
    renderer.setAnimationLoop(controls.autoRotate?()=>controls.update():null);
  };
  fit();
  document.querySelector("output").hidden=true;
}
show().catch(err=>{document.querySelector("output").textContent="无法预览，请检查 WebGL 2 与模型资源"; console.error(err);});
