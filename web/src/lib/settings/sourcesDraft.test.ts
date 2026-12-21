import { describe, expect, it } from 'vitest';
import type { FilterRule, SourceReport } from '../calendar/calendarTypes';
import { applySourcesDraft, beginSourcesDraft, putRule, removeRule, type SourcesWriter } from './sourcesDraft';

const STATUS = { okAt: null, errors: [], shown: 0 };
const REPORT: SourceReport = {
  ennead: { ...STATUS, enabled: true },
  automatonworks: { ...STATUS, enabled: false },
};

function rule(id: string, text: string): FilterRule {
  return { id, game: 'any', source: 'any', category: 'any', match: 'contains', text, action: 'hide' };
}

function recorder(failOn = ''): { writer: SourcesWriter; calls: string[] } {
  const calls: string[] = [];
  const writer: SourcesWriter = {
    setSource: async (source, enabled) => {
      calls.push(`source ${source} ${enabled}`);
    },
    create: async (created) => {
      if (created.text === failOn) {
        throw new Error('invalid regex');
      }
      calls.push(`create ${created.id}`);
    },
    update: async (updated) => {
      calls.push(`update ${updated.id} ${updated.text}`);
    },
    remove: async (id) => {
      calls.push(`remove ${id}`);
    },
  };
  return { writer, calls };
}

describe('sourcesDraft', () => {
  it('sends only what changed: deletes, creates, updates, then the switches', async () => {
    const draft = beginSourcesDraft(REPORT, [rule('a', 'tcg'), rule('b', 'quiz')]);
    putRule(draft, rule('a', 'card'));
    removeRule(draft, 'b');
    putRule(draft, rule('c', 'new'));
    draft.switches.automatonworks = true;
    const { writer, calls } = recorder();
    await applySourcesDraft(draft, writer);
    expect(calls).toEqual(['remove b', 'update a card', 'create c', 'source automatonworks true']);
  });

  it('starts every switch on that the report does not name', () => {
    const draft = beginSourcesDraft({ automatonworks: REPORT.automatonworks }, []);
    expect(draft.switches).toEqual({ ennead: true, automatonworks: false });
  });

  it('forgets a new rule deleted before it was saved', async () => {
    const draft = beginSourcesDraft(REPORT, []);
    putRule(draft, rule('n', 'x'));
    removeRule(draft, 'n');
    const { writer, calls } = recorder();
    await applySourcesDraft(draft, writer);
    expect(calls).toEqual([]);
  });

  it('repeats only what is left after a refused rule', async () => {
    const draft = beginSourcesDraft(REPORT, [rule('a', 'tcg')]);
    removeRule(draft, 'a');
    putRule(draft, rule('bad', '('));
    const failing = recorder('(');
    await expect(applySourcesDraft(draft, failing.writer)).rejects.toThrow('invalid regex');
    expect(failing.calls).toEqual(['remove a']);
    putRule(draft, rule('bad', 'fixed'));
    const retry = recorder();
    await applySourcesDraft(draft, retry.writer);
    expect(retry.calls).toEqual(['create bad']);
  });
});
