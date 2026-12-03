/* Settings > Links edits a draft, not the server: the tab moves, adds, edits and deletes in a working copy, and
   Settings' Save commits it. The header keeps showing the saved links until then. */

import type { HeaderLink, LinkFields } from './linksApi';

export interface DraftLink extends HeaderLink {
  /** never saved: its id is a placeholder until the server gives it one */
  isNew: boolean;
  /** saved, and edited since */
  dirty: boolean;
}

export interface LinksDraft {
  links: DraftLink[];
  /** ids of saved links the draft deleted */
  deleted: string[];
}

/** The calls applyDraft makes, so it can run against a fake. */
export interface LinksWriter {
  remove(id: string): Promise<void>;
  create(fields: LinkFields): Promise<{ id: string }>;
  update(id: string, fields: LinkFields): Promise<unknown>;
  order(ids: string[]): Promise<void>;
}

let tmpSeq = 0;

export function beginDraft(links: HeaderLink[]): LinksDraft {
  return { links: links.map((link) => ({ ...link, gameLinks: { ...link.gameLinks }, isNew: false, dirty: false })), deleted: [] };
}

export function linkFields(link: LinkFields): LinkFields {
  return { name: link.name, url: link.url, favicon: link.favicon, type: link.type, gameLinks: { ...link.gameLinks } };
}

export function moveLink(draft: LinksDraft, index: number, delta: number): void {
  const target = index + delta;
  if ((target < 0) || (target >= draft.links.length)) {
    return;
  }
  [draft.links[index], draft.links[target]] = [draft.links[target], draft.links[index]];
}

export function removeLink(draft: LinksDraft, id: string): void {
  const link = draft.links.find((entry) => entry.id === id);
  // a never-saved link has nothing to delete on the server
  if ((link !== undefined) && !link.isNew) {
    draft.deleted.push(id);
  }
  draft.links = draft.links.filter((entry) => entry.id !== id);
}

/** id null adds a new link at the end. */
export function putLink(draft: LinksDraft, id: string | null, fields: LinkFields): void {
  const current = (id === null) ? undefined : draft.links.find((entry) => entry.id === id);
  if (current === undefined) {
    tmpSeq += 1;
    draft.links.push({ ...linkFields(fields), id: `tmp:${tmpSeq}`, icon: '', isNew: true, dirty: false });
    return;
  }
  Object.assign(current, linkFields(fields));
  current.dirty = !current.isNew;
}

/** Deletes first, so a rename reusing a freed name cannot collide, then creates, updates, and the order. Each
    finished call leaves the draft, so a retry after a partial failure repeats only what is left. */
export async function applyDraft(draft: LinksDraft, writer: LinksWriter): Promise<void> {
  for (const id of [...draft.deleted]) {
    await writer.remove(id);
    draft.deleted = draft.deleted.filter((other) => other !== id);
  }
  for (const link of draft.links) {
    try {
      if (link.isNew) {
        link.id = (await writer.create(linkFields(link))).id;
        link.isNew = false;
      } else if (link.dirty) {
        await writer.update(link.id, linkFields(link));
        link.dirty = false;
      }
    } catch (failure) {
      throw new Error(`"${link.name}": ${failure instanceof Error ? failure.message : String(failure)}`, { cause: failure });
    }
  }
  await writer.order(draft.links.map((link) => link.id));
}
