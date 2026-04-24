import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { createVoiceSession } from "../services/voice.js";

/**
 * useVoice — push-to-talk hook.
 *
 * State machine: idle → listening → thinking → speaking → idle
 *
 * Usage:
 *   const { state, transcript, reply, citations, error, toggle, startMic, stopMic } =
 *     useVoice({ subject, chapter, concept });
 */
export function useVoice(context = {}) {
  const [state, setState] = useState("idle");
  const [transcript, setTranscript] = useState("");
  const [reply, setReply] = useState("");
  const [citations, setCitations] = useState([]);
  const [error, setError] = useState(null);

  const sessionRef = useRef(null);
  const ctxRef = useRef(context);
  ctxRef.current = context;

  // Build the session once
  useEffect(() => {
    const session = createVoiceSession({
      context: ctxRef.current,
      onState: setState,
      onTranscript: (text, { final }) => {
        if (final) setTranscript(text);
      },
      onAssistant: setReply,
      onCitations: setCitations,
      onError: setError,
    });
    sessionRef.current = session;
    return () => {
      session.close();
      sessionRef.current = null;
    };
  }, []);

  // Push context updates (don't recreate the session)
  useEffect(() => {
    if (sessionRef.current) sessionRef.current.updateContext(context);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [context.subject, context.chapter, context.concept, context.voice, context.lang]);

  const startMic = useCallback(async () => {
    setError(null);
    setTranscript("");
    setReply("");
    setCitations([]);
    try {
      await sessionRef.current?.startListening();
    } catch (e) {
      setError(e?.message || "Microphone access denied");
    }
  }, []);

  const stopMic = useCallback(() => {
    sessionRef.current?.stopListening();
  }, []);

  const toggle = useCallback(() => {
    if (state === "listening") stopMic();
    else startMic();
  }, [state, startMic, stopMic]);

  const say = useCallback((text) => {
    sessionRef.current?.say(text);
  }, []);

  return useMemo(
    () => ({
      state,
      transcript,
      reply,
      citations,
      error,
      toggle,
      startMic,
      stopMic,
      say,
    }),
    [state, transcript, reply, citations, error, toggle, startMic, stopMic, say],
  );
}
