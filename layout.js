import * as T from "three";

// 把修改限定在工程快照，绝不覆盖原文件。
export function layout(data,parts,draw){
  const $=id=>document.getElementById(id);
  const {project,instances}=data;
  const saved=structuredClone(project.objects);
  const picker=$("object");
  const fields=[$("ox"),$("oy"),$("yaw")];
  const groups=new Map();
  for(const [id,info] of Object.entries(instances)){
    const parent=info.on?groups.get(info.on.split(".")[0]):null;
    const [x,y,z]=info.origin_mm;
    const group={id,parent,origin:new T.Vector3(x,z,-y).multiplyScalar(.001),
      rotation:new T.Quaternion(),translation:new T.Vector3()};
    groups.set(id,group);
    picker.add(new Option(id===info.model?id:id+" · "+info.model,id));
  }
  for(const p of parts)p.group=groups.get(p.node.name.split("__")[0]);
  const up=new T.Vector3(0,1,0);
  const radians=T.MathUtils.degToRad;
  const values=obj=>[...(obj.xy_mm||[0,0]),obj.yaw||0];
  const initial=JSON.stringify(saved);
  function change(){
    for(const g of groups.values()){
      const [x,y,angle]=values(project.objects[g.id]);
      const [x0,y0,start]=values(saved[g.id]);
      const ref=g.parent?instances[g.parent.id]:null;
      const delta=new T.Vector3(x-x0,0,y0-y).multiplyScalar((ref?.scale||1)/1000)
        .applyAxisAngle(up,radians(ref?.yaw||0));
      g.rotation.setFromAxisAngle(up,radians(angle-start));
      g.translation.copy(g.origin).applyQuaternion(g.rotation).negate().add(g.origin).add(delta);
      if(g.parent){
        g.translation.applyQuaternion(g.parent.rotation).add(g.parent.translation);
        g.rotation.premultiply(g.parent.rotation);
      }
    }
    const modified=JSON.stringify(project.objects)!==initial;
    // 导览机位绑定原布局，移动后需重建，避免继续拍摄空位。
    if(data.tour){
      $("tour").disabled=modified;
      $("tour").title=modified?"还原布局或重建后播放导览":"";
    }
    $("layoutState").textContent=modified?"布局已修改，重建后复核接触":"改动仅保存在当前页面";
    $("restoreItem").disabled=JSON.stringify(project.objects[picker.value])===JSON.stringify(saved[picker.value]);
    draw();
  }
  function choose(id){
    picker.value=id;
    const v=values(project.objects[id]);
    fields.forEach((f,i)=>f.value=v[i]);
    $("anchor").textContent=instances[id].on||"地面";
    $("restoreItem").disabled=JSON.stringify(project.objects[id])===JSON.stringify(saved[id]);
    $("download").disabled=false;
    $("layoutState").textContent=JSON.stringify(project.objects)===initial?"改动仅保存在当前页面":"布局已修改，重建后复核接触";
  }
  picker.onchange=()=>choose(picker.value);
  for(const f of fields)f.oninput=()=>{
    const valid=fields.every(el=>el.validity.valid);
    $("download").disabled=!valid;
    if(!valid){
      $("layoutState").textContent="请输入有效数字，范围 ±100000";
      return;
    }
    const [x,y,yaw]=fields.map(el=>el.valueAsNumber);
    const id=picker.value;
    const [ox,oy,oldYaw]=values(saved[id]);
    project.objects[id]=structuredClone(saved[id]);
    if(x!==ox||y!==oy)project.objects[id].xy_mm=[x,y];
    if(yaw!==oldYaw)project.objects[id].yaw=yaw;
    change();
  };
  $("restoreItem").onclick=()=>{
    const id=picker.value;
    project.objects[id]=structuredClone(saved[id]);
    choose(id);change();
  };
  $("download").onclick=()=>{
    const file=new Blob([JSON.stringify(project,null,2)+"\n"],{type:"application/json"});
    const url=URL.createObjectURL(file),link=document.createElement("a");
    link.href=url;link.download="layout-edit.json";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    $("layoutState").textContent=project.pbr?"请与 maps 放在同一目录重建":"使用 --project 重建并验收";
  };
  $("layout").hidden=false;
  choose(picker.value);
  return {choose,reset(){
    project.objects=structuredClone(saved);choose(picker.options[0].value);change();
  }};
}
