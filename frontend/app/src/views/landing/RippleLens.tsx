import { useEffect, useRef } from 'react';

/** Video ripple lens from the supplied Nectarline motion formula. */
export function RippleLens({active,reduced}:{active:boolean;reduced:boolean}) {
  const ref=useRef<HTMLCanvasElement>(null);
  useEffect(()=>{
    const canvas=ref.current;
    const video=canvas?.parentElement?.querySelector('video');
    if(!canvas||!video||reduced)return;
    const gl=canvas.getContext('webgl',{alpha:false,antialias:false});
    if(!gl)return;
    let frame=0,cancelled=false,visible=true,inside=false;
    let mouse=[.5,.5],presence=0,last=performance.now(),time=0;
    function shader(type:number,source:string){const shader=gl!.createShader(type)!;gl!.shaderSource(shader,source);gl!.compileShader(shader);return shader;}
    const vertex=shader(gl.VERTEX_SHADER,'attribute vec2 a; varying vec2 uv; void main(){uv=a*.5+.5;gl_Position=vec4(a,0.,1.);}');
    const fragment=shader(gl.FRAGMENT_SHADER,`precision mediump float; varying vec2 uv; uniform sampler2D tex; uniform vec2 mouse; uniform vec2 cover; uniform float time; uniform float presence;
      void main(){float dist=distance(uv,mouse);float strength=(1.-smoothstep(0.,.2,dist))*presence;
      vec2 delta=normalize(uv-mouse+vec2(.00001))*sin(dist*20.-time*5.)*.006*strength;
      vec2 p=(uv-.5)*cover+.5;
      float r=texture2D(tex,p+delta+vec2(.005,0.)*strength).r;
      float g=texture2D(tex,p+delta).g;float b=texture2D(tex,p+delta-vec2(.005,0.)*strength).b;
      gl_FragColor=vec4(r,g,b,1.);}`);
    const program=gl.createProgram()!;gl.attachShader(program,vertex);gl.attachShader(program,fragment);gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)){gl.deleteProgram(program);gl.deleteShader(vertex);gl.deleteShader(fragment);return;}
    gl.useProgram(program);
    const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,-1,1,1,-1,1,1]),gl.STATIC_DRAW);
    const attribute=gl.getAttribLocation(program,'a');gl.enableVertexAttribArray(attribute);gl.vertexAttribPointer(attribute,2,gl.FLOAT,false,0,0);
    const texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,1);
    const uniforms=Object.fromEntries(['mouse','cover','time','presence'].map(name=>[name,gl.getUniformLocation(program,name)]));
    const element=canvas.parentElement!;
    function resize(){const box=element.getBoundingClientRect();canvas!.width=box.width*Math.min(devicePixelRatio,1.5);canvas!.height=box.height*Math.min(devicePixelRatio,1.5);gl!.viewport(0,0,canvas!.width,canvas!.height);}
    const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(element);resize();
    const pointer=(event:PointerEvent)=>{if(event.pointerType!=='mouse')return;const box=element.getBoundingClientRect();mouse=[(event.clientX-box.left)/box.width,1-(event.clientY-box.top)/box.height];inside=true;};
    const leave=()=>{inside=false;};
    const observer=new IntersectionObserver(entries=>{visible=entries.some(entry=>entry.isIntersecting);if(visible&&active)start();else cancelAnimationFrame(frame);});observer.observe(element);
    element.addEventListener('pointermove',pointer);element.addEventListener('pointerleave',leave);
    function draw(now:number){
      if(cancelled||!active||!visible||document.hidden)return;
      const dt=Math.min((now-last)/1000,.05);last=now;time+=dt;presence+=((inside?1:0)-presence)*(1-Math.exp(-6*dt));
      if(video!.readyState>=2){
        gl!.texImage2D(gl!.TEXTURE_2D,0,gl!.RGB,gl!.RGB,gl!.UNSIGNED_BYTE,video!);
        const a=canvas!.width/canvas!.height,v=video!.videoWidth/video!.videoHeight;
        gl!.uniform2f(uniforms.cover,a>v?1:a/v,a>v?v/a:1);
        gl!.uniform2f(uniforms.mouse,mouse[0],mouse[1]);gl!.uniform1f(uniforms.presence,presence);gl!.uniform1f(uniforms.time,time);gl!.drawArrays(gl!.TRIANGLES,0,6);canvas!.dataset.ready='true';
      }
      frame=requestAnimationFrame(draw);
    }
    function start(){cancelAnimationFrame(frame);last=performance.now();frame=requestAnimationFrame(draw);}
    const visibility=()=>{cancelAnimationFrame(frame);if(!document.hidden&&active)start();};document.addEventListener('visibilitychange',visibility);if(active)start();
    return ()=>{cancelled=true;cancelAnimationFrame(frame);canvas.dataset.ready='false';observer.disconnect();resizeObserver.disconnect();element.removeEventListener('pointermove',pointer);element.removeEventListener('pointerleave',leave);document.removeEventListener('visibilitychange',visibility);gl.deleteTexture(texture);gl.deleteBuffer(buffer);gl.deleteProgram(program);gl.deleteShader(vertex);gl.deleteShader(fragment);gl.getExtension('WEBGL_lose_context')?.loseContext();};
  },[active,reduced]);
  return <canvas ref={ref} className="l5-ripple-lens" aria-hidden="true"/>;
}
