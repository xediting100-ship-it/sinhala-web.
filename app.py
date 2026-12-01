import os, re, json, math, shutil, tempfile, subprocess
from pathlib import Path
import streamlit as st
import pandas as pd
from openai import OpenAI

st.set_page_config(page_title="Sinhala Caption Studio", page_icon="🎬", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp {background: radial-gradient(ellipse at top left,#18233e 0%,#0a1020 55%,#080d18 100%); color:#f4f6fb;}
[data-testid="stSidebar"] {background:#0e1729;border-right:1px solid #26334d;}
.block-container {padding-top:2rem;max-width:1500px;}
h1,h2,h3 {letter-spacing:-.03em}
.hero {padding:24px 28px;border:1px solid #2c3d5d;border-radius:20px;background:linear-gradient(120deg,#172747,#111a2d 70%);margin-bottom:22px}
.hero p {color:#b7c4db;margin-bottom:0}
.pill {display:inline-block;padding:5px 10px;border-radius:99px;background:#21385f;color:#cfe1ff;font-size:12px;margin-right:6px}
.captionbox {background:#111d33;border:1px solid #2c3d5d;border-radius:14px;padding:14px 16px;margin:8px 0}
.muted {color:#9eacc4;font-size:13px}
.stButton>button,.stDownloadButton>button {border-radius:10px;font-weight:650;min-height:42px}
[data-testid="stMetric"] {background:#111d33;padding:12px;border-radius:12px;border:1px solid #293b59}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div><span class="pill">AI POWERED</span><span class="pill">SINHALA UNICODE</span><span class="pill">VIDEO SUBTITLES</span></div>
  <h1>🎬 Sinhala Caption Studio</h1>
  <p>Turn spoken Sinhala into editable captions, style them for social video, and export subtitles or a captioned MP4.</p>
</div>
""", unsafe_allow_html=True)

def get_client(key):
    return OpenAI(api_key=key)

def ffmpeg_ok():
    return shutil.which("ffmpeg") is not None

def srt_time(sec):
    ms=max(0,int(round(float(sec)*1000)))
    h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def build_srt(rows):
    parts=[]
    for i,r in enumerate(rows,1):
        start=max(0,float(r["start"])); end=max(start+.08,float(r["end"]))
        parts += [str(i),f"{srt_time(start)} --> {srt_time(end)}",str(r["text"]).strip(),""]
    return "\n".join(parts)

def split_words(rows, max_words=3):
    result=[]
    for row in rows:
        words=str(row["text"]).split()
        if len(words)<=max_words:
            result.append(dict(row)); continue
        duration=max(.2,float(row["end"])-float(row["start"]))
        groups=[words[i:i+max_words] for i in range(0,len(words),max_words)]
        for j,g in enumerate(groups):
            a=float(row["start"])+duration*j/len(groups)
            b=float(row["start"])+duration*(j+1)/len(groups)
            result.append({"start":a,"end":b,"text":" ".join(g)})
    return result

def ai_rewrite(client, rows, style, model):
    guidance={
      "Natural spoken Sinhala":"Use natural, everyday Sri Lankan Sinhala. Keep the speaker's meaning and tone.",
      "Formal Sinhala":"Rewrite in clear, grammatically correct formal Sinhala without changing the meaning.",
      "Short social video captions":"Make each line concise and easy to read on a short video. Preserve the meaning.",
      "Correct spelling only":"Keep wording as close to speech as possible. Correct only obvious spelling and Unicode issues."
    }[style]
    prompt=("Edit the following speech-recognition lines into Sinhala Unicode. "+guidance+
      f" Return ONLY a JSON array of exactly {len(rows)} strings in the same order. No numbering or explanations.\n"+
      "\n".join(f"{i+1}. {r['text']}" for i,r in enumerate(rows)))
    res=client.chat.completions.create(model=model,temperature=.15,
      messages=[{"role":"system","content":"You are a careful Sri Lankan Sinhala transcription editor. Respond with valid JSON only."},
                {"role":"user","content":prompt}])
    raw=res.choices[0].message.content.strip()
    raw=re.sub(r"^```(?:json)?|```$","",raw,flags=re.I).strip()
    out=json.loads(raw)
    if not isinstance(out,list) or len(out)!=len(rows): raise ValueError("AI returned an unexpected caption count.")
    return [str(x) for x in out]

def singlish_to_sinhala(client, text, model):
    res=client.chat.completions.create(model=model,temperature=.1,
      messages=[{"role":"system","content":"Convert Sri Lankan Singlish written with Latin letters into natural Sinhala Unicode. Return only the Sinhala text. Preserve names and meaning."},
                {"role":"user","content":text}])
    return res.choices[0].message.content.strip()

def extract_audio(video, audio):
    subprocess.run(["ffmpeg","-y","-i",str(video),"-vn","-ac","1","-ar","16000","-b:a","64k",str(audio)],
                   check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)

def render_video(video, rows, font_file, size, margin, position, preset, output):
    work=Path(tempfile.mkdtemp(prefix="sinhala_caption_"))
    srt=work/"captions.srt"; srt.write_text(build_srt(rows),encoding="utf-8")
    font=work/"SinhalaFont.ttf"; font.write_bytes(font_file)
    # Position and aspect ratio presets are applied before subtitle rendering.
    filters=[]
    if preset=="Vertical 9:16 (Reels/TikTok)":
        filters.append("scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2")
    elif preset=="Square 1:1":
        filters.append("scale=1080:1080:force_original_aspect_ratio=decrease,pad=1080:1080:(ow-iw)/2:(oh-ih)/2")
    elif preset=="Landscape 16:9":
        filters.append("scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2")
    srtarg=str(srt).replace("\\","/").replace(":","\\:")
    fontdir=str(work).replace("\\","/").replace(":","\\:")
    align={"Bottom":2,"Center":5,"Top":8}[position]
    style=f"FontName=SinhalaFont,FontSize={size},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment={align},MarginV={margin},Bold=1"
    filters.append(f"subtitles='{srtarg}':fontsdir='{fontdir}':force_style='{style}'")
    vf=",".join(filters)
    subprocess.run(["ffmpeg","-y","-i",str(video),"-vf",vf,"-c:v","libx264","-preset","veryfast","-crf","20","-c:a","aac","-b:a","192k","-movflags","+faststart",str(output)],
                   check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    return work

with st.sidebar:
    st.header("⚙️ Studio settings")
    api_key=st.text_input("OpenAI API key",type="password",value=os.getenv("OPENAI_API_KEY",""))
    st.caption("Key stays in this app session. Do not share it or publish it in source code.")
    model=st.selectbox("AI wording model",["gpt-4o-mini","gpt-4.1-mini"])
    style=st.selectbox("Sinhala wording style",["Natural spoken Sinhala","Formal Sinhala","Short social video captions","Correct spelling only"])
    st.divider()
    st.subheader("Caption appearance")
    font_size=st.slider("Font size",18,64,36)
    position=st.selectbox("Caption position",["Bottom","Center","Top"])
    margin=st.slider("Position margin",10,200,55)
    preset=st.selectbox("Video format",["Keep original size","Vertical 9:16 (Reels/TikTok)","Square 1:1","Landscape 16:9"])
    st.caption("Burned-in captions use the Sinhala TTF font uploaded in the export section.")

for k,v in {"segments":[],"video_path":None,"video_name":None,"font_bytes":None}.items():
    if k not in st.session_state: st.session_state[k]=v

tabs=st.tabs(["① Upload & Transcribe","② Edit & Style","③ Singlish Converter","④ Export"])

with tabs[0]:
    st.subheader("Upload your video")
    upload=st.file_uploader("Choose a video file",type=["mp4","mov","m4v","webm","avi"],key="video_upload")
    if upload:
        temp=Path(tempfile.gettempdir())/"sinhala_caption_studio"; temp.mkdir(exist_ok=True)
        path=temp/("uploaded_video"+(Path(upload.name).suffix or ".mp4"))
        path.write_bytes(upload.getbuffer())
        st.session_state.video_path=str(path); st.session_state.video_name=upload.name
        st.video(upload)
        st.success(f"Ready: {upload.name}")
    a,b=st.columns([1,2])
    with a:
        transcribe=st.button("🎙️ Generate Sinhala captions",type="primary",use_container_width=True,
                             disabled=not bool(st.session_state.video_path))
    with b:
        st.markdown('<p class="muted">The app extracts audio, recognizes speech, then creates editable timestamped subtitle segments.</p>',unsafe_allow_html=True)
    if transcribe:
        if not api_key: st.error("Add your OpenAI API key in the sidebar.")
        elif not ffmpeg_ok(): st.error("FFmpeg is missing. Install FFmpeg and add it to PATH.")
        else:
            try:
                client=get_client(api_key)
                audio=Path(tempfile.gettempdir())/"sinhala_caption_audio.mp3"
                with st.spinner("Extracting audio and recognizing Sinhala speech..."):
                    extract_audio(st.session_state.video_path,audio)
                    with open(audio,"rb") as f:
                        tr=client.audio.transcriptions.create(model="whisper-1",file=f,language="si",response_format="verbose_json")
                    segs=getattr(tr,"segments",None) or []
                    rows=[{"start":float(s.start),"end":float(s.end),"text":str(s.text).strip()} for s in segs]
                    if not rows:
                        tx=str(getattr(tr,"text","")).strip()
                        if tx: rows=[{"start":0.0,"end":5.0,"text":tx}]
                    st.session_state.segments=rows
                if rows: st.success(f"Created {len(rows)} caption segments. Review them in the Edit & Style tab.")
                else: st.warning("No speech detected. Try a clearer video with less background noise.")
            except Exception as e: st.error(f"Transcription error: {e}")
    if st.session_state.segments:
        st.metric("Caption segments",len(st.session_state.segments))
        st.download_button("Download current SRT",build_srt(st.session_state.segments),file_name="sinhala_captions.srt",mime="application/x-subrip")

with tabs[1]:
    st.subheader("Caption timeline & editor")
    if not st.session_state.segments:
        st.info("Upload a video and generate captions first.")
    else:
        st.markdown("Edit the start/end time and Sinhala wording. Timing values are in seconds.")
        df=pd.DataFrame(st.session_state.segments)
        edited=st.data_editor(df,num_rows="dynamic",use_container_width=True,key="timeline_editor",
            column_config={
              "start":st.column_config.NumberColumn("Start (sec)",min_value=0.0,step=.05,format="%.2f"),
              "end":st.column_config.NumberColumn("End (sec)",min_value=0.0,step=.05,format="%.2f"),
              "text":st.column_config.TextColumn("Sinhala Unicode caption",width="large")
            })
        c1,c2,c3=st.columns(3)
        with c1:
            if st.button("💾 Save timeline edits",use_container_width=True):
                try:
                    rows=edited.to_dict("records")
                    st.session_state.segments=[{"start":float(r["start"]),"end":max(float(r["start"])+.08,float(r["end"])),"text":str(r["text"])} for r in rows]
                    st.success("Timeline saved.")
                except Exception as e: st.error(f"Check timing values: {e}")
        with c2:
            if st.button("✨ Improve Sinhala wording",use_container_width=True):
                if not api_key: st.error("Add your API key in the sidebar.")
                else:
                    try:
                        with st.spinner("Improving Sinhala wording..."):
                            client=get_client(api_key)
                            texts=ai_rewrite(client,st.session_state.segments,style,model)
                            for row,txt in zip(st.session_state.segments,texts): row["text"]=txt
                        st.success("Wording updated. Check the result.")
                    except Exception as e: st.error(f"Could not improve wording: {e}")
        with c3:
            if st.button("🔤 Split into short caption chunks",use_container_width=True):
                st.session_state.segments=split_words(st.session_state.segments,3)
                st.success("Caption segments split into shorter chunks.")
                st.rerun()
        st.divider()
        st.subheader("Live text preview")
        for i,r in enumerate(st.session_state.segments):
            st.markdown(f'<div class="captionbox"><span class="muted">#{i+1} · {r["start"]:.2f}s — {r["end"]:.2f}s</span><br><span style="font-size:{font_size}px;font-weight:750">{r["text"]}</span></div>',unsafe_allow_html=True)

with tabs[2]:
    st.subheader("Singlish → Sinhala Unicode")
    st.write("Type Sinhala using English letters. AI converts it into Sinhala Unicode. Review names and slang before using it.")
    singlish=st.text_area("Enter Singlish text",placeholder="Example: mata oyawa hamu una eka godak sathutak",height=130)
    if st.button("Convert to Sinhala Unicode",type="primary"):
        if not api_key: st.error("Add your OpenAI API key in the sidebar.")
        elif not singlish.strip(): st.warning("Enter some text first.")
        else:
            try:
                with st.spinner("Converting..."):
                    converted=singlish_to_sinhala(get_client(api_key),singlish,model)
                st.text_area("Sinhala Unicode result",value=converted,height=130)
                st.download_button("Download converted text",converted,file_name="sinhala_unicode.txt",mime="text/plain")
            except Exception as e: st.error(f"Conversion failed: {e}")

with tabs[3]:
    st.subheader("Export your finished captions")
    if not st.session_state.segments:
        st.info("Generate captions before exporting.")
    else:
        rows=st.session_state.segments
        srt=build_srt(rows)
        vtt="WEBVTT\n\n"+"\n\n".join(f"{srt_time(r['start']).replace(',','.') } --> {srt_time(r['end']).replace(',','.')}\n{r['text']}" for r in rows)
        txt="\n".join(r["text"] for r in rows)
        j=json.dumps(rows,ensure_ascii=False,indent=2)
        x1,x2,x3,x4=st.columns(4)
        x1.download_button("⬇️ SRT",srt,"sinhala_captions.srt","application/x-subrip",use_container_width=True)
        x2.download_button("⬇️ VTT",vtt,"sinhala_captions.vtt","text/vtt",use_container_width=True)
        x3.download_button("⬇️ TXT",txt,"sinhala_captions.txt","text/plain",use_container_width=True)
        x4.download_button("⬇️ JSON",j,"sinhala_captions.json","application/json",use_container_width=True)
        st.divider()
        st.subheader("Burn captions into MP4")
        st.write("Upload a Sinhala Unicode TTF font (for example, Noto Sans Sinhala) so letters render correctly.")
        font=st.file_uploader("Sinhala font (.ttf)",type=["ttf"],key="font_upload")
        if font: st.session_state.font_bytes=font.getvalue()
        if st.button("🎞️ Render captioned MP4",type="primary",use_container_width=True):
            if not st.session_state.video_path: st.error("Upload the original video first.")
            elif not st.session_state.font_bytes: st.error("Upload a Sinhala .ttf font first.")
            elif not ffmpeg_ok(): st.error("FFmpeg is not installed.")
            else:
                output=Path(tempfile.gettempdir())/"sinhala_captioned_final.mp4"
                try:
                    with st.spinner("Rendering MP4. Rendering time depends on video length and computer performance..."):
                        render_video(st.session_state.video_path,rows,st.session_state.font_bytes,font_size,margin,position,preset,output)
                    st.success("Your captioned video is ready.")
                    st.video(str(output))
                    st.download_button("⬇️ Download captioned MP4",output.read_bytes(),"sinhala_captioned_video.mp4","video/mp4",use_container_width=True)
                except subprocess.CalledProcessError as e:
                    detail=(e.stderr or b"").decode("utf-8",errors="ignore")[-3000:]
                    st.error("FFmpeg could not render this video. Check FFmpeg subtitle support and your Sinhala font.")
                    st.code(detail)
                except Exception as e: st.error(f"Export failed: {e}")

st.divider()
st.markdown('<p class="muted">Sinhala Caption Studio · AI transcription may mishear names, slang, numbers, or overlapping speech. Always review captions before publishing. This app processes video locally; audio is sent to the configured AI API for transcription.</p>',unsafe_allow_html=True)
