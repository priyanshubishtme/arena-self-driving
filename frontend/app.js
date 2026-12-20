import {highway} from './highway.js'
const $ = id => document.getElementById(id)
import {marked} from './vendor/marked.js'
import DOMPurify from './vendor/purify.js'
const selectScene=highway($('road'))
let road='highway'
function chooseRoad(name){
  road=name
  selectScene(name)
  document.querySelectorAll('[data-scene]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.scene===name))
  $('speed').textContent=({city:12,highway:18,express:24})[name]+' m/s'
  document.querySelectorAll('[data-road]').forEach(b=>{
    b.classList.toggle('selected',b.dataset.road===name)
    b.setAttribute('aria-pressed',b.dataset.road===name)
  })
}
document.querySelectorAll('[data-road]').forEach(b=>b.onclick=()=>chooseRoad(b.dataset.road))
chooseRoad(road)
document.querySelectorAll('[data-scene]').forEach(b=>b.onclick=()=>{
  chooseRoad(b.dataset.scene)
  $('drive').scrollIntoView()
})
function syncTheme(){
  const dark=document.documentElement.dataset.theme==='dark'
  $('theme').textContent=dark?'☀':'☾'
  $('theme').setAttribute('aria-label',dark?'Switch to light mode':'Switch to dark mode')
}
syncTheme()
$('theme').onclick=()=>{
  document.documentElement.dataset.theme=localStorage.arenaTheme=document.documentElement.dataset.theme==='dark'?'light':'dark'
  syncTheme()
  chart()
  if(current)updateLive()
}
$('top').onclick=()=>window.scrollTo({top:0,behavior:'smooth'})
let timer, rows=[], focus=-1, current=null, table, page, planned=0
function notify(message){
  $('notice').textContent=message
  $('notice').hidden=false
  clearTimeout(timer)
  timer=setTimeout(()=>$('notice').hidden=true,5500)
}
async function api(path,data){
  const response=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  const json=await response.json()
  if(!response.ok) throw Error(json.detail?.[0]?.msg || json.detail || response.statusText)
  return json
}
window.addEventListener('unhandledrejection',e=>notify(e.reason.message))
for(const mode of ['human','agent']){
  $(mode).onclick=async()=>{
    const job=await api('/sessions/'+mode+'/start?road='+road,{})
    if(job.hosted) monitor(job.run_id)
    else notify('Opening Pygame. Press Enter in the new window to begin.')
  }
}

const tones={total_reward:'--accent',steps:'--violet',safe:'--teal'}
const css=name=>getComputedStyle(document.documentElement).getPropertyValue(name).trim()
const value=(r,key)=>key==='safe'?Number(!r.terminated)*100:Number(r[key]??0)
$('smooth').onclick=()=>{
  $('smooth').setAttribute('aria-pressed',String($('smooth').getAttribute('aria-pressed')!=='true'))
  chart()
}
const windowRows=()=>rows.slice(-Number($('period').value))
// Flat tangents at turning points prevent the curve from inventing extra peaks.
function trace(g,values,x,y,start=0){
  g.beginPath()
  const slope=i=>{
    const before=values[i]-values[i-1],after=values[i+1]-values[i]
    return before*after>0?2*before*after/(before+after):0
  }
  for(let i=start;i<values.length;i++){
    if(i===start){g.moveTo(x(i),y(values[i]));continue}
    if(values.length>300){g.lineTo(x(i),y(values[i]));continue}
    const dx=(x(i)-x(i-1))/3
    g.bezierCurveTo(x(i-1)+dx,y(values[i-1]+slope(i-1)/3),
      x(i)-dx,y(values[i]-slope(i)/3),x(i),y(values[i]))
  }
}
function updateLive(){
  $('live').hidden=false
  const n=rows.length
  if(planned){
    $('progress').max=planned
    $('progress').value=n
  }else $('progress').removeAttribute('value')
  $('progressText').textContent='Episode '+n+(planned?' of '+planned:'')+
    (n&&rows[n-1].scenario?' · '+scenarioLabel(rows[n-1].scenario):'')
  $('liveStats').textContent=n?'Last reward  '+rows[n-1].total_reward.toFixed(2)+'   ·   Average reward  '+
    (rows.reduce((a,r)=>a+r.total_reward,0)/n).toFixed(2)+'   ·   '+rows[n-1].steps+' steps':'Waiting for the first episode…'
  const c=$('liveCurve'),w=c.clientWidth
  c.hidden=!n
  if(!n)return
  const width=w||c.clientWidth
  c.width=width*2;c.height=288
  const g=c.getContext('2d')
  g.scale(2,2)
  const data=rows.map(r=>r.total_reward),low=Math.min(...data),range=Math.max(...data)-low
  const x=i=>10+i*(width-20)/Math.max(n-1,1),y=v=>range?128-(v-low)*112/range:72
  trace(g,data,x,y)
  g.strokeStyle=css('--accent');g.lineWidth=3;g.stroke()
  g.fillStyle=g.strokeStyle;g.beginPath();g.arc(x(n-1),y(data[n-1]),5,0,Math.PI*2);g.fill()
}
function chart(){
  const canvas=$('history'),w=canvas.clientWidth,h=325
  if(!w)return
  const ratio=Math.min(2,devicePixelRatio)
  canvas.width=w*ratio;canvas.height=h*ratio
  const g=canvas.getContext('2d'),key=$('metric').value
  const data=windowRows(),n=data.length,values=data.map(r=>value(r,key))
  const name=$('metric').selectedOptions[0].text
  $('plotTitle').textContent=name+' by episode'
  $('tip').hidden=true
  $('count').textContent=n+' of '+rows.length+' episodes'
  $('point').textContent=n?'Hover, tap or use ← → to inspect':'Waiting for episode data'
  $('smooth').disabled=n<2
  const windowSize=Math.min(10,Math.max(2,Math.floor(n/2)))
  $('smooth').textContent=windowSize+'-episode mean'
  $('chartLegend').hidden=!n
  if(!n)return
  g.scale(ratio,ratio)
  const low=Math.min(...values),high=Math.max(...values)
  const pad=Math.max((high-low)*.18,Math.abs(high)*.015,.01)
  const min=key==='safe'?0:low-pad,max=key==='safe'?100:high+pad
  const x=i=>n===1?w/2:62+(w-88)*i/(n-1)
  const y=v=>276-239*(v-min)/(max-min)
  const color=css(tones[key]||'--accent')
  const avg=values.reduce((total,v)=>total+v,0)/n
  const i=focus<0?n-1:Math.min(focus,n-1)
  const format=v=>v.toFixed(key==='safe'?1:max-min<1?3:2)+(key==='safe'?'%':'')
  const diff=Number((values[i]-avg).toFixed(3))
  const delta=$('change')
  delta.textContent='Episode '+data[i].episode_num+'   '+(diff>=0?'+':'−')+Math.abs(diff).toFixed(2)+(key==='safe'?' pp':'')+' vs average'
  delta.className=diff<0?'down':diff>0?'up':'flat'
  $('average').textContent='Average '+name.toLowerCase()+'   '+format(avg)
  const smooth=n>=2&&$('smooth').getAttribute('aria-pressed')==='true'
  $('curveKey').textContent=smooth?'Solid curve · '+windowSize+'-episode mean':'Solid curve · individual episodes'
  g.font='14px Segoe UI';g.textAlign='right'
  for(let j=0;j<=4;j++){
    const v=min+(max-min)*j/4
    g.fillStyle=css('--line');g.fillRect(62,y(v),w-88,1)
    g.fillStyle=css('--muted');g.fillText(v.toFixed(max-min<1?3:1),52,y(v)+4,51)
  }
  g.textAlign='center'
  const ticks=Math.min(n,Math.max(2,Math.floor(w/92)))
  for(let j=0;j<ticks;j++){
    const k=Math.round(j*(n-1)/Math.max(ticks-1,1))
    g.fillText(data[k].episode_num,x(k),309)
  }
  g.lineJoin='round'
  trace(g,values,x,y)
  g.strokeStyle=smooth?color+'85':color;g.lineWidth=smooth?1.7:2.7;g.stroke()
  g.lineTo(x(n-1),276);g.lineTo(x(0),276);g.closePath()
  const fill=g.createLinearGradient(0,20,0,276)
  fill.addColorStop(0,color+'55');fill.addColorStop(1,color+'04')
  g.fillStyle=fill;g.fill()
  g.beginPath();g.setLineDash([6,5])
  g.moveTo(62,y(avg));g.lineTo(w-26,y(avg))
  g.lineWidth=1.5;g.strokeStyle=css('--muted');g.stroke();g.setLineDash([])
  const means=[]
  if(smooth){
    let sum=0
    values.forEach((v,j)=>{
      sum+=v-(j>=windowSize?values[j-windowSize]:0)
      if(j>=windowSize-1)means[j]=sum/windowSize
    })
    trace(g,means,x,y,windowSize-1)
    g.strokeStyle=color;g.lineWidth=3.2;g.stroke()
  }
  if(n<=25){
    g.fillStyle=color
    values.forEach((v,j)=>{g.beginPath();g.arc(x(j),y(v),3,0,Math.PI*2);g.fill()})
  }
  if(focus>=0){
    g.setLineDash([4,4]);g.lineWidth=1;g.strokeStyle=color
    g.beginPath();g.moveTo(x(i),12);g.lineTo(x(i),276);g.stroke()
    const tip=$('tip')
    tip.textContent='Episode '+data[i].episode_num+'\n'+name+'   '+format(values[i])
    if(data[i].scenario)tip.textContent+='\nScenario · '+scenarioLabel(data[i].scenario)
    if(means[i]!==undefined)tip.textContent+='\nRolling mean   '+format(means[i])
    if(i)tip.textContent+='\nPrevious episode   '+format(values[i-1])
    tip.hidden=false
    tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,x(i)+(x(i)>w/2?-tip.offsetWidth-12:12)))+'px'
    $('point').textContent=(data[i].scenario?scenarioLabel(data[i].scenario)+' · ':'')+
      data[i].steps+' steps · '+(data[i].terminated?'Collision':'Time limit')
  }
  g.beginPath();g.arc(x(i),y(values[i]),6,0,Math.PI*2);g.fillStyle=color;g.fill()
  g.setLineDash([]);g.strokeStyle=css('--card');g.lineWidth=2;g.stroke()
}

$('history').onpointermove=$('history').onpointerdown=e=>{
  focus=Math.max(0,Math.min(windowRows().length-1,Math.round((e.offsetX-62)*(windowRows().length-1)/(e.target.clientWidth-88))))
  chart()
}
$('history').onpointerleave=e=>{if(e.pointerType==='mouse'){focus=-1;chart()}}
$('history').onkeydown=e=>{
  if(!['ArrowLeft','ArrowRight'].includes(e.key))return
  e.preventDefault()
  const last=windowRows().length-1
  focus=Math.min(last,Math.max(0,(focus<0?last:focus)+(e.key==='ArrowLeft'?-1:1)))
  chart()
}
$('metric').onchange=$('period').onchange=()=>{focus=-1;render()}
// Compare equal, non-overlapping samples from the full run even when zoomed.
function rewardProgress(){
  const count=Math.min(10,Math.floor(rows.length/2))
  $('journey').hidden=!count
  if(!count)return
  const mean=sample=>sample.reduce((sum,row)=>sum+Number(row.total_reward),0)/count
  const start=mean(rows.slice(0,count)), latest=mean(rows.slice(-count))
  const gain=Number((latest-start).toFixed(1))
  $('spanInfo').textContent=count===1?'First and latest episode':'Average of the first and latest '+count+' episodes'
  $('firstReward').textContent=start.toFixed(1)
  $('lastReward').textContent=latest.toFixed(1)
  $('rewardGain').textContent=(gain>0?'+':'')+gain.toFixed(1)+' pts'
  $('rewardGain').dataset.sign=gain<0?'loss':gain>0?'gain':'flat'
}
function render(){
  rewardProgress()
  const scenarioCounts=rows.reduce((counts,row)=>{
    if(row.scenario)counts[row.scenario]=(counts[row.scenario]||0)+1
    return counts
  },{})
  $('scenarioBreakdown').textContent=Object.keys(scenarioCounts).length
    ?'Episode scenarios · '+Object.entries(scenarioCounts)
      .map(([scenario,count])=>scenarioLabel(scenario)+' '+count).join(' · ')
    :'Scenario details are unavailable for older run histories.'
  for(const option of $('metric').options){
    option.disabled=rows.length>0 && option.value!=='safe' && rows[0][option.value]==null
  }
  if($('metric').selectedOptions[0]?.disabled)$('metric').value='total_reward'
  chart()
  const data=windowRows()
  $('export').disabled=!rows.length
  const insight=$('takeaway')
  $('report').hidden=!data.length
  if(data.length){
    const best=data.reduce((a,b)=>b.total_reward>a.total_reward?b:a)
    let streak=0,longest=0
    for(const episode of data){
      streak=episode.terminated?0:streak+1
      longest=Math.max(longest,streak)
    }
    const completed=data.filter(r=>!r.terminated).length
    const survival=Math.max(...data.map(r=>r.steps))
    insight.replaceChildren()
    for(const [label,number,note] of [
      ['Peak reward',best.total_reward.toFixed(1),'Episode '+best.episode_num],
      ['Longest drive',survival,'decisions'],
      ['Collision-free',completed+' / '+data.length,'episodes completed'],
      ['Best streak',longest,'in a row']
    ]){
      const group=document.createElement('div')
      group.innerHTML='<dt>'+label+'</dt><dd>'+number+'</dd><small>'+note+'</small>'
      insight.append(group)
    }
  }
  $('averages').replaceChildren()
  for(const [key,label] of [['total_reward','Average reward'],['steps','Survival steps'],['safe','Collision-free']]){
    const card=document.createElement('button')
    card.className='stat'+(key===$('metric').value?' active':'')
    card.style.setProperty('--tone','var('+tones[key]+')')
    const v=data.map(r=>value(r,key)),avg=v.reduce((a,b)=>a+b,0)/v.length
    const sample=v.slice(-40),low=Math.min(...sample),range=Math.max(...sample)-low
    const path=sample.map((a,i)=>[i*116/Math.max(1,sample.length-1)+2,range?38-34*(a-low)/range:21].join(',')).join(' ')
    card.innerHTML='<small>'+label+'</small><strong>'+(v.length?avg.toFixed(1)+(key==='safe'?'%':''):'—')+'</strong><svg viewBox="0 0 120 42"><polyline points="'+path+'" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="none"/></svg>'
    const note=document.createElement('span')
    note.className='delta'
    const half=Math.floor(v.length/2)
    if(half){
      const mean=a=>a.reduce((x,y)=>x+y,0)/a.length
      const diff=mean(v.slice(-half))-mean(v.slice(0,half))
      const rounded=Number(diff.toFixed(1))
      note.textContent=(rounded>0?'↑ +':rounded<0?'↓ ':'')+rounded.toFixed(1)+(key==='safe'?' pp':'')+' · last vs first '+half
      note.classList.add(rounded>0?'up':rounded<0?'down':'flat')
    }else note.textContent='Waiting for comparison'
    card.append(note)
    card.onclick=()=>{$('metric').value=key;focus=-1;render();$('history').scrollIntoView({block:'nearest'})}
    $('averages').append(card)
  }
}

$('export').onclick=()=>{
  const keys=['episode_num','episode_seed','scenario','total_reward','steps','terminated','epsilon','avg_td_error','avg_q']
  const csv=[keys,...rows.map(r=>keys.map(k=>r[k]))].map(r=>r.join(',')).join('\n')
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}))
  a.download='arena-episodes.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
async function loadRun(){
  const id=$('runs').value
  const data=id?await api('/runs/'+id+'/metrics'):[]
  if(current||id!==$('runs').value)return
  rows=data;focus=-1;render()
}
async function history(){
  const list=await api('/runs')
  if(current)return
  $('runs').replaceChildren(...list.map(r=>new Option(r.label||new Date(r.created_at*1000).toLocaleString()+' · '+(r.args?.road==='mixed'?'Mixed scenarios':r.args?.road||'standard')+' · '+r.artifact_run_id.slice(0,5),r.artifact_run_id)))
  const training=list.find(run=>!run.artifact_run_id.startsWith('eval-'))
  if(training)$('runs').value=training.artifact_run_id
  await loadRun()
}
$('runs').onchange=loadRun
const fields=[
  ['episodes','Episodes',10,1,10000],['duration','Steps per episode',300,1,5000],
  ['vehicles_count','Traffic vehicles',15,1,50],['seed','Seed (optional)','',0,2147483647],
  ['learning_rate','Learning rate α',.1,.000001,1],['gamma','Discount γ',.99,0,1],
  ['epsilon_start','Initial ε',1,0,1],['epsilon_end','Final ε',.05,0,1],['epsilon_decay','Decay',.995,.000001,1]]
for(const [name,title,value,min,max] of fields){
  const label=document.createElement('label')
  label.textContent=title
  const input=document.createElement('input')
  Object.assign(input,{type:'number',name,value,min,max,step:max===1?'any':1,required:name!=='seed'})
  label.append(input);$('fields').append(label)
}
$('config').onsubmit=async e=>{
  e.preventDefault()
  const data=Object.fromEntries(new FormData(e.target))
  for(const [key] of fields)data[key]=data[key]===''?null:Number(data[key])
  for(const key of ['resume','warm_start'])data[key]=!!data[key]
  $('start').disabled=true
  try{planned=data.episodes;monitor((await api('/training/start',data)).run_id)}
  finally{$('start').disabled=!!current}
}
$('stop').onclick=async()=>{if(current)await api('/training/stop/'+current,{})}
function monitor(id){
  current=id;rows=[];focus=-1;render();updateLive()
  $('runs').replaceChildren(new Option('Live training',id))
  $('start').disabled=$('runs').disabled=true
  $('stop').disabled=false
  $('job').textContent='Training…'
  $('insights').querySelector('h2').textContent='Live insights'
  const socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws/training/'+id)
  socket.onmessage=e=>{
    const {type,data}=JSON.parse(e.data)
    if(type==='metric'){
      rows.push(data)
      updateLive()
      requestRender()
    }
    if(type==='status'&&data.status!=='running')finish(data.status)
  }
  socket.onclose=async()=>{
    if(current!==id)return
    try{
      const job=await api('/training/status/'+id)
      if(job.status==='running')setTimeout(()=>monitor(id),1500)
      else finish(job.status)
    }catch{finish('disconnected')}
  }
  function finish(status){
    if(current!==id)return
    current=null
    $('start').disabled=$('runs').disabled=false
    $('stop').disabled=true
    $('job').textContent='Run '+status
    $('live').hidden=true
    $('insights').querySelector('h2').textContent='Run insights'
    notify('Training '+status)
    history()
    policy()
  }
}
let scheduled=false
function requestRender(){
  if(!scheduled)requestAnimationFrame(()=>{scheduled=false;render()})
  scheduled=true
}

const features=[
  ['Scenario','Standard','City','Highway','Express'],
  ['Lane','1','2','3','4'],['Speed','Slow','Normal','Fast'],['Front gap','Close','Medium','Far'],
  ['Front relative speed','Slower','Similar','Faster'],['Left lane','Blocked','Clear'],
  ['Right lane','Blocked','Clear'],['Rear gap','Close','Safe']]
const inputs=features.map(([title,...options])=>{
  const label=document.createElement('label')
  label.textContent=title
  const select=document.createElement('select')
  options.forEach((name,i)=>select.add(new Option(name,i)))
  label.append(select);$('features').append(label)
  select.onchange=()=>{
    $('state').value=inputs.reduce((n,s)=>n*s.length+s.selectedIndex,0)
    inspect()
  }
  return select
})
let offset=0
function matrix(){
  if(!table)return
  const ids=table.values.map((row,i)=>i).filter(i=>!$('learned').checked||table.values[i].some(Boolean))
  const selected=Number($('state').value)
  offset=Math.min(Math.max(0,offset),Math.max(0,Math.floor((ids.length-1)/10)*10))
  $('pages').textContent=(ids.length?offset+1:0)+'–'+Math.min(offset+10,ids.length)+' of '+ids.length
  $('prev').disabled=!offset
  $('next').disabled=offset+10>=ids.length
  $('matrix').replaceChildren()
  for(const id of ids.slice(offset,offset+10)){
    const scores=table.values[id],tr=document.createElement('tr')
    const scenario=table.scenarios[Math.floor(id/table.states_per_scenario)]
    if(selected===id)tr.className='active'
    tr.innerHTML='<td>'+scenarioLabel(scenario)+'</td><td><button>#'+String(id).padStart(4,'0')+'</button></td>'+scores.map(v=>'<td class="'+(v===Math.max(...scores)&&scores.some(Boolean)?'best':'')+'" title="'+v+'">'+v.toFixed(3)+'</td>').join('')
    tr.onclick=()=>{$('state').value=id;inspect();$('policy').scrollIntoView()}
    $('matrix').append(tr)
  }
}
$('prev').onclick=()=>{offset-=10;matrix()}
$('next').onclick=()=>{offset+=10;matrix()}
$('learned').onchange=()=>{offset=0;matrix()}
function inspect(){
  let id=Math.min((table?.values.length||1)-1,Math.max(0,Math.trunc(Number($('state').value))))
  $('state').value=id
  const scores=table?.values[id]
  offset=Math.floor(($('learned').checked?table?.values.slice(0,id).filter(row=>row.some(Boolean)).length||0:id)/10)*10
  for(const s of [...inputs].reverse()){s.selectedIndex=id%s.length;id=Math.floor(id/s.length)}
  if(!scores)return
  const best=Math.max(...scores),low=Math.min(0,...scores),range=Math.max(0,best)-low||1
  $('values').replaceChildren()
  scores.forEach((v,i)=>{
    const row=document.createElement('div')
    row.className='qrow'
    row.title=String(v)
    row.innerHTML='<span>'+table.actions[i]+'</span><div class="track"><i style="left:'+100*(Math.min(v,0)-low)/range+'%;width:'+Math.abs(v)*100/range+'%;background:var('+(v===best?'--teal':'--accent')+')"></i></div><strong>'+v.toFixed(3)+'</strong>'
    $('values').append(row)
  })
  $('decision').textContent=scores.some(Boolean)?'Best action · '+table.actions.filter((_,i)=>scores[i]===best).join(' / '):'All five values are zero. The policy breaks ties randomly.'
  matrix()
}

$('state').onchange=inspect
function scenarioLabel(scenario){
  return ({standard:'Standard',city:'City',highway:'Highway',express:'Express'})[scenario]||'Unknown'
}
async function policy(){
  table=await api('/policy')
  $('state').max=table.values.length-1
  inspect()
}
$('reload').onclick=policy
async function notes(){
  const selected=$('docs').value
  const doc=await api('/documentation/'+selected)
  if(selected!==$('docs').value)return
  $('notes').innerHTML=DOMPurify.sanitize(marked.parse(doc.content))
  $('chapters').replaceChildren()
  $('notes').querySelectorAll('h2').forEach((heading,i)=>{
    heading.id='chapter-'+(i+1)
    const a=document.createElement('a')
    a.href='#'+heading.id
    a.textContent=heading.textContent
    $('chapters').append(a)
  })
}
async function documentation(){
  const docs=await api('/documentation')
  docs.forEach(d=>$('docs').add(new Option(d.filename.replace('.md','').replaceAll('_',' '),d.id)))
  $('docs').value='project'
  await notes()
}
$('docs').onchange=async()=>{await notes();$('guide').scrollIntoView()}
const sections=[...document.querySelectorAll('main>section')]
function nav(){
  const active=sections.filter(s=>s.getBoundingClientRect().top<=innerHeight*.28).pop()||sections[0]
  if(page===active.id)return
  page=active.id
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+page))
}
window.addEventListener('scroll',nav,{passive:true})
const reveal=new IntersectionObserver(entries=>{
  entries.forEach(entry=>{
    if(entry.isIntersecting){
      entry.target.classList.add('entered')
      reveal.unobserve(entry.target)
    }
  })
},{rootMargin:'0px 0px 40px'})
document.querySelectorAll('.scenes button,.routepreview,.report,.brief>div:first-child').forEach(e=>reveal.observe(e))
async function demos(){
  const d=await api('/demonstrations/summary')
  $('demos').textContent=d.num_episodes+' saved demos · '+d.total_transitions+' transitions'
}
window.addEventListener('focus',demos)
window.onresize=()=>{chart();if(current)updateLive()}
nav()
Promise.allSettled([documentation(),demos(),policy()]).then(results=>{
  const target=document.getElementById(location.hash.slice(1))
  if(target)target.scrollIntoView({behavior:'instant'})
  results.filter(r=>r.status==='rejected').forEach(r=>notify(r.reason.message))
})
api('/training/active').then(job=>{
  $('online').textContent='Local API online'
  $('online').className='status ok'
  if(job)monitor(job.run_id)
  else history()
}).catch(()=>{$('online').textContent='API offline'})
