const socket = io();
const startBtn = document.getElementById('startBtn');
const stopBtn = document.getElementById('stopBtn');
const regenBtn = document.getElementById('regenBtn');
const copyBtn = document.getElementById('copyBtn');
const statusDiv = document.getElementById('status');
const rawTextArea = document.getElementById('rawText');
const finalDiv = document.getElementById('finalText');
const latencySpan = document.getElementById('latency');

let mediaRecorder;
let audioChunks = [];
let recognition; 

// --- 1. SETUP LIVE PREVIEW (Browser Native) ---
if ('webkitSpeechRecognition' in window) {
    recognition = new webkitSpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event) => {
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; ++i) {
            interim += event.results[i][0].transcript;
        }
        if(interim) rawTextArea.value = interim;
    };
} else {
    rawTextArea.placeholder = "Live preview not available. Backend will still process audio.";
}

// --- 2. START RECORDING ---
startBtn.addEventListener('click', async () => {
    // UI Updates
    statusDiv.textContent = "🔴 Recording...";
    statusDiv.classList.add("recording");
    rawTextArea.value = "";
    finalDiv.innerHTML = '<span class="placeholder">Processing...</span>';
    audioChunks = [];

    // Toggle Buttons
    startBtn.disabled = true;
    startBtn.style.opacity = "0.5";
    stopBtn.disabled = false;
    stopBtn.classList.add("active");
    stopBtn.style.opacity = "1";

    // Start Engines
    if (recognition) {
        try { recognition.start(); } catch(e) {}
    }

    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream);

        mediaRecorder.ondataavailable = event => audioChunks.push(event.data);

        mediaRecorder.onstop = async () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
            const arrayBuffer = await audioBlob.arrayBuffer();
            const tone = document.getElementById('tone').value;

            statusDiv.textContent = "⚙️ Processing AI...";
            statusDiv.classList.remove("recording");
            
            // Send to Python Backend
            socket.emit('audio_chunk', { audio: arrayBuffer, mode: tone });
        };

        mediaRecorder.start();
    } catch (err) {
        alert("Microphone Error: " + err);
        resetUI();
    }
});

// --- 3. STOP RECORDING ---
stopBtn.addEventListener('click', () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        if (recognition) recognition.stop();
        resetUI();
    }
});

function resetUI() {
    startBtn.disabled = false;
    startBtn.style.opacity = "1";
    stopBtn.disabled = true;
    stopBtn.classList.remove("active");
    stopBtn.style.opacity = "0.5";
}

// --- 4. REGENERATE (Edit & Fix) ---
regenBtn.addEventListener('click', () => {
    const text = rawTextArea.value;
    const tone = document.getElementById('tone').value;
    
    if(!text) return alert("Please text something first!");

    statusDiv.textContent = "⚙️ Regenerating...";
    finalDiv.innerHTML = '<span class="placeholder">Refining...</span>';
    
    socket.emit('regenerate_text', { text: text, mode: tone });
});

// --- 5. COPY TO CLIPBOARD ---
copyBtn.addEventListener('click', () => {
    const text = finalDiv.innerText;
    if(!text) return;
    
    navigator.clipboard.writeText(text).then(() => {
        const originalText = copyBtn.innerText;
        copyBtn.innerText = "✅ Copied!";
        setTimeout(() => copyBtn.innerText = originalText, 2000);
    });
});

// --- 6. RECEIVE RESULTS ---
socket.on('result', (data) => {
    if(data.raw) rawTextArea.value = data.raw;
    finalDiv.textContent = data.final;
    latencySpan.textContent = data.latency;
    statusDiv.textContent = "Ready";
});