import { useEffect, useRef, useState } from "react";

import { get } from "../services/api.js";

const STORAGE_KEY = "jt_tips_v1";
const MAX_AGE_MS = 12 * 60 * 60 * 1000; // 12 h — must match backend MAX_AGE_HOURS

function readStore() {
  if (typeof localStorage === "undefined") return null;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.tips || !Array.isArray(parsed.tips)) return null;
    if (!parsed.ts || Date.now() - parsed.ts > MAX_AGE_MS) return null;
    return parsed.tips;
  } catch {
    return null;
  }
}

function writeStore(tips) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ts: Date.now(), tips }));
  } catch {
    /* storage may be unavailable */
  }
}

/**
 * useTips — returns an array of tip objects.
 *
 * Cache strategy:
 *  1. Return localStorage value immediately if fresh (for instant render).
 *  2. In parallel, hit /api/tips to refresh in the background.
 *
 * Options: { limit }
 */
export function useTips({ limit = 8 } = {}) {
  const [tips, setTips] = useState(() => readStore() || []);
  const [error, setError] = useState(null);
  const fetchingRef = useRef(false);

  useEffect(() => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    (async () => {
      try {
        const fresh = await get(`/tips?limit=${limit}`);
        if (Array.isArray(fresh) && fresh.length) {
          setTips(fresh);
          writeStore(fresh);
        }
      } catch (e) {
        setError(e.message || "couldn't fetch tips");
      } finally {
        fetchingRef.current = false;
      }
    })();
  }, [limit]);

  return { tips, error };
}
