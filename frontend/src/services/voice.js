// Voice client — Web Audio capture + WebSocket pipe + PCM playback.
//
// The backend expects 16-bit LE PCM at 16 kHz mono on the WebSocket stream.
// Browser AudioContext typically runs at 44.1/48 kHz, so we downsample on
// capture. Playback uses whatever sample_rate the server advertises via
// {type:"tts_start", sample_rate:N}.

const IN_SAMPLE_RATE = 16000;
const FRAME_SIZE = 4096;

function wsUrl(path = "/api/voice/stream") {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const base = import.meta.env.VITE_API_WS || `${proto}//${window.location.host}`;
  return `${base}${path}`;
}

function floatToPcm16(float32) {
  const out = new Int16Array(float32.length);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out;
}

function downsample(buffer, fromRate, toRate) {
  if (fromRate === toRate) return buffer;
  const ratio = fromRate / toRate;
  const length = Math.floor(buffer.length / ratio);
  const out = new Float32Array(length);
  let offset = 0;
  for (let i = 0; i < length; i++) {
    const next = Math.floor((i + 1) * ratio);
    let sum = 0;
    let count = 0;
    for (let j = offset; j < next && j < buffer.length; j++) {
      sum += buffer[j];
      count++;
    }
    out[i] = count ? sum / count : 0;
    offset = next;
  }
  return out;
}

/**
 * Create a VoiceSession. Handles mic capture, WebSocket framing, and playback.
 *
 * @param {object} opts
 * @param {function} opts.onState      - ("idle"|"listening"|"thinking"|"speaking") => void
 * @param {function} opts.onTranscript - (text, {final, lang}) => void
 * @param {function} opts.onAssistant  - (text) => void         -- full textual reply
 * @param {function} opts.onCitations  - ([{page}]) => void
 * @param {function} opts.onError      - (msg) => void
 * @param {object}   opts.context      - {subject, chapter, concept, voice, lang}
 */
export function createVoiceSession(opts = {}) {
  const {
    onState = () => {},
    onTranscript = () => {},
    onAssistant = () => {},
    onCitations = () => {},
    onError = () => {},
    context = {},
  } = opts;

  let ws = null;
  let audioCtx = null;
  let mediaStream = null;
  let source = null;
  let processor = null;
  let listening = false;
  let sampleRate = IN_SAMPLE_RATE;

  let playbackCtx = null;
  let playbackSampleRate = 24000;
  let playbackTime = 0;

  const open = () =>
    new Promise((resolve, reject) => {
      ws = new WebSocket(wsUrl());
      ws.binaryType = "arraybuffer";
      ws.onopen = () => {
        ws.send(JSON.stringify({ type: "configure", ...context }));
        resolve();
      };
      ws.onerror = () => {
        onError("WebSocket error");
        reject(new Error("ws error"));
      };
      ws.onclose = () => {
        onState("idle");
      };
      ws.onmessage = (e) => {
        if (typeof e.data === "string") {
          try {
            handleText(JSON.parse(e.data));
          } catch {
            /* ignore malformed frame */
          }
        } else {
          handleBinary(e.data);
        }
      };
    });

  const handleText = (msg) => {
    switch (msg.type) {
      case "state":
        onState(msg.state);
        break;
      case "transcript_final":
        onTranscript(msg.text || "", { final: true, lang: msg.lang });
        break;
      case "transcript_partial":
        onTranscript(msg.text || "", { final: false });
        break;
      case "assistant_text":
        onAssistant(msg.text || "");
        break;
      case "citations":
        onCitations(msg.citations || []);
        break;
      case "tts_start":
        playbackSampleRate = msg.sample_rate || 24000;
        break;
      case "tts_end":
        break;
      case "error":
        onError(msg.message || "Unknown voice error");
        break;
      default:
        break;
    }
  };

  const handleBinary = async (arrayBuf) => {
    if (!playbackCtx) {
      // eslint-disable-next-line no-undef
      playbackCtx = new (window.AudioContext || window.webkitAudioContext)();
      playbackTime = playbackCtx.currentTime;
    }
    const pcm = new Int16Array(arrayBuf);
    const float = new Float32Array(pcm.length);
    for (let i = 0; i < pcm.length; i++) float[i] = pcm[i] / 32768;
    const buf = playbackCtx.createBuffer(1, float.length, playbackSampleRate);
    buf.getChannelData(0).set(float);
    const src = playbackCtx.createBufferSource();
    src.buffer = buf;
    src.connect(playbackCtx.destination);
    const startAt = Math.max(playbackCtx.currentTime, playbackTime);
    src.start(startAt);
    playbackTime = startAt + buf.duration;
  };

  const startListening = async () => {
    if (listening) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) await open();
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    sampleRate = audioCtx.sampleRate;
    source = audioCtx.createMediaStreamSource(mediaStream);
    processor = audioCtx.createScriptProcessor(FRAME_SIZE, 1, 1);
    processor.onaudioprocess = (e) => {
      if (!listening) return;
      const input = e.inputBuffer.getChannelData(0);
      const down = downsample(input, sampleRate, IN_SAMPLE_RATE);
      const pcm = floatToPcm16(down);
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(pcm.buffer);
      }
    };
    source.connect(processor);
    processor.connect(audioCtx.destination);
    listening = true;
    ws.send(JSON.stringify({ type: "start" }));
  };

  const stopListening = () => {
    if (!listening) return;
    listening = false;
    if (processor) {
      processor.disconnect();
      processor.onaudioprocess = null;
      processor = null;
    }
    if (source) {
      source.disconnect();
      source = null;
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach((t) => t.stop());
      mediaStream = null;
    }
    if (audioCtx) {
      audioCtx.close();
      audioCtx = null;
    }
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "end" }));
    }
  };

  const updateContext = (ctx) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "configure", ...ctx }));
    }
  };

  const say = (text) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "say", text }));
    }
  };

  const close = () => {
    stopListening();
    if (ws) {
      try {
        ws.close();
      } catch {
        /* ignore */
      }
      ws = null;
    }
    if (playbackCtx) {
      try {
        playbackCtx.close();
      } catch {
        /* ignore */
      }
      playbackCtx = null;
    }
  };

  return { open, startListening, stopListening, updateContext, say, close };
}

/**
 * Read-aloud helper — one-shot TTS via REST. Returns a Promise that resolves
 * once playback finishes (or rejects on error).
 */
export async function readAloud(text, { voice, lang, speed } = {}) {
  const resp = await fetch("/api/voice/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, voice, lang, speed }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new Error(body.detail || `TTS failed (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  return new Promise((resolve, reject) => {
    audio.onended = () => {
      URL.revokeObjectURL(url);
      resolve();
    };
    audio.onerror = (e) => {
      URL.revokeObjectURL(url);
      reject(e);
    };
    audio.play().catch(reject);
  });
}
