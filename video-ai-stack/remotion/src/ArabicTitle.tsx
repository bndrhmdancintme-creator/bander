import React from 'react';
import {AbsoluteFill} from 'remotion';
import './fonts';
import {SlideUp, ScalePop, LightSweep, LBrackets} from './fx';

export type ArabicTitleProps = {title: string; subtitle: string; accent: string; transparent: boolean};

export const ArabicTitle: React.FC<ArabicTitleProps> = ({title, subtitle, accent, transparent}) => (
  <AbsoluteFill style={{background: transparent ? 'transparent' : '#0b0b0f', justifyContent: 'center', alignItems: 'center', direction: 'rtl'}}>
    <div style={{position: 'relative', padding: '70px 90px'}}>
      <LBrackets color={accent} delay={4} />
      <div style={{width: 680, textAlign: 'center'}}>
        <ScalePop delay={2}>
          <LightSweep delay={22} text={title} style={{fontFamily: 'Tajawal', fontWeight: 900, fontSize: 150, lineHeight: 1.15, color: '#fff'}} glow="#FFE9A8" />
        </ScalePop>
        <SlideUp delay={12}>
          <div style={{fontFamily: 'IBM Plex Sans Arabic', fontWeight: 700, fontSize: 58, color: accent, marginTop: 20}}>{subtitle}</div>
        </SlideUp>
      </div>
    </div>
  </AbsoluteFill>
);
