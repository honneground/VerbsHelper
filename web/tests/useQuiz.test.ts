import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

type SpeakCall = { text: string; onEnd?: () => void };
const speaks: SpeakCall[] = [];

vi.mock('canvas-confetti', () => ({ default: vi.fn() }));
vi.mock('idb-keyval', () => ({ get: async () => undefined, set: async () => {} }));
vi.mock('../src/services/soundService', () => ({
  soundService: {
    speakJapanese: (text: string, onEnd?: () => void) => {
      speaks.push({ text, onEnd });
    },
    stopAll: vi.fn(),
    playErrorSound: vi.fn(async () => {}),
    playSkipSound: vi.fn()
  }
}));

import { ref } from 'vue';
import { useQuiz } from '../src/composables/useQuiz';
import { DEFAULT_PROGRESS } from '../src/storage';
import type { UserProgress } from '../src/types';
import { loadQuestionKinds } from '../src/engine/gameEngine';
import { readQuestionShard } from '../scripts/read-question-shard.mjs';

beforeAll(() => loadQuestionKinds(['verb', 'noun_counter'], readQuestionShard));

const ADVANCE_MS = 800; // keep in sync with scheduleAutoAdvance in useQuiz.ts
const AFTER_ADVANCE = ADVANCE_MS + 50;

function makeProgress(settings: Partial<UserProgress['settings']> = {}) {
  const base: UserProgress = JSON.parse(JSON.stringify(DEFAULT_PROGRESS));
  Object.assign(base.settings, { ttsEnabled: false, soundEnabled: false, autoAdvance: true }, settings);
  // A real ref, as in App.vue, so computed properties such as activeWrongCount stay reactive.
  return ref(base);
}

function startQuiz(settings: Partial<UserProgress['settings']> = {}, onReviewFinished?: () => void) {
  const progress = makeProgress(settings);
  const quiz = useQuiz(progress, onReviewFinished);
  quiz.startMode('polite');
  return { progress, quiz };
}

function wrongOption(quiz: ReturnType<typeof useQuiz>) {
  const q = quiz.currentQuestion.value!;
  return q.options.find((o) => o !== q.correctAnswer)!;
}

beforeEach(() => {
  vi.useFakeTimers();
  speaks.length = 0;
});

afterEach(() => {
  vi.useRealTimers();
});

describe('answering', () => {
  it('counts a correct answer, records progress and marks the question answered', async () => {
    const { progress, quiz } = startQuiz({ autoAdvance: false });
    const q = quiz.currentQuestion.value!;
    await quiz.selectAnswer(q.correctAnswer);
    expect(quiz.hasAnswered.value).toBe(true);
    expect(quiz.isCurrentCorrect.value).toBe(true);
    expect(quiz.sessionCorrectCount.value).toBe(1);
    expect(progress.value.learning[q.meta.itemId]).toEqual([q.meta.formKey]);
    expect(progress.value.masteryMatrix).toEqual({});
    expect(progress.value.stats.forms).toEqual({ [`verb/${q.meta.formKey}`]: [1, 0] });
    expect(progress.value.wrongRecords).toEqual({});
  });

  it('records a wrong answer in the mistake ledger without granting mastery', async () => {
    const { progress, quiz } = startQuiz({ autoAdvance: false });
    const q = quiz.currentQuestion.value!;
    await quiz.selectAnswer(wrongOption(quiz));
    expect(quiz.isCurrentCorrect.value).toBe(false);
    expect(quiz.sessionWrongCount.value).toBe(1);
    expect(Object.values(progress.value.wrongRecords)).toHaveLength(1);
    expect(progress.value.masteryMatrix[q.meta.itemId]).toBeUndefined();
  });

  it('ignores a second answer to the same question', async () => {
    const { quiz } = startQuiz({ autoAdvance: false });
    const q = quiz.currentQuestion.value!;
    await quiz.selectAnswer(q.correctAnswer);
    await quiz.selectAnswer(wrongOption(quiz));
    expect(quiz.sessionCorrectCount.value).toBe(1);
    expect(quiz.sessionWrongCount.value).toBe(0);
  });

  it('crosses out made-up options once the question is answered', async () => {
    const { quiz } = startQuiz({ autoAdvance: false, allowDecoys: true });
    const q = quiz.currentQuestion.value!;
    expect(q.decoys.length).toBeGreaterThan(0);
    expect(quiz.getOptionClass(q.decoys[0])).toBe('');
    await quiz.selectAnswer(q.decoys[0]);
    expect(quiz.getOptionClass(q.decoys[0])).toBe('is-wrong is-decoy');
    expect(quiz.getOptionClass(q.correctAnswer)).toBe('is-correct');
  });

  it('starts the custom mode with the chosen forms', () => {
    const progress = makeProgress({ autoAdvance: false });
    progress.value.settings.customForms.verb = { from: ['te_form'], to: ['passive'] };
    const quiz = useQuiz(progress);
    expect(quiz.startMode('custom')).toBe(true);
    const { itemId, ...forms } = quiz.currentQuestion.value!.meta;
    expect(forms).toEqual({ formKey: 'passive', startKey: 'te_form' });
    quiz.skipQuestion();
    expect(progress.value.wrongRecords[`verb_${itemId}_passive_te_form`].meta).toMatchObject(forms);
    expect(quiz.startWrongReview()).toBe(true);
    expect(quiz.currentQuestion.value!.startForm).toBe('te_form');
    progress.value.settings.customForms.verb.to = [];
    expect(quiz.startMode('custom')).toBe(false);
  });

  it('treats skipping as a wrong, skipped answer', async () => {
    const { quiz } = startQuiz({ autoAdvance: false });
    quiz.skipQuestion();
    await vi.advanceTimersByTimeAsync(0);
    expect(quiz.isCurrentSkipped.value).toBe(true);
    expect(quiz.isCurrentCorrect.value).toBe(false);
    expect(quiz.sessionWrongCount.value).toBe(1);
  });
});

describe('auto advance', () => {
  it('advances after a correct answer when enabled', async () => {
    const { quiz } = startQuiz();
    const first = quiz.currentQuestion.value;
    await quiz.selectAnswer(first!.correctAnswer);
    expect(quiz.currentQuestion.value).toBe(first);
    await vi.advanceTimersByTimeAsync(ADVANCE_MS - 1);
    expect(quiz.currentQuestion.value).toBe(first);
    await vi.advanceTimersByTimeAsync(1);
    expect(quiz.currentQuestion.value).not.toBe(first);
    expect(quiz.hasAnswered.value).toBe(false);
  });

  it('does not advance after a wrong answer', async () => {
    const { quiz } = startQuiz();
    const first = quiz.currentQuestion.value;
    await quiz.selectAnswer(wrongOption(quiz));
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(first);
  });

  it('does not advance when the setting is off', async () => {
    const { quiz } = startQuiz({ autoAdvance: false });
    const first = quiz.currentQuestion.value;
    await quiz.selectAnswer(first!.correctAnswer);
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(first);
  });

  it('a manual next cancels the pending auto-advance (no double skip)', async () => {
    const { quiz } = startQuiz();
    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    quiz.nextQuestion();
    const manual = quiz.currentQuestion.value;
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(manual);
  });

  it('resetQuizState clears answer state and cancels auto-advance', async () => {
    const { quiz } = startQuiz();
    const first = quiz.currentQuestion.value;
    await quiz.selectAnswer(first!.correctAnswer);
    quiz.resetQuizState();
    expect(quiz.hasAnswered.value).toBe(false);
    expect(quiz.selectedAnswer.value).toBeNull();
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(first);
  });
});

describe('speech', () => {
  it('speaks the prompt shortly after a question loads when TTS is on', async () => {
    const { quiz } = startQuiz({ ttsEnabled: true, autoAdvance: false });
    await vi.advanceTimersByTimeAsync(200);
    expect(speaks.at(-1)?.text).toBe(quiz.currentQuestion.value!.lemma);
  });

  it('waits for the answer reading to finish before auto-advancing', async () => {
    const { quiz } = startQuiz({ ttsEnabled: true });
    await vi.advanceTimersByTimeAsync(200);
    const first = quiz.currentQuestion.value!;
    await quiz.selectAnswer(first.correctAnswer);
    const reading = speaks.at(-1)!;
    expect(reading.text).toBe(first.correctAnswer);
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(first);
    reading.onEnd!();
    await vi.advanceTimersByTimeAsync(ADVANCE_MS - 1);
    expect(quiz.currentQuestion.value).toBe(first);
    await vi.advanceTimersByTimeAsync(1);
    expect(quiz.currentQuestion.value).not.toBe(first);
  });

  it('speaks the correct counter answer before advancing even though the prompt is silent', async () => {
    const quiz = useQuiz(makeProgress({ ttsEnabled: true }));
    quiz.startMode('noun_counters');
    const first = quiz.currentQuestion.value!;
    await vi.advanceTimersByTimeAsync(200);
    expect(speaks).toHaveLength(0);
    await quiz.selectAnswer(first.correctAnswer);
    expect(speaks.at(-1)?.text).toBe(first.correctAnswer);
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE);
    expect(quiz.currentQuestion.value).toBe(first);
    speaks.at(-1)?.onEnd?.();
    await vi.advanceTimersByTimeAsync(ADVANCE_MS);
    expect(quiz.currentQuestion.value).not.toBe(first);
  });

  it('a stale speech callback cannot advance a newer question', async () => {
    const { quiz } = startQuiz({ ttsEnabled: true });
    await vi.advanceTimersByTimeAsync(200);
    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    const stale = speaks.at(-1)!;
    quiz.nextQuestion();
    const next = quiz.currentQuestion.value;
    stale.onEnd!();
    await vi.advanceTimersByTimeAsync(AFTER_ADVANCE * 2);
    expect(quiz.currentQuestion.value).toBe(next);
  });

  it('option cards are silent until the question is answered', async () => {
    const { quiz } = startQuiz({ ttsEnabled: true, autoAdvance: false });
    await vi.advanceTimersByTimeAsync(200);
    const before = speaks.length;
    quiz.speakOptionCard('anything');
    expect(speaks.length).toBe(before);
    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    quiz.speakOptionCard('anything');
    expect(speaks.at(-1)?.text).toBe('anything');
  });
});

describe('hint visibility', () => {
  it('blurs the rule until the hint is opened in on_demand mode', () => {
    const { quiz } = startQuiz({ ruleHintMode: 'on_demand', autoAdvance: false });
    expect(quiz.hasMaskableHint.value).toBe(true);
    expect(quiz.isRuleBlurred.value).toBe(true);
    quiz.openHintFromCard();
    expect(quiz.isRuleBlurred.value).toBe(false);
    quiz.toggleHintMask();
    expect(quiz.isRuleBlurred.value).toBe(true);
  });

  it('shows the rule at once in always mode and never in never mode', () => {
    expect(startQuiz({ ruleHintMode: 'always' }).quiz.isRuleBlurred.value).toBe(false);
    expect(startQuiz({ ruleHintMode: 'never' }).quiz.isRuleBlurred.value).toBe(true);
  });

  it('reveals the rule after answering regardless of mode', async () => {
    const { quiz } = startQuiz({ ruleHintMode: 'never', autoAdvance: false });
    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    expect(quiz.isRuleBlurred.value).toBe(false);
  });
});

describe('wrong-answer review', () => {
  function withMistakes() {
    const { progress, quiz } = startQuiz({ autoAdvance: false });
    return { progress, quiz };
  }

  it('refuses to start with no active mistakes', () => {
    const { quiz } = withMistakes();
    expect(quiz.startWrongReview()).toBe(false);
  });

  it.each([
    ['polite_nonpast', 'masu', 'dictionary', '居る', 'いる', '居ます'],
    ['dictionary', 'dict', 'polite_nonpast', '居ます', 'います', '居る']
  ] as const)(
    'keeps the %s review answer out of the prompt and speech on both attempts',
    async (formKey, referenceForm, actual, lemma, reading, answer) => {
      const progress = makeProgress({ referenceForm, autoAdvance: false, ttsEnabled: true });
      const quiz = useQuiz(progress);
      const itemId = '1577980';
      const recKey = `verb_${itemId}_${formKey}`;
      progress.value.wrongRecords[recKey] = {
        recKey,
        wrongCount: 1,
        streakCorrect: 0,
        lastUpdated: 0,
        isResolved: false,
        meta: { type: 'verb', itemId, formKey }
      };
      expect(quiz.startWrongReview()).toBe(true);
      for (let attempt = 0; attempt < 2; attempt++) {
        if (attempt) quiz.nextQuestion();
        const card = quiz.currentQuestion.value!;
        expect(card).toMatchObject({
          startForm: actual,
          lemma,
          reading,
          correctAnswer: answer,
          reviewRecordKey: recKey
        });
        expect(card.options).not.toContain(lemma);
        expect(card.options).toContain(answer);
        await vi.advanceTimersByTimeAsync(150);
        expect(speaks.at(-1)?.text).toBe(lemma);
        await quiz.selectAnswer(answer);
      }
      expect(progress.value.settings.referenceForm).toBe(referenceForm);
      expect(quiz.activeWrongCount.value).toBe(0);
      expect(quiz.currentWordMasteryTag.value).toBe('Mastered 1/15');
    }
  );

  it('replays recorded mistakes and resolves one after two correct answers', async () => {
    const { progress, quiz } = withMistakes();
    const q = quiz.currentQuestion.value!;
    await quiz.selectAnswer(wrongOption(quiz));
    expect(quiz.activeWrongCount.value).toBe(1);

    expect(quiz.startWrongReview()).toBe(true);
    expect(quiz.isWrongReviewSession.value).toBe(true);
    expect(quiz.currentQuestion.value!.meta.itemId).toBe(q.meta.itemId);

    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    expect(quiz.activeWrongCount.value).toBe(1);
    expect(quiz.startWrongReview()).toBe(true);
    await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    expect(quiz.activeWrongCount.value).toBe(0);
    expect(Object.values(progress.value.wrongRecords)[0].isResolved).toBe(true);
  });

  it('calls onReviewFinished when the queue runs out', async () => {
    const onFinished = vi.fn();
    const progress = makeProgress({ autoAdvance: false });
    const quiz = useQuiz(progress, onFinished);
    quiz.startMode('polite');
    await quiz.selectAnswer(wrongOption(quiz));
    expect(quiz.startWrongReview()).toBe(true);
    const itemId = quiz.currentQuestion.value!.meta.itemId;
    await quiz.selectAnswer(wrongOption(quiz));
    for (let streak = 1; streak <= 2; streak++) {
      quiz.nextQuestion();
      expect(onFinished).not.toHaveBeenCalled();
      expect(quiz.currentQuestion.value!.meta.itemId).toBe(itemId);
      await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
    }
    expect(quiz.activeWrongCount.value).toBe(0);
    quiz.nextQuestion();
    expect(onFinished).toHaveBeenCalledTimes(1);
  });

  it('asks other mistakes before repeating one', async () => {
    const { quiz } = startQuiz({ autoAdvance: false });
    for (let i = 0; i < 5; i++) {
      await quiz.selectAnswer(wrongOption(quiz));
      quiz.nextQuestion();
    }
    quiz.startWrongReview();
    const asked: string[] = [];
    while (quiz.activeWrongCount.value && asked.length < 20) {
      asked.push(quiz.currentQuestion.value!.reviewRecordKey!);
      await quiz.selectAnswer(quiz.currentQuestion.value!.correctAnswer);
      quiz.nextQuestion();
    }
    expect(asked).toHaveLength(10);
    expect(asked[4]).toBe(asked[0]);
    expect(new Set(asked.slice(0, 4)).size).toBe(4);
  });
});

describe('missed questions in practice', () => {
  it('returns after a few other questions until answered correctly twice', async () => {
    const { quiz, progress } = startQuiz({ autoAdvance: false });
    const missed = quiz.currentQuestion.value!;
    await quiz.selectAnswer(wrongOption(quiz));
    const returned: number[] = [];
    for (let turn = 1; turn <= 15; turn++) {
      quiz.nextQuestion();
      const q = quiz.currentQuestion.value!;
      if (q.id === missed.id) returned.push(turn);
      await quiz.selectAnswer(q.correctAnswer);
    }
    expect(returned).toEqual([5, 10]);
    expect(quiz.activeWrongCount.value).toBe(0);
    expect(progress.value.masteryMatrix[missed.meta.itemId]).toEqual([missed.meta.formKey]);
  });
});

describe('derived labels', () => {
  it('formats the level badge', () => {
    expect(startQuiz({ selectedLevels: ['N5', 'N4'] }).quiz.levelLabel.value).toBe('N5+N4');
    expect(startQuiz({ selectedLevels: ['ALL'] }).quiz.levelLabel.value).toBe('ALL');
  });

  it('localises the mastery tag', () => {
    for (const [lang, prefix] of [
      ['en', 'Mastered'],
      ['zh', '掌握'],
      ['ja', '習得']
    ] as const) {
      const { quiz } = startQuiz({ language: lang });
      if (quiz.currentQuestion.value!.type === 'verb')
        expect(quiz.currentWordMasteryTag.value.startsWith(prefix)).toBe(true);
    }
  });

  it('inserts balanced line-break hints', () => {
    const { quiz } = startQuiz();
    expect(quiz.formatBalancedLabel('Polite Form (~ます)')).toBe('Polite Form <wbr>(~ます)');
    expect(quiz.formatBalancedOption('食べませんでした')).toBe('食べ<wbr>ませんでした');
    expect(quiz.formatBalancedLabel(undefined)).toBe('');
  });
});
