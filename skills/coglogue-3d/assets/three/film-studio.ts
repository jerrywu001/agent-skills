import * as T from 'three';

export type RenderQuality = 'preview' | 'export';

// Linear radiance, not an SDR panorama. Both profiles use the same softboxes
// so reflections stay on the same side of a part when switching to the master.
function environment(renderer:T.WebGLRenderer,master:boolean){
  const w=master?1024:512,h=w/2,pixels=new Float32Array(w*h*4);
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const u=i/w,v=j/h;
    const panel=(x:number,y:number,a:number,b:number)=>Math.exp(-(((u-x)/a)**8+((v-y)/b)**8));
    let cool=4*panel(.31,.67,.079,.145)+7*panel(.665,.77,.038,.18)+3*panel(.43,.28,.076,.04)+6*panel(.085,.53,.014,.31);
    let warm=3*panel(.82,.54,.043,.24)+2.9*panel(.483,.64,.019,.25)+1.3*panel(.57,.33,.125,.025);
    if(master){
      // Narrow rim reflections and negative fill break up flat bands on curved metal.
      cool+=6.4*panel(.626,.704,.006,.21)-1.8*panel(.312,.67,.007,.15);
      warm+=4.7*panel(.466,.63,.005,.23)+1.6*panel(.78,.35,.095,.009);
    }
    const k=(j*w+i)*4,base=.055+.06*v;
    pixels[k]=base+.77*cool+warm;pixels[k+1]=base+.9*cool+.85*warm;
    pixels[k+2]=base+cool+.66*warm;pixels[k+3]=1;
  }
  const image=new T.DataTexture(pixels,w,h,T.RGBAFormat,T.FloatType);
  image.mapping=T.EquirectangularReflectionMapping;image.needsUpdate=true;
  const pmrem=new T.PMREMGenerator(renderer);
  try{return pmrem.fromEquirectangular(image);}
  finally{image.dispose();pmrem.dispose();}
}

// One repeatable, mip-filtered roughness map per export, anchored to the part's
// UVs. Never add noise to optical glass, luminous diagrams or textured assets.
function brushedFinish(root:T.Object3D){
  const side=256,data=new Uint8Array(side*side*4);
  let seed=3701;
  function rand(){seed=Math.imul(1664525,seed)+1013904223|0;return (seed>>>0)/4294967296;}
  for(let row=0;row<side;row++){
    const streak=rand()*58;
    for(let i=0;i<side;i++)data[4*(row*side+i)+1]=157+streak+rand()*40;
  }
  const map=new T.DataTexture(data,side,side);
  map.wrapS=map.wrapT=T.RepeatWrapping;map.repeat.set(3,2);
  map.generateMipmaps=true;map.magFilter=T.LinearFilter;map.minFilter=T.LinearMipmapLinearFilter;
  map.needsUpdate=true;
  root.traverse(o=>{
    if(!(o instanceof T.Mesh)||!o.geometry.hasAttribute('uv'))return;
    const m=o.material;
    if(!(m instanceof T.MeshStandardMaterial)||m.transparent||m.roughnessMap||m.map||m.bumpMap||m.normalMap)return;
    if(m.metalness<.6||m.roughness<.14||m.roughness>.52)return;
    m.roughnessMap=map;m.roughness*=255/206;
  });
  return map;
}

export function filmStudio(renderer:T.WebGLRenderer,scene:T.Scene,model:T.Object3D,quality:RenderQuality,compact:boolean){
  const master=quality==='export';
  renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=.79;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap;
  const hdr=renderer.extensions.has('EXT_color_buffer_float')||renderer.extensions.has('EXT_color_buffer_half_float');
  const env=hdr?environment(renderer,master):null;
  if(env){scene.environment=env.texture;scene.environmentIntensity=.64;}
  else scene.add(new T.HemisphereLight(0xe6f1ff,0xffdab0,1.1));
  const finish=master?brushedFinish(model):null;
  const key=new T.DirectionalLight(0xfff0de,2.5);key.position.set(-4,4.2,5);
  key.castShadow=true;
  const shadow=key.shadow;
  shadow.mapSize.setScalar(Math.min(renderer.capabilities.maxTextureSize,master?3072:compact?1024:2048));
  const extent=master?5.6:4;
  Object.assign(shadow.camera,{left:-extent,right:extent,top:extent,bottom:-extent,near:.2,far:16});
  shadow.camera.updateProjectionMatrix();shadow.bias=-.00016;shadow.normalBias=.006;shadow.radius=master?4:3;
  const rim=new T.DirectionalLight(0xcee4ff,3.2);rim.position.set(2,4,-3);
  const glint=new T.DirectionalLight(0xffd89d,1.15);glint.position.set(4,-2,6);
  scene.add(key,rim,glint,model);
  return {
    update(t:number){scene.environmentRotation.y=.29*Math.sin(t*.23);glint.position.x=Math.cos(t*.46)*5;},
    dispose(){
      scene.traverse(o=>{if(o instanceof T.Light)o.dispose();});
      scene.environment=null;env?.dispose();finish?.dispose();
    },
  };
}
