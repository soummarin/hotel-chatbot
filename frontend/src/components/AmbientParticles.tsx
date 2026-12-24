import { motion } from 'framer-motion';

interface ParticleSpec {
  id: number;
  leftPercent: number;
  topPercent: number;
  driftY: number;
  duration: number;
  delay: number;
  sizePx: number;
}

// Deterministic, pure particle specifications (no Math.random or window access in render).
const PARTICLES: readonly ParticleSpec[] = [
  { id: 0, leftPercent: 8, topPercent: 82, driftY: -180, duration: 16, delay: 0, sizePx: 4 },
  { id: 1, leftPercent: 14, topPercent: 45, driftY: -220, duration: 21, delay: 1.5, sizePx: 3 },
  { id: 2, leftPercent: 22, topPercent: 72, driftY: -160, duration: 14, delay: 3, sizePx: 4 },
  { id: 3, leftPercent: 29, topPercent: 28, driftY: -200, duration: 19, delay: 0.8, sizePx: 3 },
  { id: 4, leftPercent: 37, topPercent: 88, driftY: -240, duration: 23, delay: 2.2, sizePx: 4 },
  { id: 5, leftPercent: 44, topPercent: 56, driftY: -170, duration: 15, delay: 4.1, sizePx: 3 },
  { id: 6, leftPercent: 52, topPercent: 79, driftY: -210, duration: 18, delay: 1.1, sizePx: 5 },
  { id: 7, leftPercent: 60, topPercent: 34, driftY: -190, duration: 20, delay: 2.8, sizePx: 3 },
  { id: 8, leftPercent: 68, topPercent: 66, driftY: -230, duration: 22, delay: 0.4, sizePx: 4 },
  { id: 9, leftPercent: 75, topPercent: 91, driftY: -260, duration: 24, delay: 3.6, sizePx: 3 },
  { id: 10, leftPercent: 83, topPercent: 48, driftY: -175, duration: 17, delay: 1.9, sizePx: 4 },
  { id: 11, leftPercent: 91, topPercent: 74, driftY: -205, duration: 19, delay: 2.5, sizePx: 3 },
];

export function AmbientParticles() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none" aria-hidden="true">
      {PARTICLES.map((particle) => (
        <motion.div
          key={particle.id}
          className="absolute rounded-full bg-gold-500 opacity-20"
          style={{
            left: `${particle.leftPercent}%`,
            top: `${particle.topPercent}%`,
            width: `${particle.sizePx}px`,
            height: `${particle.sizePx}px`,
          }}
          animate={{
            y: [0, particle.driftY],
            opacity: [0, 0.35, 0],
          }}
          transition={{
            duration: particle.duration,
            delay: particle.delay,
            repeat: Infinity,
            ease: 'linear',
          }}
        />
      ))}
    </div>
  );
}
