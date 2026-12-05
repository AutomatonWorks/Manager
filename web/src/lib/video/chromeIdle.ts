/* The player's auto-hiding chrome (Ultra's _wakeChrome): shown on any pointer or key activity, hidden after 2.5 s
   idle, and never hidden out from under a pointer resting on it. */

const CHROME_IDLE_MS = 2500;

export interface ChromeIdle {
  wake: () => void;
  stop: () => void;
}

export function createChromeIdle(setIdle: (idle: boolean) => void, isHovered: () => boolean): ChromeIdle {
  let timer: ReturnType<typeof setTimeout> | undefined;
  function wake(): void {
    setIdle(false);
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (isHovered()) {
        wake();
        return;
      }
      setIdle(true);
    }, CHROME_IDLE_MS);
  }
  function stop(): void {
    clearTimeout(timer);
    setIdle(false);
  }
  return { wake, stop };
}
