import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';

/** An icon library that says it was just updated (automaton_manager/icons), so a new server does not fetch some 200
 * packs from npm. It has no icons: a spec that needs one mocks /api/icons. */
export function seedIconLibrary(dataDir: string): void {
  const folder = join(dataDir, 'icons');
  mkdirSync(folder);
  const db = new DatabaseSync(join(folder, 'library.db'));
  try {
    db.exec('CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT)');
    const set = db.prepare('INSERT INTO state VALUES (?, ?)');
    set.run('release', 'e2e');
    set.run('updated', String(Date.now() / 1000));
  } finally {
    db.close();
  }
}
