import * as T from 'three';
import type { RenderQuality } from './film-studio';

// One linear HDR scene pass and one full-screen resolve. Motion is reconstructed
// from the camera path, never from the last frame rendered or the wall clock.
const fragmentShader=`
  varying vec2 st;
  uniform sampler2D image,depthMap;
  uniform float cameraNear,cameraFar,focus,amount,road;
  uniform vec2 pixel;
  uniform mat4 shutter;
  float distanceAt(vec2 uv){
    float z=texture2D(depthMap,uv).x;
    return cameraNear*cameraFar/(cameraFar-z*(cameraFar-cameraNear));
  }
  #ifdef MASTER
  // Opposed taps cancel a sloping surface. Reject unrelated depth layers
  // (e.g. a wall behind a shaft) rather than outlining every silhouette.
  float cavity(vec2 delta,float d,float radius){
    vec2 h=(d-vec2(distanceAt(st+delta),distanceAt(st-delta)))/radius;
    vec2 horizon=h*inversesqrt(1.+h*h)*(1.-smoothstep(2.,6.,abs(h)));
    return max(0.,horizon.x+horizon.y-.075);
  }
  float contact(float d,float unit){
    float occlusion=0.;
    vec2 axis=vec2(1.,0.);
    for(int i=0;i<6;i++){
      float radius=mix(3.5,12.,mod(float(i),2.))*unit;
      occlusion+=cavity(pixel*radius*axis,d,radius*d*pixel.y*.55);
      axis=mat2(.8660254,.5,-.5,.8660254)*axis;
    }
    return 1.-min(.46,occlusion*.123);
  }
  vec2 cameraSweep(float unit){
    vec3 ndc=vec3(st,texture2D(depthMap,st).x)*2.-1.;
    vec4 prev=shutter*vec4(ndc,1.);
    if(prev.w<=0.)return vec2(0.);
    vec2 diff=.5*(prev.xy/prev.w-ndc.xy)/pixel;
    float len=length(diff)/unit;
    // A hard cut (including a cut to a different optical scale) has no shutter trail.
    return diff*pixel*min(1.,7./max(len,.001))*(1.-smoothstep(24.,48.,len));
  }
  #endif
  void main(){
    vec4 c=texture2D(image,st);
    float d=distanceAt(st);
    float unit=1./(max(pixel.x,pixel.y)*1080.);
    float ao=1.;
    vec2 travel=vec2(0.);
    #ifdef MASTER
      if(d<cameraFar*.995){
        ao=contact(d,unit);
        travel=cameraSweep(unit);
      }
    #endif
    float defocus=abs(d-focus)/focus;
    #ifdef CINEMATIC
      float coc=smoothstep(.025,.38,defocus)*amount;
      float radius=11.9*coc*unit;
    #else
      // Keep the mechanism and the cut plane crisp. Never blur the empty
      // alpha background through fins, contacts or a transparent fluid layer.
      float coc=smoothstep(.075,.48,defocus)*(d<focus?.42:1.);
      if(d>=cameraFar*.995)coc=0.;
      float radius=6.2*coc*unit;
    #endif
    float speed=length(travel/pixel)/unit;
    if(radius>.45||speed>.65){
      vec4 sum=c;float weight=1.;
      for(int j=0;j<16;j++){
        float k=float(j)+.5,a=k*2.399963;
        vec2 uv=st+vec2(cos(a),sin(a))*sqrt(k/16.)*pixel*radius+travel*(k/16.-.5);
        float w=1.;
        #ifndef CINEMATIC
          // Exclude nearer, in-focus parts from the background blur.
          w=1.-smoothstep(.035,.16,(d-distanceAt(uv))/d);
        #endif
        sum+=texture2D(image,uv)*w;weight+=w;
      }
      c=mix(c,sum/weight,max(.94*coc,smoothstep(.65,2.8,speed)));
    }
    if(c.a>.001)c.rgb/=c.a;
    c.rgb*=ao;
    #ifdef CINEMATIC
      vec3 sun=vec3(1.,.52,.19)*smoothstep(.45,1.,st.y)*(.18+.32*st.x);
      c.rgb=mix(c.rgb*vec3(.88,.98,1.09),c.rgb*vec3(1.03,.97,.89)+sun,road);
      c.rgb*=1.-.94*dot(st-.5,st-.5);
    #endif
    gl_FragColor=c;
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    gl_FragColor.rgb*=c.a;
  }`;

export function filmLens(renderer:T.WebGLRenderer,quality:RenderQuality,cinematic=false){
  const master=quality==='export';
  if(!master&&!cinematic)return null;
  if(!renderer.extensions.has('EXT_color_buffer_float'))return null;
  const gl=renderer.getContext() as WebGL2RenderingContext;
  const counts:Int32Array=gl.getInternalformatParameter(gl.RENDERBUFFER,gl.RGBA16F,gl.SAMPLES)??[];
  const samples=counts.find(n=>n<=4)??0;
  const target=new T.WebGLRenderTarget(1,1,{samples,type:T.HalfFloatType});
  target.depthTexture=new T.DepthTexture(1,1,T.UnsignedIntType);
  const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,0,2);
  const uniforms={image:{value:target.texture},depthMap:{value:target.depthTexture},focus:{value:1},
    pixel:{value:new T.Vector2()},shutter:{value:new T.Matrix4()},road:{value:0},
    cameraNear:{value:.08},cameraFar:{value:80},amount:{value:1}};
  const mat=new T.ShaderMaterial({uniforms,depthWrite:false,depthTest:false,
    defines:{...(master?{MASTER:1}:{}),...(cinematic?{CINEMATIC:1}:{})},
    vertexShader:`varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader});
  const screen=new T.Mesh(new T.PlaneGeometry(2,2),mat);screen.frustumCulled=false;scene.add(screen);
  const forward=new T.Vector3(),point=new T.Vector3();
  let complete=false;
  return {
    setShutter(view:T.PerspectiveCamera){
      view.updateMatrixWorld();
      uniforms.shutter.value.multiplyMatrices(view.projectionMatrix,view.matrixWorldInverse);
    },
    render(source:T.Scene,view:T.PerspectiveCamera,_t:number,aim:T.Vector3,exterior=0){
      const {width,height}=renderer.domElement;
      if(width!==target.width||height!==target.height){target.setSize(width,height);complete=false;}
      uniforms.pixel.value.set(1/width,1/height);
      uniforms.cameraNear.value=view.near;uniforms.cameraFar.value=view.far;
      view.getWorldDirection(forward);
      point.copy(aim);
      if(cinematic){
        uniforms.road.value=T.MathUtils.clamp(exterior,0,1);
        uniforms.amount.value=.68+.3*uniforms.road.value;
      }
      uniforms.focus.value=Math.max(.2,point.sub(view.position).dot(forward));
      if(master)uniforms.shutter.value.multiply(view.matrixWorld).multiply(view.projectionMatrixInverse);
      const previous=renderer.getRenderTarget();
      try{
        renderer.setRenderTarget(target);
        if(!complete){
          if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)return false;
          complete=true;
        }
        renderer.render(source,view);
      }finally{renderer.setRenderTarget(previous);}
      renderer.render(scene,camera);
      return true;
    },
    dispose(){target.dispose();screen.geometry.dispose();mat.dispose();},
  };
}
