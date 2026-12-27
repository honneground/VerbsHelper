import { beforeEach, describe, expect, it, vi } from 'vitest';

const idb = new Map<string, unknown>();
vi.mock('idb-keyval', () => ({
  get: async (key: string) => idb.get(key),
  set: async (key: string, value: unknown) => {
    idb.set(key, value);
  }
}));

import {
  DEFAULT_PROGRESS,
  decodeProgressBackup,
  discardOutdatedProgress,
  encodeProgressBackup,
  hasOutdatedProgress,
  IncompatibleBackup,
  loadLocalProgress,
  loadProgress,
  recordAnswerInState,
  recordFormResultInState,
  recordStatsInState,
  saveProgress
} from '../src/storage';
import type { UserProgress } from '../src/types';

import progressFormat from '@data/progress_format.json';

const STORAGE_KEY = `${progressFormat.format}:v${progressFormat.version}`;
const meta = { type: 'verb' as const, itemId: '1', formKey: 'te_form' };

function freshProgress(): UserProgress {
  return JSON.parse(JSON.stringify(DEFAULT_PROGRESS));
}

function stubLocalStorage(initial: Record<string, string> = {}) {
  const store = new Map(Object.entries(initial));
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => {
      store.set(k, v);
    },
    removeItem: (k: string) => {
      store.delete(k);
    }
  });
  return store;
}

beforeEach(() => {
  idb.clear();
  stubLocalStorage();
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

describe('recordAnswerInState', () => {
  it('does not create a wrong record for a correct answer outside review', () => {
    const p = freshProgress();
    recordAnswerInState(p, 'k', true, false, meta);
    expect(p.wrongRecords).toEqual({});
  });

  it('creates a wrong record on a mistake and resets the streak on repeat mistakes', () => {
    const p = freshProgress();
    recordAnswerInState(p, 'k', false, false, meta);
    recordAnswerInState(p, 'k', false, false, meta);
    expect(p.wrongRecords.k).toMatchObject({ wrongCount: 2, streakCorrect: 0, isResolved: false });
  });

  it('resolves a mistake only after two consecutive correct review answers', () => {
    const p = freshProgress();
    recordAnswerInState(p, 'k', false, false, meta);
    const first = recordAnswerInState(p, 'k', true, true, meta);
    expect(first).toEqual({ streak: 1, resolved: false });
    expect(p.wrongRecords.k.isResolved).toBe(false);
    const second = recordAnswerInState(p, 'k', true, true, meta);
    expect(second).toEqual({ streak: 2, resolved: true });
    expect(p.wrongRecords.k.isResolved).toBe(true);
  });

  it('breaks the correct streak when a review answer is wrong', () => {
    const p = freshProgress();
    recordAnswerInState(p, 'k', false, false, meta);
    recordAnswerInState(p, 'k', true, true, meta);
    recordAnswerInState(p, 'k', false, true, meta);
    expect(p.wrongRecords.k.streakCorrect).toBe(0);
    expect(recordAnswerInState(p, 'k', true, true, meta).resolved).toBe(false);
  });

  it('ignores correct answers in review mode for keys that were never wrong', () => {
    const p = freshProgress();
    expect(recordAnswerInState(p, 'ghost', true, true, meta)).toEqual({ streak: 0, resolved: false });
    expect(p.wrongRecords.ghost).toBeUndefined();
  });
});

describe('recordFormResultInState', () => {
  it('grants mastery after two correct answers in a row and withdraws it after a mistake', () => {
    const p = freshProgress();
    recordFormResultInState(p, '1', 'te_form', true);
    expect(p.masteryMatrix).toEqual({});
    expect(p.learning).toEqual({ '1': ['te_form'] });
    recordFormResultInState(p, '1', 'te_form', false);
    recordFormResultInState(p, '1', 'te_form', true);
    expect(p.masteryMatrix).toEqual({});
    recordFormResultInState(p, '1', 'te_form', true);
    recordFormResultInState(p, '1', 'te_form', true);
    expect(p.masteryMatrix).toEqual({ '1': ['te_form'] });
    expect(p.learning).toEqual({});
    recordFormResultInState(p, '1', 'te_form', false);
    expect(p.masteryMatrix).toEqual({});
  });
});

describe('recordStatsInState', () => {
  it('counts answers per form and per day and drops the oldest days', () => {
    const { stats } = freshProgress();
    recordStatsInState(stats, meta, true, '2026-01-01');
    recordStatsInState(stats, meta, false, '2026-01-01');
    recordStatsInState(stats, { type: 'noun_counter', itemId: 'c' }, true, '2026-01-02');
    expect(stats.forms).toEqual({ 'verb/te_form': [1, 1], 'noun_counter/': [1, 0] });
    expect(stats.days).toEqual({ '2026-01-01': [1, 1], '2026-01-02': [1, 0] });
    for (let day = 0; day < 90; day++) recordStatsInState(stats, meta, true, `2027-${100 + day}`);
    expect(Object.keys(stats.days)).toHaveLength(90);
    expect(stats.days['2026-01-02']).toBeUndefined();
  });
});

describe('loadProgress', () => {
  it('returns defaults when nothing is stored', async () => {
    expect(await loadProgress()).toEqual(DEFAULT_PROGRESS);
  });

  it('ignores old local and IndexedDB saves when the progress version changes', async () => {
    const old = freshProgress();
    old.settings.language = 'zh';
    const key = `${progressFormat.format}:v${progressFormat.version - 1}`;
    stubLocalStorage({ [key]: JSON.stringify(old), verbshelper_local_backup_v2: JSON.stringify(old) });
    idb.set(key, old);
    idb.set('verbshelper_progress_v2', old);
    expect(await loadProgress()).toEqual(DEFAULT_PROGRESS);
  });

  it('reports an outdated local save until the learner dismisses the notice', () => {
    const current = JSON.stringify(freshProgress());
    const store = stubLocalStorage({ [STORAGE_KEY]: current });
    expect(hasOutdatedProgress()).toBe(false);
    for (const key of ['verbshelper_local_backup_v2', `${progressFormat.format}:v1`]) {
      store.set(key, '{}');
      expect(hasOutdatedProgress()).toBe(true);
      discardOutdatedProgress();
      expect(hasOutdatedProgress()).toBe(false);
    }
    expect([...store]).toEqual([[STORAGE_KEY, current]]);
  });

  it('reads the local copy at once and reports a missing or damaged one', () => {
    expect(loadLocalProgress()).toBeNull();
    const saved = freshProgress();
    saved.settings.palette = 'sakura';
    const store = stubLocalStorage({ [STORAGE_KEY]: JSON.stringify(saved) });
    expect(loadLocalProgress()).toEqual(saved);
    for (const damaged of ['{not json', '[]', '1']) {
      store.set(STORAGE_KEY, damaged);
      expect(loadLocalProgress()).toBeNull();
    }
  });

  it('repairs invalid setting values', async () => {
    stubLocalStorage({
      [STORAGE_KEY]: JSON.stringify({
        settings: {
          autoAdvance: 'yes',
          ruleHintMode: 'bogus',
          referenceForm: 'x',
          soundEnabled: 1,
          ttsEnabled: null
        }
      })
    });
    const { settings } = await loadProgress();
    expect(settings).toMatchObject({
      autoAdvance: true,
      ruleHintMode: 'on_demand',
      referenceForm: 'dict',
      soundEnabled: true,
      ttsEnabled: true
    });
  });

  it('keeps chosen forms and repairs invalid custom settings', async () => {
    const load = async (settings: object) => {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ settings }));
      return (await loadProgress()).settings;
    };
    expect(await load({})).toMatchObject({
      allowDecoys: false,
      customKind: 'verb',
      customForms: DEFAULT_PROGRESS.settings.customForms
    });
    expect(
      await load({
        allowDecoys: 'yes',
        customKind: 'pair',
        customForms: { verb: { from: ['te_form', 3, 'te_form'], to: 'all' }, adjective: 5, pair: {} }
      })
    ).toMatchObject({
      allowDecoys: false,
      customKind: 'verb',
      customForms: {
        ...DEFAULT_PROGRESS.settings.customForms,
        verb: { from: ['te_form'], to: DEFAULT_PROGRESS.settings.customForms.verb.to }
      }
    });
    expect(await load({ customForms: ['verb/passive'] })).toMatchObject({
      customForms: DEFAULT_PROGRESS.settings.customForms
    });
    const none = { verb: { from: [], to: [] } };
    expect(await load({ allowDecoys: true, customKind: 'noun_copula', customForms: none })).toMatchObject({
      allowDecoys: true,
      customKind: 'noun_copula',
      customForms: none
    });
  });

  it('rebuilds selectedLevels from currentLevel, expanding ALL', async () => {
    stubLocalStorage({
      [STORAGE_KEY]: JSON.stringify({ settings: { currentLevel: 'ALL', selectedLevels: [] } })
    });
    expect((await loadProgress()).settings.selectedLevels).toEqual(['N5', 'N4', 'N3', 'N2', 'N1']);
  });

  it('falls back to IndexedDB when localStorage is empty', async () => {
    idb.set(STORAGE_KEY, { settings: { language: 'ja' }, masteryMatrix: {}, wrongRecords: {} });
    expect((await loadProgress()).settings.language).toBe('ja');
  });

  it('survives corrupt localStorage JSON', async () => {
    stubLocalStorage({ [STORAGE_KEY]: '{not json' });
    expect(await loadProgress()).toEqual(DEFAULT_PROGRESS);
  });
});

describe('saveProgress', () => {
  it('restores from IndexedDB if localStorage cannot replace an older copy', async () => {
    const local = stubLocalStorage({ [STORAGE_KEY]: JSON.stringify(freshProgress()) });
    localStorage.setItem = () => {
      throw new Error('Quota exceeded');
    };
    const restored = freshProgress();
    restored.settings.language = 'ja';
    expect(await saveProgress(restored)).toBe(true);
    expect(local.has(STORAGE_KEY)).toBe(false);
    expect(await loadProgress()).toEqual(restored);
  });

  it('writes to both localStorage and IndexedDB and round-trips', async () => {
    const store = stubLocalStorage();
    const p = freshProgress();
    p.settings.language = 'zh';
    recordFormResultInState(p, '9', 'passive', true);
    await saveProgress(p);
    expect(JSON.parse(store.get(STORAGE_KEY)!).settings.language).toBe('zh');
    expect(idb.get(STORAGE_KEY)).toEqual(JSON.parse(JSON.stringify(p)));
    expect((await loadProgress()).learning).toEqual({ '9': ['passive'] });
  });
});

describe('progress backups', () => {
  it('round-trips current exports with settings, mastery and mistakes', () => {
    const progress = freshProgress();
    progress.settings.language = 'ja';
    recordAnswerInState(progress, 'k', false, false, meta);
    recordFormResultInState(progress, '1', 'te_form', true);
    recordStatsInState(progress.stats, meta, true);
    expect(decodeProgressBackup(encodeProgressBackup(progress))).toEqual(progress);
    expect(() => decodeProgressBackup(JSON.stringify(progress))).toThrow(IncompatibleBackup);
    const old = JSON.stringify({ ...progressFormat, version: 1, progress });
    expect(() => decodeProgressBackup(old)).toThrow(IncompatibleBackup);
    expect(() => decodeProgressBackup('{"name":"other app"}')).not.toThrow(IncompatibleBackup);
    expect(() => decodeProgressBackup('{"name":"other app"}')).toThrow();
  });

  it.each([
    {},
    { settings: {} },
    { ...freshProgress(), masteryMatrix: { '1': false } },
    { ...freshProgress(), learning: { '1': [2] } },
    { ...freshProgress(), stats: { forms: {}, days: { '2026-01-01': [1] } } },
    { ...freshProgress(), wrongRecords: { k: { meta: {} } } }
  ])('rejects incomplete or corrupt progress', (progress) => {
    const file = JSON.stringify({ ...progressFormat, progress });
    expect(() => decodeProgressBackup(file)).toThrow();
  });
});
