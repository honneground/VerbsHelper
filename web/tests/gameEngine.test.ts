import { describe, expect, it } from 'vitest';
import {
  askableTargets,
  createPracticeSession,
  createWrongBookBatch,
  getQuestion,
  countQuestions,
  customChoices,
  customKinds,
  formLabel,
  loadQuestionKinds,
  practiceScope,
  questionKinds
} from '../src/engine/gameEngine';
import type { CustomKind, PracticeModeId, WrongRecord } from '../src/types';
import report from '@data/sources/TRAINING_POOL_REPORT.json';

import { readQuestionShard } from '../scripts/read-question-shard.mjs';

await loadQuestionKinds(questionKinds, readQuestionShard);

function draw(session: ReturnType<typeof createPracticeSession>, n: number) {
  return Array.from({ length: n }, () => session.next());
}

describe('custom mode and made-up options', () => {
  const custom = (kind: CustomKind, from: string[], to: string[], decoys = false) =>
    createPracticeSession('custom', ['ALL'], 'en', 'dict', undefined, 9, true, decoys, { kind, from, to });

  it('shows the chosen starts and asks for the chosen targets', () => {
    const cards = draw(custom('adjective', ['past', 'polite_nonpast'], ['dictionary', 'negative']), 300);
    const kinds = (key: 'formKey' | 'startKey') => new Set(cards.map((card) => card.meta[key]));
    expect(kinds('startKey')).toEqual(new Set(['past', 'ta_form', 'polite_nonpast']));
    expect(kinds('formKey')).toEqual(new Set(['dictionary', 'negative', 'nai_form']));
    for (const card of cards) {
      expect(card.startForm).toBe(card.meta.startKey);
      expect(card.options).not.toContain(card.lemma);
    }
  });

  it('starts from a noun or from one of its copula forms', () => {
    const [noun] = draw(custom('noun_copula', ['noun'], ['polite_past']), 1);
    expect(noun.correctAnswer).toBe(`${noun.lemma}でした`);
    const [past] = draw(custom('noun_copula', ['plain_past'], ['te_form']), 1);
    expect(past.lemma).toMatch(/だった$/);
    expect(past.reading).toMatch(/だった$/);
  });

  it('has nothing to ask without a target that differs from the start', () => {
    for (const [from, to] of [
      [[], ['te_form']],
      [['te_form'], []],
      [['te_form'], ['te_form']],
      [['unknown'], ['te_form']]
    ]) {
      expect(custom('verb', from, to).size).toBe(0);
      expect(askableTargets('verb', { from, to })).toEqual([]);
    }
    expect(askableTargets('verb', { from: ['te_form'], to: ['te_form', 'ta_form'] })).toEqual(['ta_form']);
  });

  it('names every choice in each language', () => {
    for (const kind of customKinds) {
      const { from, to } = customChoices(kind);
      for (const form of [...from, ...to]) {
        for (const lang of ['en', 'zh', 'ja'] as const)
          expect(formLabel(`${kind}/${form}`, lang)).not.toBe('');
      }
    }
  });

  it('mixes in made-up forms only when allowed', () => {
    expect(draw(custom('verb', ['dictionary'], ['te_form']), 200).every((card) => !card.decoys.length)).toBe(
      true
    );
    const cards = draw(custom('verb', ['dictionary'], ['te_form'], true), 200);
    // A few words keep only real options, because all their made-up forms exist after all.
    expect(cards.filter((card) => card.decoys.length).length).toBeGreaterThan(195);
    for (const card of cards) {
      expect(card.decoys.length).toBeLessThanOrEqual(3);
      expect(card.options).toEqual(expect.arrayContaining(card.decoys));
      expect(card.decoys).not.toContain(card.correctAnswer);
    }
  });
});

describe('question bank', () => {
  it('uses one answer-free particle hint', () => {
    const card = getQuestion('noun_particle', 'p_ninjal_47222a13ec09baed6fc7', undefined, 'zh');
    expect(card.hint).toBe('在「折れている」描述的情境中，「本のページの角」是发生变化的事物。');
    expect(card.ruleExplanation).toBe(card.hint);
  });

  it('contains the documented dataset sizes', () => {
    expect(countQuestions('verb')).toBe(report['verbs_jlpt.json'].active);
    expect(countQuestions('adjective')).toBe(report['adjectives_jlpt.json'].active);
    expect(countQuestions('pair')).toBe(report['verb_pairs.json'].active);
    expect(countQuestions('noun_copula')).toBe(report['nouns_copula.json'].active);
    expect(countQuestions('noun_particle')).toBe(report['noun_particles.json'].active);
    expect(countQuestions('noun_counter')).toBe(report['noun_counters.json'].active);
  });

  it('explains pairs and noun endings only after the answer', () => {
    const modes = [
      ['transitive_intransitive', '自动词'],
      ['noun_copula', '名词']
    ] as const;
    for (const [mode, text] of modes) {
      const card = createPracticeSession(mode, ['ALL'], 'zh', 'dict', undefined, 3).next();
      expect(card.hint).toBe('');
      expect(card.ruleExplanation).toContain(text);
    }
  });

  it('reports when the selected levels do not apply to a mode', () => {
    expect(practiceScope('noun_counters', ['N5'], true)).toEqual({
      size: countQuestions('noun_counter'),
      levelsApply: false
    });
    expect(practiceScope('noun_counters', ['N5'], false).size).toBe(0);
    expect(practiceScope('polite', ['N5'], true)).toEqual({
      size: countQuestions('verb', ['N5']),
      levelsApply: true
    });
  });

  it('names every practised form in the statistics', () => {
    for (const mode of ['mixed', 'adjective', 'noun_copula', 'transitive_intransitive'] as const) {
      for (const card of draw(createPracticeSession(mode, ['ALL'], 'ja', 'dict', undefined, 8), 60)) {
        const key = `${card.type}/${card.meta.formKey ?? card.meta.direction}`;
        expect(formLabel(key, 'ja')).toBe(card.promptFormLabel);
      }
    }
  });

  it('includes the ungraded pool when all five levels are selected', () => {
    const levels = ['N5', 'N4', 'N3', 'N2', 'N1'] as const;
    expect(createPracticeSession('adjective', [...levels]).size).toBe(report['adjectives_jlpt.json'].active);
    expect(levels.reduce((total, level) => total + countQuestions('adjective', [level]), 0)).toBe(
      report['adjectives_jlpt.json'].active - report['adjectives_jlpt.json'].ungraded
    );
  });

  it('excludes ungraded items even when the pool would normally fall back to all questions', () => {
    const session = createPracticeSession('noun_copula', ['ALL'], 'en', 'dict', undefined, 5, false);
    expect(session.size).toBe(countQuestions('noun_copula', ['ALL'], false));
    expect(draw(session, session.size).every((card) => card.level !== 'ungraded')).toBe(true);
    expect(createPracticeSession('noun_counters', ['N5'], 'en', 'dict', undefined, 5, false).size).toBe(0);
    expect(
      createPracticeSession('noun_counters', ['N5'], 'en', 'dict', undefined, 5, true).size
    ).toBeGreaterThan(0);
  });
});

describe('createPracticeSession', () => {
  it('is deterministic for a given seed', () => {
    const a = draw(createPracticeSession('mixed', ['ALL'], 'en', 'dict', undefined, 42), 20).map((q) => q.id);
    const b = draw(createPracticeSession('mixed', ['ALL'], 'en', 'dict', undefined, 42), 20).map((q) => q.id);
    expect(a).toEqual(b);
  });

  it('every question contains its correct answer exactly once among the options', () => {
    const modes: PracticeModeId[] = ['polite', 'plain', 'mixed'];
    for (const mode of modes) {
      for (const q of draw(createPracticeSession(mode, ['ALL'], 'en', 'dict', undefined, 7), 150)) {
        expect(q.options.filter((o) => o === q.correctAnswer)).toHaveLength(1);
        expect(new Set(q.options).size).toBe(q.options.length);
      }
    }
  });

  it('puts the answer at every position about equally often', () => {
    for (const mode of ['mixed', 'adjective', 'noun_copula', 'transitive_intransitive'] as const) {
      const positions = new Array(6).fill(0);
      for (const q of draw(createPracticeSession(mode, ['ALL'], 'en', 'dict', 6, 13), 1800)) {
        expect(q.options).toHaveLength(6);
        positions[q.options.indexOf(q.correctAnswer)]++;
      }
      for (const count of positions) expect(Math.abs(count - 300), `${mode} ${positions}`).toBeLessThan(75);
    }
  });

  it('respects the selected JLPT levels', () => {
    for (const q of draw(createPracticeSession('mixed', ['N5'], 'en', 'dict', undefined, 1), 100)) {
      expect(q.level).toBe('N5');
    }
  });

  it('never asks for the dictionary form when the prompt is the dictionary form', () => {
    for (const q of draw(createPracticeSession('plain', ['ALL'], 'en', 'dict', undefined, 3), 200)) {
      expect(q.meta.formKey).not.toBe('dictionary');
      expect(q.correctAnswer).not.toBe(q.lemma);
    }
  });

  it('never asks for polite non-past when the prompt is the masu form', () => {
    for (const q of draw(createPracticeSession('polite', ['ALL'], 'en', 'masu', undefined, 3), 200)) {
      expect(q.meta.formKey).not.toBe('polite_nonpast');
    }
  });

  it('does not repeat an item until the pool is exhausted', () => {
    const session = createPracticeSession('mixed', ['N5'], 'en', 'dict', undefined, 11);
    const ids = draw(session, session.size).map((q) => q.meta.itemId);
    expect(new Set(ids).size).toBe(session.size);
  });

  it('honours a custom option count', () => {
    for (const q of draw(createPracticeSession('mixed', ['ALL'], 'en', 'dict', 4, 5), 50)) {
      expect(q.options.length).toBeLessThanOrEqual(4);
      expect(q.options).toContain(q.correctAnswer);
    }
  });

  it('localises labels per language', () => {
    const en = createPracticeSession('mixed', ['N5'], 'en', 'dict', undefined, 9).next();
    const zh = createPracticeSession('mixed', ['N5'], 'zh', 'dict', undefined, 9).next();
    expect(en.id).toBe(zh.id);
    expect(en.promptFormLabel).not.toBe(zh.promptFormLabel);
  });
});

describe('getQuestion', () => {
  it('uses the masu form as the prompt when requested', () => {
    for (const q of draw(createPracticeSession('mixed', ['ALL'], 'en', 'masu', undefined, 2), 50)) {
      expect(q.type).toBe('verb');
      expect(q.lemma.endsWith('ます')).toBe(true);
    }
  });

  it('builds transitive/intransitive pair questions with a direction', () => {
    for (const q of draw(
      createPracticeSession('transitive_intransitive', ['ALL'], 'en', 'dict', undefined, 4),
      30
    )) {
      expect(q.type).toBe('pair');
      expect(q.meta.pairId).toBe(q.meta.itemId);
      expect(q.meta.direction).toBeTruthy();
      expect(q.options).toContain(q.correctAnswer);
    }
  });

  it('builds a question for every practice mode', () => {
    const modes: PracticeModeId[] = [
      'polite',
      'plain',
      'syntax',
      'transitive_intransitive',
      'adjective',
      'mixed',
      'noun_copula',
      'noun_particles',
      'noun_counters'
    ];
    for (const mode of modes) {
      const q = createPracticeSession(mode, ['ALL'], 'en', 'dict', undefined, 1).next();
      expect(q.correctAnswer, mode).toBeTruthy();
      expect(q.options, mode).toContain(q.correctAnswer);
    }
  });
});

describe('createWrongBookBatch', () => {
  const sample = createPracticeSession('mixed', ['N5'], 'en', 'dict', undefined, 21).next();
  const record = (overrides: Partial<WrongRecord> = {}): WrongRecord => ({
    recKey: 'r',
    wrongCount: 1,
    streakCorrect: 0,
    isResolved: false,
    lastUpdated: 0,
    meta: { type: sample.type, itemId: sample.meta.itemId, formKey: sample.meta.formKey },
    ...overrides
  });

  it('rebuilds unresolved mistakes and tags them with their record key', () => {
    const [q] = createWrongBookBatch({ r: record() }, 'en', 'dict');
    expect(q.id.startsWith(`${sample.type}/${sample.meta.itemId}/`)).toBe(true);
    expect(q.meta.formKey).toBe(sample.meta.formKey);
    expect(q.reviewRecordKey).toBe('r');
  });

  it('skips resolved records and records that no longer exist in the bank', () => {
    const batch = createWrongBookBatch(
      {
        resolved: record({ isResolved: true }),
        missing: record({ meta: { type: 'verb', itemId: 'does-not-exist', formKey: 'te_form' } }),
        badForm: record({ meta: { type: sample.type, itemId: sample.meta.itemId, formKey: 'no_such_form' } })
      },
      'en',
      'dict'
    );
    expect(batch).toEqual([]);
  });

  it('exposes getQuestion for direct lookups', () => {
    const q = getQuestion(sample.type, sample.meta.itemId, sample.meta.formKey, 'en', 'dict');
    expect(q.correctAnswer).toBe(sample.correctAnswer);
  });
});
