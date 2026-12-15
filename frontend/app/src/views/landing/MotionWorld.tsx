import { createContext, useContext, useEffect, useRef, useState, type ReactNode, type CSSProperties } from 'react';
import { useLandingReducedMotion } from './LandingMotion';
import { LANDING_SCENARIO as sample, money } from './storyScenario';

// Halo is the approved landing direction. Old preview URLs resolve to it too.
export type MotionLook = 'halo';
export const selectedLook = ():MotionLook => 'halo';
const MediaContext = createContext({active:true,reduced:false});
/** Decorative video plays once as a short entrance, then settles on a still frame, unless `loop` is set:
 *  then it keeps moving (the hero coins use a seamless loop cut, halo-loop.mp4, so there is no jump). */
const SETTLE_SECONDS = 4.5;
export function MotionWorld({children}:{children:ReactNode}) {
  const reduced = useLandingReducedMotion();
  return <MediaContext.Provider value={{active:!reduced,reduced}}>{children}</MediaContext.Provider>;
}
export function SceneVideo({name,className='',eager=false,enabled=true,loop=false}:{name:string;className?:string;eager?:boolean;enabled?:boolean;loop?:boolean}) {
  const {reduced} = useContext(MediaContext);
  const ref = useRef<HTMLVideoElement>(null);
  const started = useRef(false);      // once started, never started again (scroll, theme change, tab focus)
  const [loaded,setLoaded] = useState(eager&&!reduced);
  useEffect(()=>{
    const video = ref.current;
    if(!video||reduced) return;
    let timer = 0;
    const settle = ()=>{ window.clearTimeout(timer); video.pause(); };
    const onTime = ()=>{ if(!loop&&video.currentTime>=SETTLE_SECONDS) settle(); };
    const observer = new IntersectionObserver(entries=>{
      if(started.current||!enabled||!entries.some(e=>e.isIntersecting)) return;
      started.current = true;
      setLoaded(true);
      const play = ()=>{ void video.play().then(()=>{ if(!loop) timer = window.setTimeout(settle,(SETTLE_SECONDS+.3)*1000); }).catch(()=>{/* the poster stays as the still */}); };
      if(video.readyState>=2) play(); else video.addEventListener('loadeddata',play,{once:true});
    },{rootMargin:'120px'});
    observer.observe(video);
    video.addEventListener('timeupdate',onTime);
    video.addEventListener('ended',settle);
    // A looping video that the browser paused while the tab was hidden starts again when it is shown.
    const resume = ()=>{ if(loop&&started.current&&!document.hidden&&video.paused) void video.play().catch(()=>{}); };
    document.addEventListener('visibilitychange',resume);
    return ()=>{ observer.disconnect(); window.clearTimeout(timer); video.removeEventListener('timeupdate',onTime); video.removeEventListener('ended',settle); document.removeEventListener('visibilitychange',resume); video.pause(); };
  },[reduced,enabled,loop]);
  return <video ref={ref} className={className} src={loaded&&!reduced?'/app/motion-media/'+name+'.mp4':undefined} poster={'/app/motion-media/'+name+'.webp'} muted playsInline loop={loop} preload={eager&&!reduced?'auto':'none'} aria-hidden="true"/>;
}
export function CinematicHero({look,explore,notice}:{look:MotionLook;explore:()=>void;notice:()=>void}) {
  
  return <section className={'l5-hero l5-hero-'+look} aria-labelledby="l3-overview">
    <div className="l5-hero-panel">
      <SceneVideo name="halo-loop" className="l5-hero-video" eager loop/>
      <div className="l5-hero-shade" aria-hidden="true"/>
      <div className="l5-hero-content">
        <h1 id="l3-overview" tabIndex={-1}><span>Know what’s left</span><br/><span className="l5-display-accent">after the essentials</span></h1>
        <p>A personal-finance planner for monthly spending, debt and savings. Enter your figures manually and follow the calculation.</p>
        <div className="l5-hero-actions"><button type="button" className="l5-primary" onClick={explore}>Open the sample month<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6"/></svg></button><a href="#/signup" className="l5-secondary">Create pilot account</a></div>
        <div className="l3-pilot-note l5-pilot-note">Free test pilot · use fictional figures only <a href="#main" onClick={event=>{event.preventDefault();notice();}}>Read the pilot data notice</a></div>
      </div>
      <div className="l5-hero-bottom"><span>Monthly spending. Emergency savings. A clearer plan.</span></div>
    </div>
  </section>;
}

const cards=[
  {title:'Everyday spending',value:sample.expenses,note:'Four categories · debt excluded',source:'EXP-1–4',media:'card-0'},
  {title:'Emergency savings',value:sample.reserve,note:'Monthly top-up in this example',source:'Savings gap ÷ 12 months',media:'card-1'},
  {title:'Left in this example',value:sample.contribution,note:'After spending, debt and reserves',source:'Fixed illustrative rules',media:'card-2'},
  {title:'Debt payment',value:sample.debt,note:'Shown separately from spending',source:'DEBT-1 · row 8',media:'card-0'},
  {title:'Cash buffer',value:sample.buffer,note:'10% after the savings top-up',source:'Illustrative buffer rule',media:'card-1'},
];
export function FinanceOrbit({explore}:{explore:()=>void}) {
  const [index,setIndex]=useState(1);
  const [drag,setDrag]=useState(0);
  const [tilt,setTilt]=useState({x:0,y:0});
  const {active,reduced}=useContext(MediaContext);
  const start=useRef<number|null>(null);
  const dragged=useRef(false);
  function step(direction:number){setIndex(current=>(current+direction+cards.length)%cards.length);setDrag(0);}
  return <section className="l5-orbit-section" aria-labelledby="l5-orbit-title"><div className="l3-container">
    <div className="l5-orbit-heading"><h2 id="l5-orbit-title">Your month.<br/><span>In perspective.</span></h2><p>Summaries from one fictional month. They are not bank products.<br/>Drag the panels, or use the arrows.</p></div>
    <div className={'l5-orbit'+(drag!==0?' is-dragging':'')} role="region" aria-roledescription="carousel" aria-label="Fictional monthly summary figures" tabIndex={0}
      onKeyDown={event=>{if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();step(event.key==='ArrowRight'?1:-1);}}}
      onPointerDown={event=>{if(event.button!==0)return; start.current=event.clientX;dragged.current=false;event.currentTarget.setPointerCapture(event.pointerId);}}
      onPointerMove={event=>{if(start.current!==null){const delta=event.clientX-start.current;setDrag(Math.max(-160,Math.min(160,delta)));if(Math.abs(delta)>8)dragged.current=true;}else if(event.pointerType==='mouse'&&!reduced&&active){const box=event.currentTarget.getBoundingClientRect();setTilt({x:(event.clientX-box.left)/box.width-.5,y:(event.clientY-box.top)/box.height-.5});}}}
      onPointerUp={event=>{if(start.current===null)return;const distance=event.clientX-start.current;start.current=null;if(Math.abs(distance)>45)step(distance<0?1:-1);else setDrag(0);if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);}}
      onPointerCancel={()=>{start.current=null;setDrag(0);setTilt({x:0,y:0});}}
      onPointerLeave={()=>{if(start.current===null)setTilt({x:0,y:0});}}>
      <div className="l5-orbit-cylinder" style={{transform:`rotateX(${reduced||!active?0:-tilt.y*4}deg) rotateY(${reduced||!active?0:tilt.x*4}deg)`}}>
        {cards.map((card,i)=>{
          let offset=(i-index+cards.length)%cards.length;
          if(offset>2)offset-=cards.length;
          const selected=offset===0;
          return <div key={card.title} className={'l5-budget-card'+(selected?' is-front':'')} aria-hidden={!selected} style={{'--card-offset':offset,transform:`translateX(calc(-50% + ${offset*72}% + ${drag}px)) translateZ(${-Math.abs(offset)*130}px) rotateY(${-offset*28}deg)`,opacity:Math.abs(offset)>1?.28:1,zIndex:5-Math.abs(offset)} as CSSProperties}>
            <div className="l5-card-edge"/><div className="l5-card-face">
              <SceneVideo name={card.media} className="l5-card-video" enabled={selected}/>
              <div className="l5-card-shade"/>
              <div className="l5-card-top"><span>Monthly summary</span><span>Fictional January</span></div>
              <div className="l5-card-data"><span>{card.title}</span><strong>{money(card.value)}</strong><p>{card.note}</p></div>
              <div className="l5-card-source">{card.source}</div>
            </div>
          </div>;
        })}
      </div>
    </div>
    <div className="l5-orbit-footer"><div className="l5-orbit-controls"><button type="button" onClick={()=>step(-1)} aria-label="Previous monthly figure">←</button><span aria-live="polite" aria-atomic="true">{index+1} / {cards.length} · {cards[index].title}</span><button type="button" onClick={()=>step(1)} aria-label="Next monthly figure">→</button></div><button className="l4-explore" type="button" onClick={explore}>Inspect the source entries <span aria-hidden="true">↗</span></button></div>
  </div></section>;
}
