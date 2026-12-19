import React from 'react';
import {Composition} from 'remotion';
import {ArabicTitle} from './ArabicTitle';

export const Root: React.FC = () => (
  <>
    <Composition id="ArabicTitle" component={ArabicTitle} durationInFrames={75} fps={30} width={1080} height={1920}
      defaultProps={{title: 'حكمة اليوم', subtitle: 'النجاح رحلة لا وجهة', accent: '#FFC83D', transparent: false}} />
    <Composition id="ArabicTitleOverlay" component={ArabicTitle} durationInFrames={75} fps={30} width={1080} height={1920}
      defaultProps={{title: 'حكمة اليوم', subtitle: 'النجاح رحلة لا وجهة', accent: '#FFC83D', transparent: true}} />
  </>
);
