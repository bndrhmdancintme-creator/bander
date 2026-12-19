import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig, Easing} from 'remotion';

/** Slide Up: text rises from below with ease-out and fades in. */
export const SlideUp: React.FC<{delay?: number; distance?: number; children: React.ReactNode}> = ({delay = 0, distance = 120, children}) => {
  const f = useCurrentFrame() - delay;
  const p = interpolate(f, [0, 14], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.bezier(0.16, 1, 0.3, 1)});
  return <div style={{transform: `translateY(${(1 - p) * distance}px)`, opacity: p}}>{children}</div>;
};

/** Scale Pop: spring overshoot from 0 to 1. */
export const ScalePop: React.FC<{delay?: number; children: React.ReactNode}> = ({delay = 0, children}) => {
  const f = useCurrentFrame(); const {fps} = useVideoConfig();
  const s = spring({frame: f - delay, fps, config: {damping: 9, stiffness: 180, mass: 0.6}});
  return <div style={{transform: `scale(${s})`, opacity: Math.min(1, s * 2)}}>{children}</div>;
};

/** Lens Light Sweep: a diagonal specular band clipped to the glyphs (background-clip: text). */
export const LightSweep: React.FC<{text: string; style: React.CSSProperties; delay?: number; duration?: number; glow?: string}> = ({text, style, delay = 10, duration = 22, glow = 'rgba(255,255,255,1)'}) => {
  const f = useCurrentFrame();
  const x = interpolate(f, [delay, delay + duration], [-40, 140], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  return (
    <div style={{position: 'relative'}}>
      <div style={style}>{text}</div>
      <div aria-hidden style={{...style, position: 'absolute', inset: 0, color: 'transparent', WebkitBackgroundClip: 'text', backgroundClip: 'text',
        backgroundImage: `linear-gradient(115deg, transparent ${x - 14}%, ${glow} ${x}%, transparent ${x + 14}%)`,
        filter: 'drop-shadow(0 0 18px rgba(255,220,140,0.85))'}}>{text}</div>
    </div>
  );
};

/** L-brackets: four corner brackets that draw in and auto-fit the parent box. */
export const LBrackets: React.FC<{size?: number; stroke?: number; color?: string; delay?: number}> = ({size = 70, stroke = 10, color = '#fff', delay = 0}) => {
  const f = useCurrentFrame();
  const p = interpolate(f - delay, [0, 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
  const L = size * p; const o = (1 - p) * 40;
  const b = `${stroke}px solid ${color}`;
  const c = (v: 'top' | 'bottom', h: 'left' | 'right') => (
    <div style={{position: 'absolute', width: L, height: L, [v]: -o, [h]: -o, opacity: p,
      [v === 'top' ? 'borderTop' : 'borderBottom']: b, [h === 'left' ? 'borderLeft' : 'borderRight']: b}} />
  );
  return <div style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}>{c('top', 'left')}{c('top', 'right')}{c('bottom', 'left')}{c('bottom', 'right')}</div>;
};
