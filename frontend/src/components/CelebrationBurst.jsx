import { useMemo } from "react";

/**
 * CSS-only confetti burst. Renders ~24 coloured squares drifting up-and-out.
 * No deps, no images, respects prefers-reduced-motion.
 */
export default function CelebrationBurst({ active = true, children }) {
  const particles = useMemo(() => {
    if (!active) return [];
    const COLORS = ["#2F6F4E", "#F2B84B", "#52b184", "#E8734D", "#5EA4DA"];
    const N = 24;
    return Array.from({ length: N }, (_, i) => {
      const angle = (i / N) * Math.PI * 2;
      const radius = 80 + Math.random() * 140;
      const dx = Math.cos(angle) * radius;
      const dy = Math.sin(angle) * radius - 40;
      const rot = Math.random() * 360;
      const delay = Math.random() * 120;
      const dur = 900 + Math.random() * 600;
      return {
        id: i,
        dx,
        dy,
        rot,
        delay,
        dur,
        color: COLORS[i % COLORS.length],
        size: 6 + Math.floor(Math.random() * 6),
      };
    });
  }, [active]);

  return (
    <div className="relative">
      {children}
      {active && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 motion-reduce:hidden"
          style={{ overflow: "visible" }}
        >
          <div className="absolute top-1/2 left-1/2">
            {particles.map((p) => (
              <span
                key={p.id}
                style={{
                  position: "absolute",
                  width: `${p.size}px`,
                  height: `${p.size}px`,
                  background: p.color,
                  borderRadius: "1px",
                  transform: "translate(-50%, -50%)",
                  animation: `jt-confetti ${p.dur}ms ease-out ${p.delay}ms both`,
                  ["--jt-dx"]: `${p.dx}px`,
                  ["--jt-dy"]: `${p.dy}px`,
                  ["--jt-rot"]: `${p.rot}deg`,
                }}
              />
            ))}
          </div>
          <style>{`
            @keyframes jt-confetti {
              0%   { transform: translate(-50%, -50%) rotate(0deg);              opacity: 1; }
              100% { transform: translate(calc(-50% + var(--jt-dx)), calc(-50% + var(--jt-dy))) rotate(var(--jt-rot)); opacity: 0; }
            }
          `}</style>
        </div>
      )}
    </div>
  );
}
