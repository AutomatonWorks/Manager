/** One pass at a time; a call that arrives mid-pass queues exactly one more, so a change is never dropped. */
export function onePassAtATime(pass: () => Promise<void>): () => Promise<void> {
  let running: Promise<void> | null = null;
  let again = false;
  return () => {
    if (running !== null) {
      again = true;
      return running;
    }
    running = (async () => {
      try {
        await pass();
        while (again) {
          again = false;
          await pass();
        }
      } finally {
        running = null;
        again = false;
      }
    })();
    return running;
  };
}
