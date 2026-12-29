import * as T from 'three';

// Create one palette per scene. No shared GPU resources between player and export.
export function metal(color:number,roughness=.263,metalness=.837){
  return new T.MeshStandardMaterial({color,roughness,metalness});
}
export function enamel(color:number,roughness=.34){
  return new T.MeshPhysicalMaterial({color,roughness,metalness:.035,clearcoat:.38,clearcoatRoughness:.21});
}
export function bank(parent:T.Object3D,geometry:T.BufferGeometry,material:T.Material,count:number,
  pose:(item:T.Object3D,index:number)=>void){
  const batch=new T.InstancedMesh(geometry,material,count),item=new T.Object3D();
  for(let i=0;i<count;i++){
    item.position.set(0,0,0);item.rotation.set(0,0,0);item.scale.setScalar(1);
    pose(item,i);item.updateMatrix();batch.setMatrixAt(i,item.matrix);
  }
  batch.receiveShadow=true;parent.add(batch);return batch;
}

// Seamless, seeded relief in object UVs. Use a small amplitude on grazing surfaces.
export function relief(kind:'oak'|'stone'|'linen',repeatX:number,repeatY:number){
  const n=256,data=new Uint8Array(n*n);let seed=197;
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
  for(let j=0;j<n;j++)for(let i=0;i<n;i++){
    const u=2*Math.PI*i/n,v=2*Math.PI*j/n;
    const grain=41*v+1.8*Math.sin(2*u+Math.sin(v*4))+.7*Math.cos(5*u+v);
    const value=kind==='oak'?126+45*Math.sin(grain)+22*Math.cos(2*grain)+43*rand():
      kind==='linen'?118+48*Math.sin(64*u)+51*Math.sin(64*v)+24*rand():
      122+116*(rand()-.5)+17*Math.sin(7*u+Math.sin(v*9))*Math.cos(11*v);
    data[j*n+i]=Math.max(0,Math.min(255,value));
  }
  const map=new T.DataTexture(data,n,n,T.RedFormat);map.repeat.set(repeatX,repeatY);
  map.wrapS=map.wrapT=T.RepeatWrapping;map.magFilter=T.LinearFilter;map.minFilter=T.LinearMipmapLinearFilter;
  map.generateMipmaps=true;map.needsUpdate=true;return map;
}
