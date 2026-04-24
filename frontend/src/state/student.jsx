import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

const STORAGE_KEY = "jt_student_v1";
const StudentContext = createContext(null);

function loadInitial() {
  if (typeof localStorage === "undefined") return defaults();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults();
    return { ...defaults(), ...JSON.parse(raw) };
  } catch {
    return defaults();
  }
}

function defaults() {
  return { name: "Joshua", streak: 0, plan: null, jwt: null };
}

export function StudentProvider({ children }) {
  const [state, setState] = useState(loadInitial);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      /* storage may be unavailable */
    }
  }, [state]);

  const setName = useCallback(
    (name) => setState((s) => ({ ...s, name })),
    [],
  );
  const setPlan = useCallback(
    (plan) => setState((s) => ({ ...s, plan })),
    [],
  );
  const clearIdentity = useCallback(() => setState(defaults()), []);

  const value = useMemo(
    () => ({ ...state, setName, setPlan, clearIdentity }),
    [state, setName, setPlan, clearIdentity],
  );

  return (
    <StudentContext.Provider value={value}>{children}</StudentContext.Provider>
  );
}

export function useStudent() {
  const ctx = useContext(StudentContext);
  if (!ctx) throw new Error("useStudent must be used within StudentProvider");
  return ctx;
}
