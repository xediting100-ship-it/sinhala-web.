# Sinhala Caption Studio — Final Source Package

This is a full working source project for a Sinhala captioning web app.

## Features
- Upload and preview MP4/MOV/M4V/WEBM/AVI video
- Sinhala speech transcription with timestamped segments (OpenAI Whisper API)
- AI Sinhala Unicode wording refinement: natural, formal, short social captions, spelling-only
- Editable caption text and timeline timestamps
- Split captions into short chunks
- Singlish-to-Sinhala Unicode conversion
- Live caption text preview
- Export SRT, WebVTT, TXT, JSON
- Burn Sinhala subtitles into MP4 with a selected TTF font
- Output aspect presets: original, vertical 9:16, square 1:1, landscape 16:9
- Caption font size, alignment/position and margin controls

## Requirements
- Python 3.10+
- FFmpeg installed and available on PATH
- OpenAI API key with API access/billing
- Internet connection for AI features

## Windows setup
1. Install Python 3.10+.
2. Install FFmpeg and add its `bin` directory to PATH.
3. Extract this ZIP.
4. Open Command Prompt in this folder.
5. Run:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL shown in the terminal (normally http://localhost:8501).

## macOS / Linux setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Install FFmpeg with your system package manager first.

## API key
Enter your OpenAI API key in the app's sidebar. The key is not saved by the app. Never put a real API key in source code or commit it to Git.

## Sinhala font
For MP4 burn-in, upload a Sinhala Unicode TrueType font (`.ttf`), such as Noto Sans Sinhala. FFmpeg needs subtitle/ASS support (commonly provided by builds that include libass).

## Important scope / deployment
This package is a runnable local web application source, not a publicly hosted SaaS URL. Public launch still requires deployment to a server, domain/HTTPS, secret management, authentication, file-size/time limits, storage cleanup, usage/billing controls, and testing on real Sinhala video samples. The application does not include a hosted API key or hosting account.

## Accuracy
Sinhala speech recognition can vary with microphone quality, accent, background noise, code-switching and multiple speakers. Review every caption before publishing. AI wording improvement may rephrase the original spoken wording.
