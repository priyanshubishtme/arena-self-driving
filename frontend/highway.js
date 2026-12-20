// A small WebGL road model. The view follows the tangent of the selected route.
// This is an illustration independent of the Python policy and its observations.
export function highway(canvas){
  const el=id=>document.getElementById(id)
  const left=el('left'),right=el('right'),motion=el('motion')
  let lane=1, car=lane, travel=0, angle=0, target=0, last=0, visible=false
  let moving=!matchMedia('(prefers-reduced-motion: reduce)').matches
  let route='highway'
  const profiles={city:[10,.034,12],highway:[0,0,18],express:[15,.012,24]}
  const gl=canvas.getContext('webgl',{antialias:true,alpha:false})
  function fallback(){
    canvas.style.display='none'
    canvas.parentElement.style.background='center / cover url("/static/'+route+'.jpg")'
    motion.parentElement.hidden=true
  }
  function select(name){
    route=name
    el('roadTitle').textContent=name[0].toUpperCase()+name.slice(1)
    if(!gl||canvas.style.display==='none')fallback()
    else draw()
  }
  if(!gl){fallback();return select}
  const program=gl.createProgram()
  function shader(type,source){
    const stage=gl.createShader(type)
    gl.shaderSource(stage,source)
    gl.compileShader(stage)
    if(!gl.getShaderParameter(stage,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(stage))
    gl.attachShader(program,stage)
  }
  try{
    shader(gl.VERTEX_SHADER,`
      attribute vec3 point;
      attribute vec3 tint;
      varying vec3 colour;
      uniform vec2 curve;
      uniform float position;
      uniform float orbit;
      uniform float aspect;
      void main(){
        float z=point.z;
        float phase=position*curve.y;
        float shift=curve.x*(sin(phase+z*curve.y)-sin(phase)-z*curve.y*cos(phase));
        float x=point.x+shift;
        vec2 rot=mat2(cos(orbit),sin(orbit),-sin(orbit),cos(orbit))*vec2(x,z-9.);
        float depth=rot.y+26.;
        float height=point.y-13.;
        float d=depth*.884-height*.467;
        gl_Position=vec4(rot.x*2.55/aspect,(depth*.467+height*.884)*2.55,d*.995-1.,d);
        colour=mix(tint,vec3(.046,.06,.075),smoothstep(30.,110.,z));
      }`)
    shader(gl.FRAGMENT_SHADER,`
      precision mediump float;
      varying vec3 colour;
      void main(){gl_FragColor=vec4(colour,1.);}
    `)
    gl.linkProgram(program)
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('WebGL unavailable')
  }catch{fallback();return select}
  gl.useProgram(program)
  gl.enable(gl.DEPTH_TEST)
  const buffer=gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER,buffer)
  for(const [name,offset] of [['point',0],['tint',12]]){
    const id=gl.getAttribLocation(program,name)
    gl.enableVertexAttribArray(id)
    gl.vertexAttribPointer(id,3,gl.FLOAT,false,24,offset)
  }
  const uniforms=['curve','position','orbit'].map(k=>gl.getUniformLocation(program,k))
  const aspect=gl.getUniformLocation(program,'aspect')
  const vertices=new Float32Array(160000)
  let n
  function vertex(p,c){
    vertices[n++]=p[0];vertices[n++]=p[1];vertices[n++]=p[2]
    vertices[n++]=c[0];vertices[n++]=c[1];vertices[n++]=c[2]
  }
  function quad(a,b,c,d,col){
    vertex(a,col);vertex(b,col);vertex(c,col)
    vertex(c,col);vertex(d,col);vertex(a,col)
  }
  function flat(x,z,width,length,h,col){
    quad([x,h,z],[x+width,h,z],[x+width,h,z+length],[x,h,z+length],col)
  }
  const dark=[.08,.105,.138],silver=[.53,.66,.73],gold=[1,.66,.17],glass=[.1,.17,.2]
  function block(x,z,w,l,y,h,color){
    const a=x-w/2,b=x+w/2,f=z-l/2,r=z+l/2
    const shade=color.map(v=>v*.54)
    flat(a,f,w,l,h,color)
    quad([a,y,f],[b,y,f],[b,h,f],[a,h,f],shade)
    for(const side of [a,b])quad([side,y,f],[side,h,f],[side,h,r],[side,y,r],shade)
  }
  const tyre=[.035,.043,.054],lamp=[1,.22,.09]
  const paint=[silver,[.28,.43,.6],[.84,.85,.83],[.26,.33,.41]]
  function vehicle(x,z,body){
    flat(x-1.08,z-2.26,2.16,4.6,.049,tyre)
    for(const dx of [-.91,.91])for(const dz of [-1.38,1.38])
      block(x+dx,z+dz,.23,.74,.08,.48,tyre)
    block(x,z,1.95,4.3,.05,.85,body)
    block(x,z,1.7,2.6,.86,1.28,glass)
    flat(x-.77,z-.7,1.54,1.64,1.3,body)
    flat(x-.9,z-2.12,1.8,.1,.88,tyre)
    for(const side of [-.88,.4])block(x+side+.24,z-2.15,.48,.18,.6,.9,lamp)
    block(x,z-2.16,.52,.04,.34,.5,silver)
  }
  function draw(){
    n=0
    const [amp,freq]=profiles[route]
    gl.uniform1f(aspect,canvas.width/Math.max(1,canvas.height))
    gl.viewport(0,0,canvas.width,canvas.height)
    gl.clearColor(.046,.06,.075,1)
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
    gl.uniform2f(uniforms[0],amp,freq)
    gl.uniform1f(uniforms[1],travel)
    gl.uniform1f(uniforms[2],angle-.13)
    for(let i=-3;i<21;i++){
      const z=i*6-travel%6
      flat(-8.6,z,17.2,6,0,dark)
      for(const x of [-4,0,4])flat(x,z,.09,2.8,.04,silver)
      for(const side of [-1,1]){
        flat(side*8,z,.13,6,.05,side<0?gold:silver)
        flat(side*9,z,.05,6,.02,glass)
        for(let k=1;k<5;k++)flat(side*(9+k*4),z,.035,6,.01,glass)
        flat(side<0?-30:9,z,21,.04,.01,glass)
        const tick=i+Math.floor(travel/6)
        if(route==='city')block(side*13,z+3,5,5.7,0,2+Math.abs(Math.sin(tick*1.7))*6,[.18,.22,.25])
        else block(side*8.6,z,.14,.14,0,route==='express'?1.3:.6,silver)
      }
    }
    // Leave a clear merging gap in every lane. Traffic eases towards the
    // camera and recedes without popping out of existence beside the car.
    for(let line=0;line<4;line++){
      const phase=travel*.019+line*1.9
      for(let j=0;j<3;j++){
        const z=16+j*21+7*Math.sin(phase+j*.75)
        vehicle(-6+4*line,z,paint[(line+j)%4])
      }
      vehicle(-6+4*line,-12+4*Math.sin(phase),paint[line])
    }
    const x=car*4-6
    for(let i=0;i<10;i++)flat(x-.7,2+i*2,1.4,1.96,.06,[.45-i*.03,.29-i*.018,.1])
    vehicle(x,0,gold)
    gl.bufferData(gl.ARRAY_BUFFER,vertices.subarray(0,n),gl.DYNAMIC_DRAW)
    gl.drawArrays(gl.TRIANGLES,0,n/6)
  }
  let origin=car, change=1
  function steer(delta){
    origin=car
    lane=Math.max(0,Math.min(3,lane+delta))
    change=0
    sync()
  }
  function frame(now){
    const dt=Math.min(.05,(now-last)/1000)
    last=now
    if(visible&&!document.hidden&&(moving||change<1||Math.abs(angle-target)>.001)){
      if(moving)travel+=dt*profiles[route][2]
      change=Math.min(1,change+dt/.68)
      car=origin+(lane-origin)*change*change*(3-2*change)
      angle+=(target-angle)*Math.min(1,dt*4)
      draw()
    }
    requestAnimationFrame(frame)
  }
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting}).observe(canvas)
  function sync(){
    left.disabled=lane===0;right.disabled=lane===3
    motion.textContent=moving?'Ⅱ':'▶'
    motion.setAttribute('aria-label',moving?'Pause preview':'Play preview')
  }
  left.onclick=()=>steer(-1)
  right.onclick=()=>steer(1)
  motion.onclick=()=>{moving=!moving;sync()}
  canvas.onpointermove=e=>{if(moving&&e.pointerType==='mouse')target=(e.offsetX/canvas.clientWidth-.5)*.44}
  canvas.onpointerleave=()=>target=0
  canvas.style.touchAction='pan-y'
  let touch
  canvas.onpointerdown=e=>{if(e.pointerType==='touch')touch=e.clientX}
  canvas.onpointercancel=()=>touch=undefined
  canvas.onpointerup=e=>{
    if(touch!==undefined&&Math.abs(e.clientX-touch)>32)steer(Math.sign(e.clientX-touch))
    touch=undefined
  }
  new ResizeObserver(()=>{
    const scale=Math.min(2,devicePixelRatio||1)
    canvas.width=Math.round(canvas.clientWidth*scale)
    canvas.height=Math.round(canvas.clientHeight*scale)
    draw()
  }).observe(canvas)
  sync();draw();requestAnimationFrame(frame)
  return select
}
