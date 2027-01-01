import { describe, expect, it } from 'vitest';
import { buildLinkFields, formGames, gameUrlCount, linkErrors, linkForm, typeChoices } from './linkForm';
import { bannerLinksFor, clampIconSize, generalLinks, iconSrc, linkGameEntries, noteLinksFor, pullTrackers } from './linkDisplay';
import type { HeaderLink, LinkFields } from './linksApi';
import { applyDraft, beginDraft, moveLink, putLink, removeLink, type LinksWriter } from './linksDraft';

const ORDER = ['genshin', 'zzz', 'hsr'];

function link(id: string, extra: Partial<HeaderLink> = {}): HeaderLink {
  return { id, name: id.toUpperCase(), url: `https://${id}.example/`, favicon: '', type: 'information', gameLinks: {}, icon: '', ...extra };
}

function fields(name: string): LinkFields {
  return { name, url: 'https://x.example/', favicon: '', type: '', gameLinks: {} };
}

class FakeWriter implements LinksWriter {
  calls: string[] = [];
  failOn = '';
  private seq = 0;

  async remove(id: string): Promise<void> {
    this.calls.push(`delete ${id}`);
  }

  async create(created: LinkFields): Promise<{ id: string }> {
    if (created.name === this.failOn) {
      throw new Error('no favicon');
    }
    this.seq += 1;
    this.calls.push(`create ${created.name}`);
    return { id: `new${this.seq}` };
  }

  async update(id: string): Promise<unknown> {
    this.calls.push(`update ${id}`);
    return {};
  }

  async order(ids: string[]): Promise<void> {
    this.calls.push(`order ${ids.join(',')}`);
  }
}

describe('the links draft', () => {
  it('commits deletes, then creates, then updates, then the order', async () => {
    const draft = beginDraft([link('a'), link('b'), link('c')]);
    removeLink(draft, 'b');
    putLink(draft, null, fields('D'));
    putLink(draft, 'c', fields('C2'));
    moveLink(draft, 2, 1);
    const writer = new FakeWriter();
    await applyDraft(draft, writer);
    expect(writer.calls).toEqual(['delete b', 'create D', 'update c', 'order a,new1,c']);
  });

  it('never sends a delete for a link that was never saved', async () => {
    const draft = beginDraft([link('a')]);
    putLink(draft, null, fields('Temp'));
    removeLink(draft, draft.links[1].id);
    const writer = new FakeWriter();
    await applyDraft(draft, writer);
    expect(writer.calls).toEqual(['order a']);
  });

  it('a retry after a failure repeats only what is left', async () => {
    const draft = beginDraft([link('a')]);
    removeLink(draft, 'a');
    putLink(draft, null, fields('Good'));
    putLink(draft, null, fields('Bad'));
    const writer = new FakeWriter();
    writer.failOn = 'Bad';
    await expect(applyDraft(draft, writer)).rejects.toThrow('"Bad": no favicon');
    writer.failOn = '';
    writer.calls = [];
    await applyDraft(draft, writer);
    expect(writer.calls).toEqual(['create Bad', 'order new1,new2']);
  });

  it('editing a copy leaves the saved links alone', () => {
    const saved = [link('a', { gameLinks: { zzz: 'https://a.example/zzz' } })];
    const draft = beginDraft(saved);
    draft.links[0].gameLinks.zzz = 'changed';
    expect(saved[0].gameLinks.zzz).toBe('https://a.example/zzz');
  });
});

describe('link display', () => {
  it('prefers the manager copy of the icon', () => {
    expect(iconSrc({ icon: '/api/links/a/icon?v=1', favicon: 'https://a.example/f.ico' })).toBe('/api/links/a/icon?v=1');
    expect(iconSrc({ icon: '', favicon: 'https://a.example/f.ico' })).toBe('https://a.example/f.ico');
  });

  it('clamps the icon size', () => {
    expect(clampIconSize('500')).toBe(64);
    expect(clampIconSize(3)).toBe(10);
    expect(clampIconSize('abc')).toBe(20);
  });

  it('lists per-game entries in dashboard order, unknown games last', () => {
    const entries = linkGameEntries({ gameLinks: { wuwa: 'w', hsr: 'h', genshin: 'g' } }, ORDER);
    expect(entries).toEqual([['genshin', 'g'], ['hsr', 'h'], ['wuwa', 'w']]);
  });

  it('finds the pull trackers that apply to a game', () => {
    const links = [
      link('split', { type: 'pull_tracker', gameLinks: { zzz: 'https://split.example/zzz' } }),
      link('whole', { type: 'pull_tracker' }),
      link('map', { type: 'map' }),
    ];
    expect(pullTrackers(links, 'zzz')).toEqual([
      { name: 'SPLIT', url: 'https://split.example/zzz' },
      { name: 'WHOLE', url: 'https://whole.example/' },
    ]);
    expect(pullTrackers(links, 'hsr')).toEqual([{ name: 'WHOLE', url: 'https://whole.example/' }]);
  });

  it('keeps general links for the header and per-game pages for the game cards', () => {
    const links = [
      link('both', { gameLinks: { zzz: 'https://both.example/zzz' } }),
      link('split', { url: '', gameLinks: { zzz: 'https://split.example/zzz', genshin: 'https://split.example/gi' } }),
      link('whole', {}),
    ];
    expect(generalLinks(links).map((entry) => entry.id)).toEqual(['both', 'whole']);
    expect(noteLinksFor(links, 'zzz').map((entry) => entry.url)).toEqual(['https://both.example/zzz', 'https://split.example/zzz']);
    expect(noteLinksFor(links, 'hsr')).toEqual([]);
  });

  it('puts the per-game pages of pull trackers on the banner cards, not on the notes cards', () => {
    const links = [
      link('tracker', { type: 'pull_tracker', gameLinks: { zzz: 'https://tracker.example/zzz' } }),
      link('whole', { type: 'pull_tracker' }),
      link('map', { type: 'map', gameLinks: { zzz: 'https://map.example/zzz' } }),
    ];
    expect(bannerLinksFor(links, 'zzz').map((entry) => entry.url)).toEqual(['https://tracker.example/zzz']);
    expect(noteLinksFor(links, 'zzz').map((entry) => entry.url)).toEqual(['https://map.example/zzz']);
    expect(bannerLinksFor(links, 'hsr')).toEqual([]);
  });
});

describe('the link form', () => {
  it('offers the watched games plus any the link already has a URL for', () => {
    expect(formGames(link('a', { gameLinks: { wuwa: 'w' } }), ORDER)).toEqual([...ORDER, 'wuwa']);
    const form = linkForm(null, 'information', ORDER);
    expect(form.type).toBe('information');
    expect(form.gameUrls).toEqual({ genshin: '', zzz: '', hsr: '' });
  });

  it('needs a name and a URL or a per-game link, and drops blank game URLs', () => {
    const form = linkForm(null, '', ORDER);
    form.name = '  ';
    expect(linkErrors(form)).toEqual({ name: 'Enter a name.', url: 'Enter a URL or add a per-game link.' });
    form.name = ' Wiki ';
    form.gameUrls.hsr = '  ';
    expect(gameUrlCount(form)).toBe(0);
    expect(linkErrors(form)).toEqual({ name: '', url: 'Enter a URL or add a per-game link.' });
    form.gameUrls.zzz = ' https://wiki.example/zzz ';
    expect(gameUrlCount(form)).toBe(1);
    expect(linkErrors(form)).toEqual({ name: '', url: '' });
    expect(buildLinkFields(form)).toEqual({ name: 'Wiki', url: '', favicon: '', type: '', gameLinks: { zzz: 'https://wiki.example/zzz' } });
  });

  it('keeps the general URL while per-game links are in use', () => {
    const form = linkForm(link('a', { gameLinks: { zzz: 'https://a.example/zzz' } }), '', ORDER);
    expect(buildLinkFields(form)).toMatchObject({ url: 'https://a.example/', gameLinks: { zzz: 'https://a.example/zzz' } });
  });

  it('keeps a type this manager does not offer', () => {
    const types = { map: 'Map' };
    expect(typeChoices(types, 'map')).toEqual([['', 'Not set'], ['map', 'Map']]);
    expect(typeChoices(types, 'future')).toEqual([['', 'Not set'], ['map', 'Map'], ['future', 'future']]);
  });
});
