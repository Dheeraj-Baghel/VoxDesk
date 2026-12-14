const {chromium}=require('playwright-core');
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+process.cwd()+'/input.wav%noloop','--autoplay-policy=no-user-gesture-required']})
try{
for(let i=0;i<3;i++){
const page=await browser.newPage()
page.on("pageerror",e=>console.log(e.message))
await page.goto('http://127.0.0.1:8766')
await page.evaluate(()=>{
 const ctx=new AudioContext()
 const old=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
 function watch(stream,key){
 const meter=ctx.createAnalyser();meter.fftSize=512
 const source=ctx.createMediaStreamSource(stream);source.connect(meter)
 const a=new Float32Array(512)
 setInterval(()=>{meter.getFloatTimeDomainData(a)
 if(a.some(x=>Math.abs(x)>.012)){
 if(key==='in'&&!window.end)window.start=performance.now()
 if(key==='out'&&window.start&&!window.end)window.end=performance.now()
 }},10)
 }
 navigator.mediaDevices.getUserMedia=async c=>{let stream=await old(c);watch(stream,"in");return stream}
 const poll=setInterval(()=>{
 const s=document.querySelector('audio')?.srcObject
 if(s&&s.getAudioTracks().length){watch(s,'out');clearInterval(poll)}
 },30)
})
if(process.argv.includes('--normal'))await page.uncheck('#fast')
await page.click('#call')
await page.waitForFunction(()=>window.end>0,null,{timeout:19000}).catch(()=>{})
await page.waitForTimeout(350)
console.log(await page.evaluate(()=>({ms:Math.round(window.end-window.start),state:document.querySelector('#callstate').innerText,reply:document.querySelector('#log').innerText.slice(-165),metrics:document.querySelector('#latency')?.textContent})))
await page.click('#call');await page.close()
}
}finally{await browser.close()}
})()
