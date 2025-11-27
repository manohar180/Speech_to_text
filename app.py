import os
import time
import re
import io
import logging
import warnings
from flask import Flask, render_template
from flask_socketio import SocketIO, emit
from faster_whisper import WhisperModel
from happytransformer import HappyTextToText, TTSettings
from styleformer import Styleformer

# --- 1. SILENCE THE NOISE (Clean Terminal Hack) ---
# This block removes the red/white warnings from Transformers
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("faster_whisper").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

print("\n🚀 INITIALIZING DEVFOGE ENGINE (CLEAN MODE)...")

# --- 2. LOAD MODELS ---
print("Step 1/3: Loading Whisper (STT)...")
stt_model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)

print("Step 2/3: Loading Grammar Model...")
grammar_model = HappyTextToText("T5", "vennify/t5-base-grammar-correction")
# Adjusted settings to stop the "max_length" warning
grammar_args = TTSettings(num_beams=1, min_length=1)

print("Step 3/3: Loading Styleformer...")
style_model = Styleformer(style=0)

print("✅ ENGINE READY. OPEN BROWSER: http://127.0.0.1:5000\n")

# --- 3. CLEANER ---
def clean_fillers(text):
    fillers = [
        r"\bumm\b", r"\buhh\b", r"\buh\b", r"\bhm+\b", r"\beh\b", 
        r"\bmatlab\b", r"\byou know\b", r"\bi mean\b", r"\blike\b"
    ]
    for filler in fillers:
        text = re.sub(filler + r"[\.,\?]*", "", text, flags=re.IGNORECASE)
    
    # Remove duplicates
    text = re.sub(r'\b(\w+)( \1\b)+', r'\1', text, flags=re.IGNORECASE)
    return text.strip()

# --- 4. PIPELINE ---
def run_pipeline(text, mode):
    clean_text = clean_fillers(text)
    final_output = clean_text

    if mode == "Formal":
        try:
            styled = style_model.transfer(clean_text)
            if styled: final_output = styled
        except:
            pass 
    elif mode == "Neutral":
        try:
            # We wrap this in a suppress block just in case
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                corrected = grammar_model.generate_text("grammar: " + clean_text, args=grammar_args).text
            if corrected: final_output = corrected
        except:
            pass
            
    return final_output

# --- 5. ROUTES ---
@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('audio_chunk')
def handle_audio(data):
    start_time = time.time()
    try:
        # STT
        audio_file = io.BytesIO(data['audio'])
        segments, info = stt_model.transcribe(
            audio_file,
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
            condition_on_previous_text=False
        )
        raw_text = " ".join([segment.text for segment in segments])
        
        if not raw_text: return

        # Process
        final_output = run_pipeline(raw_text, data.get('mode', 'Neutral'))

        # Metrics
        latency_ms = (time.time() - start_time) * 1000
        
        # This is the ONLY thing you will see in the terminal now
        print(f"⏱️  Processed in {latency_ms:.0f} ms | Mode: {data.get('mode', 'Neutral')}")

        emit('result', {
            "raw": raw_text,
            "final": final_output,
            "latency": f"{latency_ms:.0f} ms"
        })

    except Exception as e:
        print(f"❌ Error: {e}")

@socketio.on('regenerate_text')
def handle_text_regeneration(data):
    start_time = time.time()
    raw_input = data['text']
    final_output = run_pipeline(raw_input, data.get('mode', 'Neutral'))
    latency_ms = (time.time() - start_time) * 1000
    
    emit('result', {
        "raw": raw_input,
        "final": final_output,
        "latency": f"{latency_ms:.0f} ms"
    })

if __name__ == '__main__':
    socketio.run(app, debug=True, use_reloader=False, port=5000)