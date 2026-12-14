const callButton=get('call'), callState=get('callstate')
let current=null
if(location.port!=='8765') get('speed').hidden=get('callbar').hidden=false
function controls(active){
 get('callbar').classList.toggle('busy',active)
 callButton.textContent=active?'End call':'Start voice call'
 for(const el of [field,get("fast"),form.querySelector('button'),get('language'),get('locale'),get('voice'),get('stop')])el.disabled=active
 mic.disabled=active||!Speech
}
async function hangup(message){
 const session=current
 if(!session)return
 current=null
 if(token)get("approval").hidden=false
 callState.textContent=message
 session.timers.forEach(clearInterval)
 session.ctx?.close()
 session.audio.remove()
 session.track?.stop()
 await session.room.disconnect()
 controls(false)
}
callButton.onclick=async()=>{
 if(current)return hangup('Call ended')
 if(token||form.querySelector('button').disabled||mic.disabled&&Speech){
   callState.textContent='Finish the current request first.'
   return
 }
 get('stop').click()
 controls(true)
 const lk=window.LivekitClient
 const room=new lk.Room()
 const audio=document.createElement('audio')
 audio.autoplay=true
 document.body.append(audio)
 const session=current={room,audio,timers:[]}
 try{session.ctx=new AudioContext();session.ctx.resume()}catch{}
 callState.textContent='Allow microphone access…'
 try{
   room.on(lk.RoomEvent.TrackSubscribed,track=>{
     if(track.kind==='audio') {
       track.attach(audio)
       watchAudio(session,track,false)
       audio.play().catch(()=>{audio.controls=true;callState.textContent='Press play to hear audio'})
     }
   })
   room.on(lk.RoomEvent.DataReceived,(bytes,participant)=>{
     if(session!==current||participant?.identity!=='agent')return
     const data=JSON.parse(new TextDecoder().decode(bytes))
     if(data.status==='Hearing you…'){
       Object.assign(session,{frozen:false,armed:false,logged:false,metrics:null,wait:null})
     }
     if(data.status==='Transcribing…')session.frozen=true
     if(data.result)session.armed=true
     if(data.metrics){
       session.route=data.route
       session.metrics=data.metrics
       showTiming(session)
     }
     if(data.status)callState.textContent=data.status
     if(data.transcript)line(data.transcript,true)
     if(data.result){renderReply(data.result,false); if(data.result.token)get("approval").hidden=true}
     if(data.review)hangup('Review the request below.')
   })
   room.on(lk.RoomEvent.ParticipantDisconnected,()=>{if(current===session)hangup('Agent disconnected')})
   room.on(lk.RoomEvent.Disconnected,()=>{if(current===session)hangup('Disconnected')})
   const track=await lk.createLocalAudioTrack({echoCancellation:true,noiseSuppression:true,autoGainControl:true})
   if(session!==current){track.stop();return}
   session.track=track
   watchAudio(session,track,true)
   callState.textContent='Connecting…'
   const response=await fetch('/call',{method:'POST',headers:{'Content-Type':'application/json'},
     body:JSON.stringify({fast:get("fast").checked,order,language:get('language').value,locale:get('locale').value,lastLanguage})})
   if(!response.ok)throw Error('Check local LiveKit server')
   const access=await response.json()
   if(current!==session)return
   await room.connect(access.url,access.token)
   if(current!==session){await room.disconnect();return}
   await room.localParticipant.publishTrack(track)
 }catch(error){
   if(current===session)await hangup(error.name==='NotAllowedError'?'Allow microphone access and retry.':'Unable to connect. Check microphone and LiveKit.')
 }
}
window.addEventListener('pagehide',()=>hangup('Call ended'))

// Only timing data is kept, in memory, for the current tab.
const samples=[]
function showTiming(session) {
 const m=session.metrics
 if(!m||session.logged)return
 const ms=session.wait
 const panel=get('latency')
 panel.replaceChildren()
 const heading=document.createElement('summary')
 heading.textContent=ms==null?'Server to first frame · '+m.server+' ms':'Voice response · '+ms+' ms'
 panel.append(heading)
 if(ms!=null){
   session.logged=true
   samples.push({route:session.route,ms,...m})
 }
 const times=samples.map(x=>x.ms).sort((a,b)=>a-b)
 const n=times.length
 const stats=document.createElement('small')
 stats.textContent=session.route+' · '+n+' measured turns'+(n?' · Median '+Math.round((times[Math.floor((n-1)/2)]+times[Math.floor(n/2)])/2)+' ms':'')+(n>=20?' · P95 '+times[Math.ceil(n*.95)-1]+' ms':'')
 panel.append(stats)
 const labels={silence:'End-of-speech pause',transcription:'Speech recognition',routing:'Tool selection',database:'Order lookup',retrieval:'Policy search',generation:'Policy answer',synthesis:'Speech synthesis'}
 const max=Math.max(1,...Object.keys(labels).map(k=>m[k]||0))
 for(const [key,name] of Object.entries(labels)){
   if(m[key]==null)continue
   const row=document.createElement('div')
   row.className='timingRow'
   const bar=document.createElement('meter')
   bar.max=max; bar.value=m[key]
   row.append(name,bar,m[key]+' ms')
   panel.append(row)
 }
 const note=document.createElement('small')
 note.textContent='Server processing: '+m.server+' ms from detected turn end to first audio frame. Voice response estimates the gap between mic and reply audio. Background noise can affect it.'
 const exportButton=document.createElement('button')
 exportButton.textContent='Export timings'
 exportButton.onclick=()=>{
   const link=document.createElement('a')
   link.href=URL.createObjectURL(new Blob([JSON.stringify(samples,null,2)],{type:'application/json'}))
   link.download='voxdesk-timings.json';link.click()
   setTimeout(()=>URL.revokeObjectURL(link.href),1000)
 }
 panel.append(note,document.createElement('br'),exportButton)
 panel.hidden=false
}
function watchAudio(session,track,local){
 if(!session.ctx)return
 const ctx=session.ctx
 const node=ctx.createMediaStreamSource(new MediaStream([track.mediaStreamTrack]))
 const meter=ctx.createAnalyser()
 meter.fftSize=512
 node.connect(meter)
 const values=new Float32Array(512)
 const timer=setInterval(()=>{
   meter.getFloatTimeDomainData(values)
   if(!values.some(x=>Math.abs(x)>.012))return
   if(local&&!session.frozen)session.lastSound=performance.now()
   if(!local&&session.armed&&session.lastSound){
     session.armed=false
     session.wait=Math.round(performance.now()-session.lastSound)
     showTiming(session)
   }
 },10)
 session.timers.push(timer)
}
