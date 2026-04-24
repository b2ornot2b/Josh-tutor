import { useEffect, useState } from "react";

import { useVoice } from "../hooks/useVoice.js";

function stateLabel(state) {
  switch (state) {
    case "listening":
      return "Listening…";
    case "thinking":
      return "Thinking…";
    case "speaking":
      return "Speaking…";
    default:
      return "Hold to talk";
  }
}

function statePulseClass(state) {
  if (state === "listening") return "ring-4 ring-highlight/60 animate-pulse";
  if (state === "thinking") return "ring-4 ring-accent/40";
  if (state === "speaking") return "ring-4 ring-accent/70";
  return "ring-0";
}

/**
 * MicButton — push-to-talk.
 *
 * Hold (mousedown / touchstart) to record; release to send. Tap for toggle
 * behavior on touch devices where "hold" is awkward. Voice context
 * (subject/chapter/concept) is passed through to the backend.
 */
export default function MicButton({
  subject,
  chapter,
  concept,
  onTranscript,
  onReply,
  onCitations,
  size = "lg",
}) {
  const { state, transcript, reply, citations, error, startMic, stopMic } =
    useVoice({ subject, chapter, concept });

  const [pressing, setPressing] = useState(false);

  useEffect(() => {
    if (transcript && onTranscript) onTranscript(transcript);
  }, [transcript, onTranscript]);

  useEffect(() => {
    if (reply && onReply) onReply(reply);
  }, [reply, onReply]);

  useEffect(() => {
    if (citations?.length && onCitations) onCitations(citations);
  }, [citations, onCitations]);

  const dim =
    size === "sm" ? "w-12 h-12" : size === "md" ? "w-16 h-16" : "w-20 h-20";

  const press = () => {
    if (state === "listening") return;
    setPressing(true);
    startMic();
  };
  const release = () => {
    if (!pressing) return;
    setPressing(false);
    stopMic();
  };

  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        onMouseDown={press}
        onMouseUp={release}
        onMouseLeave={release}
        onTouchStart={(e) => {
          e.preventDefault();
          press();
        }}
        onTouchEnd={(e) => {
          e.preventDefault();
          release();
        }}
        aria-label={`Microphone: ${stateLabel(state)}`}
        className={[
          "rounded-full bg-accent text-white flex items-center justify-center select-none transition-all",
          dim,
          statePulseClass(state),
          state === "listening" ? "bg-highlight text-ink" : "",
        ].join(" ")}
      >
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 24 24"
          fill="currentColor"
          className="w-1/2 h-1/2"
          aria-hidden
        >
          <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zm7 10a7 7 0 0 1-14 0H3a9 9 0 0 0 8 8.94V23h2v-2.06A9 9 0 0 0 21 12z" />
        </svg>
      </button>
      <span className="text-xs text-muted">{stateLabel(state)}</span>
      {error && <span className="text-xs text-highlight">{error}</span>}
    </div>
  );
}
