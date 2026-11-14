import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/** The actual GLB supplied with the user's Nectarline/Crystal Koi reference. */
export default function KoiScene({active,reduced}:{active:boolean;reduced:boolean}) {
  const host=useRef<HTMLDivElement>(null);
  const settings=useRef({active,reduced});
  const restart=useRef<()=>void>(()=>{});
  const [status,setStatus]=useState('loading');
  settings.current={active,reduced};
  useEffect(()=>{restart.current();},[active,reduced]);
  useEffect(()=>{
    const element=host.current;
    if(!element) return;
    let cancelled=false, frame=0, elapsed=0, last=performance.now(), visible=true;
    let renderer:THREE.WebGLRenderer;
    try {renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});}
    catch {setStatus('fallback');return;}
    renderer.setPixelRatio(Math.min(devicePixelRatio,1.25));
    renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=.95;
    element.appendChild(renderer.domElement);
    const scene=new THREE.Scene();
    const camera=new THREE.PerspectiveCamera(30,1,.1,100);
    camera.position.z=10;
    const pmrem=new THREE.PMREMGenerator(renderer);
    const room=new RoomEnvironment();
    const environment=pmrem.fromScene(room,.04);
    scene.environment=environment.texture;
    room.dispose();pmrem.dispose();
    scene.add(new THREE.HemisphereLight(0xc6b2ff,0x2a1c80,.7));
    const key=new THREE.DirectionalLight(0xffc8f0,1.6);key.position.set(3,5,6);scene.add(key);
    const rim=new THREE.DirectionalLight(0x8c7bff,2.8);rim.position.set(-5,-1,-4);scene.add(rim);
    const rig=new THREE.Group();scene.add(rig);
    const time={value:0};
    const geometries:THREE.BufferGeometry[]=[];
    const materials:THREE.Material[]=[];
    const textures=new Set<THREE.Texture>();
    let mouseX=0,mouseY=0;
    function draw(now=performance.now()) {
      cancelAnimationFrame(frame);
      if(cancelled||!visible) return;
      const dt=Math.min((now-last)/1000,.05);last=now;
      const moving=settings.current.active&&!settings.current.reduced&&!document.hidden;
      if(moving)elapsed+=dt;
      time.value=elapsed*6.5;
      const h=2*Math.tan(THREE.MathUtils.degToRad(15))*10;
      const w=h*camera.aspect;
      const narrow=camera.aspect<.9;
      const scroll=Math.min(1,window.scrollY/Math.max(innerHeight,1));
      rig.position.set((narrow?.12:.24)*w-scroll*w*.48,(narrow?.2:.04)*h-scroll*h*.12,0);
      if(moving)rig.position.y+=Math.sin(elapsed*.9)*.018;
      rig.rotation.set(.04, .18+scroll*2.5, narrow?-.8:-.5);
      rig.scale.setScalar((narrow?.7*w:.6*h)*(1-scroll*.48));
      camera.rotation.y=moving?-mouseX*.01745:0;
      camera.rotation.x=moving?mouseY*.01745:0;
      renderer.render(scene,camera);
      if(moving)frame=requestAnimationFrame(draw);
    }
    restart.current=()=>{last=performance.now();draw();};
    function resize(){
      const box=element?.getBoundingClientRect();
      if(!box)return;
      renderer.setSize(Math.max(box.width,1),Math.max(box.height,1));
      camera.aspect=box.width/Math.max(box.height,1);camera.updateProjectionMatrix();draw();
    }
    const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(element);
    // Only the hero and transparent card stage expose this fixed decoration.
    // Do not render underneath the opaque feature and application sections.
    const exposed=new Set<Element>();
    const sceneObserver=new IntersectionObserver(entries=>{
      entries.forEach(entry=>{if(entry.isIntersecting)exposed.add(entry.target);else exposed.delete(entry.target);});
      visible=exposed.size>0;
      cancelAnimationFrame(frame);
      if(visible){last=performance.now();draw();}
    });
    element.closest('.l5-landing')?.querySelectorAll('.l5-hero,.l5-orbit-section').forEach(section=>sceneObserver.observe(section));
    const pointer=(event:PointerEvent)=>{if(event.pointerType!=='mouse')return;mouseX=event.clientX/innerWidth*2-1;mouseY=event.clientY/innerHeight*2-1;};
    const visibility=()=>{cancelAnimationFrame(frame);if(!document.hidden){last=performance.now();draw();}};
    const scroll=()=>{if(!settings.current.active||settings.current.reduced)draw();};
    window.addEventListener('pointermove',pointer,{passive:true});
    window.addEventListener('scroll',scroll,{passive:true});
    document.addEventListener('visibilitychange',visibility);
    new GLTFLoader().load('/app/motion-media/koi.glb',gltf=>{
      if(cancelled){gltf.scene.traverse(object=>{if(object instanceof THREE.Mesh){object.geometry.dispose();const original=Array.isArray(object.material)?object.material:[object.material];original.forEach(material=>material.dispose());}});return;}
      gltf.scene.updateMatrixWorld(true);
      const baked:{geometry:THREE.BufferGeometry;map:THREE.Texture|null}[]=[];
      const bounds=new THREE.Box3();
      gltf.scene.traverse(object=>{
        if(!(object instanceof THREE.Mesh))return;
        const geometry=object.geometry.clone().applyMatrix4(object.matrixWorld);
        geometry.computeBoundingBox();if(geometry.boundingBox)bounds.union(geometry.boundingBox);
        const original=(Array.isArray(object.material)?object.material[0]:object.material) as THREE.MeshStandardMaterial;
        baked.push({geometry,map:original.map??null});object.geometry.dispose();
        const originals=Array.isArray(object.material)?object.material:[object.material];originals.forEach(material=>material.dispose());
      });
      const size=bounds.getSize(new THREE.Vector3());
      const rotation=new THREE.Matrix4();
      if(size.z>size.x&&size.z>size.y)rotation.makeRotationY(Math.PI/2);
      else if(size.y>size.x)rotation.makeRotationZ(-Math.PI/2);
      bounds.makeEmpty();
      baked.forEach(({geometry})=>{geometry.applyMatrix4(rotation);geometry.computeBoundingBox();if(geometry.boundingBox)bounds.union(geometry.boundingBox);});
      const centre=bounds.getCenter(new THREE.Vector3());
      const longest=bounds.getSize(new THREE.Vector3()).x||1;
      baked.forEach(({geometry,map})=>{
        geometry.translate(-centre.x,-centre.y,-centre.z);geometry.scale(1/longest,1/longest,1/longest);geometry.rotateY(Math.PI);geometry.computeVertexNormals();
        const material=new THREE.MeshPhysicalMaterial({map,color:0xc9b4ff,roughness:.18,metalness:.15,clearcoat:1,clearcoatRoughness:.1,iridescence:.85,iridescenceIOR:1.4,iridescenceThicknessRange:[260,700],emissive:0x7a46ff,emissiveMap:map,emissiveIntensity:.35,transparent:true,opacity:.95,envMapIntensity:.75,side:THREE.DoubleSide});
        material.onBeforeCompile=shader=>{
          shader.uniforms.uSwimTime=time;
          shader.vertexShader='uniform float uSwimTime;\n'+shader.vertexShader;
          shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
            float tail = clamp((0.32 - position.x) / 0.82, 0.0, 1.0);
            transformed.z += sin(position.x * 5.2 - uSwimTime) * 0.075 * (0.15 + 1.6 * tail * tail);
            transformed.y += cos(position.x * 2.6 - uSwimTime * 0.5) * 0.009 * tail;`);
        };
        geometries.push(geometry);materials.push(material);if(map)textures.add(map);
        rig.add(new THREE.Mesh(geometry,material));
      });
      setStatus('ready');resize();
    },undefined,()=>{if(!cancelled)setStatus('fallback');});
    resize();
    return ()=>{
      cancelled=true;cancelAnimationFrame(frame);restart.current=()=>{};
      resizeObserver.disconnect();sceneObserver.disconnect();window.removeEventListener('pointermove',pointer);window.removeEventListener('scroll',scroll);document.removeEventListener('visibilitychange',visibility);
      geometries.forEach(geometry=>geometry.dispose());materials.forEach(material=>material.dispose());textures.forEach(texture=>texture.dispose());
      environment.dispose();renderer.dispose();renderer.forceContextLoss();renderer.domElement.remove();
    };
  },[]);
  return <div ref={host} className="l5-koi-scene" data-koi-state={status} aria-hidden="true"/>;
}
