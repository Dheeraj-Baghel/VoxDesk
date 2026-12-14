"""Local or cloud LiveKit rooms. One agent participant per browser call."""
import asyncio
import atexit
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from latency import trace
from datetime import timedelta
from pathlib import Path

from livekit import api, rtc
from livekit.plugins import silero
from livekit.agents import vad
from groq import AsyncGroq

URL = "ws://127.0.0.1:7880"
SECRET = secrets.token_hex(32)
startup = threading.Lock()
process = None
calls = set()

def jwt(room, identity, cfg):
    return (api.AccessToken(cfg.key or "voxdesk", cfg.secret or SECRET).with_identity(identity)
            .with_ttl(timedelta(minutes=5))
            .with_grants(api.VideoGrants(room_join=True,room=room)).to_jwt())

def start_local(cfg):
    global process
    with startup:
        if cfg.transport=="local" and (process is None or process.poll() is not None):
            binary = shutil.which("livekit-server") or "/opt/homebrew/bin/livekit-server"
            config = {"logging":{"level":"warn"},"bind_addresses":["127.0.0.1"],"keys":{"voxdesk":SECRET},
                      "rtc":{"node_ip":"127.0.0.1","use_external_ip":False,
                             "tcp_port":7881,"udp_port":7882,"enable_loopback_candidate":True}}
            process = subprocess.Popen([binary],env={**os.environ,"LIVEKIT_CONFIG":json.dumps(config)},
                                       stdout=subprocess.DEVNULL)
            atexit.register(process.terminate)
            time.sleep(.6)
            if process.poll() is not None:
                raise RuntimeError("LiveKit server unavailable")

async def connect(answer, cfg, order, language, last, locale, fast=True):
    if cfg.transport=="local":
        await asyncio.to_thread(start_local,cfg)
    return await asyncio.wait_for(join(answer,cfg,order,language,last,locale,fast),16)

async def shutdown():
    global process
    tasks=list(calls)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks,return_exceptions=True)
    if process and process.poll() is None:
        process.terminate()
        await asyncio.to_thread(process.wait,5)
    process=None

def synthesize(text,lang):
    # No shell interpolation. Temporary PCM file is deleted after each reply.
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"speech.wav"
        subprocess.run(["/usr/bin/say","-v","Lekha" if lang=="hi" else "Rishi",
                        "-o",str(path),"--file-format=WAVE","--data-format=LEI16@24000"],
                       input=text.encode(),timeout=18,check=True)
        with wave.open(str(path)) as wav:
            return wav.readframes(wav.getnframes())

async def join(answer,cfg,order,language,last,locale,fast):
    if len(calls)>=4:
        raise RuntimeError("Too many calls")
    key=cfg.groq
    name="vox-"+secrets.token_hex(12)
    room=rtc.Room()
    ended=asyncio.Event()
    source=rtc.AudioSource(24000,1,queue_size_ms=120)
    speech=silero.VAD.load(min_speech_duration=.18,min_silence_duration=.55,max_buffered_speech=30)
    participants=[]
    state={"order":order,"last":last,"pending":False}
    client=AsyncGroq(api_key=key,timeout=15,max_retries=0)

    async def send(**data):
        await room.local_participant.publish_data(json.dumps(data).encode(),reliable=True)

    async def respond(frames,silence):
        started=time.perf_counter()
        metrics={"silence":round(silence*1000)}
        trace.set(metrics)
        try:
            await send(status="Transcribing…")
            stage=time.perf_counter()
            wav=rtc.combine_audio_frames(frames).to_wav_bytes()
            transcript=await client.audio.transcriptions.create(
                file=("turn.wav",wav),model="whisper-large-v3-turbo",
                language=locale,temperature=0,
                prompt="ग्राहक सेवा: रिफंड, रिटर्न, वारंटी, ऑर्डर नंबर, डिलीवरी, शिपिंग, कीबोर्ड, हेडफ़ोन, पता और टिकट।" if locale=="hi" else "")
            metrics["transcription"]=round((time.perf_counter()-stage)*1000)
            text=transcript.text.strip()
            text=re.sub(r'(?<!\d)\d(?:[ -]\d){3}(?!\d)',lambda m:re.sub(r'\D','',m.group()),text)
            if not text or len(text)>300:
                await send(status="Please repeat a shorter question.")
                return
            await send(transcript=text,status="Checking…")
            # No pending token is passed here. Voice alone cannot commit a change.
            result=await asyncio.to_thread(answer,text,key,state["order"],language,state["last"],fast=fast)
            state.update(order=result["order"],last=result["language"],pending=bool(result.get("token")))
            await send(result=result,status="Preparing audio…")
            stage=time.perf_counter()
            if cfg.sarvam:
                from backend.sarvam import speak
                pcm=await speak(result["reply"],state["last"],cfg.sarvam)
            else:
                pcm=await asyncio.to_thread(synthesize,result["reply"],state["last"])
            metrics["synthesis"]=round((time.perf_counter()-stage)*1000)
            if not pcm:
                raise ValueError("Empty speech")
            await send(status="Speaking · interrupt anytime")
            for i in range(0,len(pcm),960):
                block=pcm[i:i+960]
                await source.capture_frame(rtc.AudioFrame(block,24000,1,len(block)//2))
                if i==0:
                    metrics["server"]=round((time.perf_counter()-started)*1000)
                    await send(metrics=metrics,route=result["mode"])
            await source.wait_for_playout()
            await send(status="Listening…")
        except asyncio.CancelledError:
            source.clear_queue()
            raise
        except Exception as error:
            print("Voice turn:",type(error).__name__,getattr(error,"status_code",""),flush=True)
            await send(status="Voice turn failed. Try again or type.")
        finally:
            if state["pending"]:
                await send(review=True,status="Review the request below.")
                ended.set()

    async def listen(track):
        audio=rtc.AudioStream(track,sample_rate=16000,num_channels=1)
        stream=speech.stream()
        async def feed():
            async for event in audio:
                stream.push_frame(event.frame)
            stream.end_input()
        pump=asyncio.create_task(feed())
        turn=None
        try:
            await send(status="Listening…")
            async for event in stream:
                if event.type==vad.VADEventType.START_OF_SPEECH:
                    if turn and not turn.done():
                        turn.cancel()
                        await asyncio.gather(turn,return_exceptions=True)
                    if state["pending"]:
                        break
                    await send(status="Hearing you…")
                elif event.type==vad.VADEventType.END_OF_SPEECH and not state["pending"]:
                    turn=asyncio.create_task(respond(event.frames,event.silence_duration))
        finally:
            pump.cancel()
            if turn:
                turn.cancel()
                await asyncio.gather(turn,return_exceptions=True)
            await audio.aclose()
            await stream.aclose()
            ended.set()

    @room.on("track_subscribed")
    def subscribed(track,publication,participant):
        if participant.identity=="caller" and track.kind==rtc.TrackKind.KIND_AUDIO and not participants:
            participants.append(asyncio.create_task(listen(track)))

    @room.on("participant_disconnected")
    def left(participant):
        ended.set()

    async def cleanup():
        try:
            await asyncio.wait_for(ended.wait(),timeout=180 if cfg.sarvam or cfg.transport=="cloud" else 1200)
        except asyncio.TimeoutError:
            pass
        finally:
            for task in participants:
                task.cancel()
            await asyncio.gather(*participants,return_exceptions=True)
            await client.close()
            await room.disconnect()
            await source.aclose()

    try:
        await room.connect(cfg.url or URL,jwt(name,"agent",cfg))
        track=rtc.LocalAudioTrack.create_audio_track("VoxDesk",source)
        await room.local_participant.publish_track(track,rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
    except BaseException:
        await client.close()
        await source.aclose()
        await room.disconnect()
        raise
    task=asyncio.create_task(cleanup())
    calls.add(task)
    task.add_done_callback(calls.discard)
    asyncio.get_running_loop().call_later(35,lambda: ended.set() if not participants else None)
    return {"url":cfg.url or URL,"token":jwt(name,"caller",cfg)}
