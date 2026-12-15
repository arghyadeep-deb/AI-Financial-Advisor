import { motion } from 'motion/react';
import { useSyncExternalStore } from 'react';

const subscribeMotion = (notify: () => void) => {
  const query = matchMedia('(prefers-reduced-motion: reduce)');
  query.addEventListener('change', notify);
  return () => query.removeEventListener('change', notify);
};
const motionPreference = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export function useLandingReducedMotion() {
  return useSyncExternalStore(subscribeMotion, motionPreference, () => true);
}

/** Original implementation inspired by Motion Primitives' Sliding Number.
 * Animate formatted glyphs, never the financial value: Indian grouping and paise
 * remain the formatter's responsibility. Assistive technology gets one exact value.
 */
export function SlidingMoney({ value, accessibleValue = value }: { value: string; accessibleValue?: string }) {
  const reduced = useLandingReducedMotion();
  let place = value.replace(/\D/g, '').length;
  return <span className="l3-money">
    <span className="sr-only">{accessibleValue}</span>
    <span aria-hidden="true" className="l3-money-glyphs">
      {[...value].map((char, index) => /\d/.test(char)
        ? <span className="l3-digit" key={'place-' + --place}>
            <motion.span className="l3-digit-strip" initial={false}
              animate={{ y: `${-Number(char) * 10}%` }}
              transition={{ duration: reduced ? 0 : .42, ease: [.16, 1, .3, 1] }}>
              {Array.from({length:10}, (_, digit) => <span key={digit}>{digit}</span>)}
            </motion.span>
          </span>
        : <span key={'separator-' + index}>{char}</span>)}
    </span>
  </span>;
}
