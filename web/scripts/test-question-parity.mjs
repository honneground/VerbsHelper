import assert from 'node:assert/strict';
import { execSync, spawn, spawnSync } from 'node:child_process';
import { createInterface } from 'node:readline';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';
import { readQuestionShard } from './read-question-shard.mjs';

// Version managers put a batch file named python on the Windows PATH, which only a shell can start.
const python =
  process.env.PYTHON ||
  execSync('python -c "import sys; print(sys.executable)"', { encoding: 'utf8' }).trim();
const root = fileURLToPath(new URL('../../', import.meta.url));
const server = await createServer({ server: { middlewareMode: true, watch: null } });
try {
  const { createPracticeSession, getQuestion, createWrongBookBatch, loadQuestionKinds, questionKinds } =
    await server.ssrLoadModule('/src/engine/gameEngine.ts');
  await loadQuestionKinds(questionKinds, readQuestionShard);
  const modes = [
    'polite',
    'plain',
    'syntax',
    'mixed',
    'adjective',
    'transitive_intransitive',
    'noun_copula',
    'noun_particles',
    'noun_counters'
  ];
  const practice = modes.flatMap((mode) =>
    ['en', 'zh', 'ja'].flatMap((lang) =>
      ['dict', 'masu'].flatMap((reference) => [
        { mode, levels: ['N5', 'N3'], lang, reference, options: 4, seed: 0, count: 8 },
        { mode, levels: ['ALL'], lang, reference, options: null, seed: 4294967295, count: 8 },
        { mode, levels: ['N1'], lang, reference, options: 6, seed: 1881, count: 30 },
        { mode, levels: ['ALL'], lang, reference, options: 6, seed: 1881, count: 8, includeUngraded: false }
      ])
    )
  );

  const customForms = [
    'verb/dictionary',
    'verb/te_form',
    'verb/potential',
    'adjective/negative',
    'adjective/attributive',
    'noun_copula/polite_past'
  ];
  for (const mode of ['custom', 'mixed', 'adjective', 'noun_copula', 'transitive_intransitive']) {
    for (const reference of ['dict', 'masu']) {
      const shared = { mode, lang: 'zh', reference, seed: 77, count: 40, customForms };
      practice.push(
        { ...shared, levels: ['ALL'], options: null, allowDecoys: true },
        { ...shared, levels: ['N4'], options: 3, allowDecoys: true, includeUngraded: false },
        { ...shared, levels: ['N5'], options: 9, allowDecoys: mode !== 'custom' }
      );
    }
  }

  const sample = (mode) => createPracticeSession(mode, ['ALL'], 'en', 'dict', undefined, 0).next();
  const fixtures = [
    'transitive_intransitive',
    'adjective',
    'noun_copula',
    'noun_particles',
    'noun_counters'
  ].map(sample);
  const lookup = ['en', 'zh', 'ja'].flatMap((language) =>
    fixtures.map((card) => [
      card.type,
      card.meta.itemId,
      card.meta.direction ?? card.meta.formKey ?? null,
      language,
      'dict'
    ])
  );
  const records = Object.fromEntries(
    fixtures.map((card) => [card.type, { meta: { type: card.type, ...card.meta } }])
  );
  records.missing = { meta: { type: 'verb', itemId: 'missing', formKey: 'te_form' } };

  const cli = spawnSync(
    python,
    [
      '-X',
      'utf8',
      '-c',
      `
import json, sys
from game_engine import GameEngine

request = json.load(sys.stdin)
engine = GameEngine()
practice = [
    [question.payload for question in engine.draw_practice_batch(
        case['mode'], case['levels'], case['count'], case['reference'],
        case['lang'], case['options'], case['seed'], case.get('includeUngraded', True),
        case.get('allowDecoys', False), case.get('customForms', []))]
    for case in request['practice']
]
lookup = [engine.get_question(*case).payload for case in request['lookup']]
review = [
    question.payload | {'reviewRecordKey': question.review_key}
    for question in engine.create_wrong_book_batch(request['records'], 'zh', 'masu', 4, 99, True)
]
print(json.dumps({'practice': practice, 'lookup': lookup, 'review': review}, ensure_ascii=False))
`
    ],
    {
      cwd: root,
      input: JSON.stringify({ practice, lookup, records }),
      encoding: 'utf8',
      maxBuffer: 16 * 1024 * 1024
    }
  );
  if (cli.error) throw cli.error;
  assert.equal(cli.status, 0, cli.stderr);
  const expected = JSON.parse(cli.stdout);
  let tested = 0;

  practice.forEach((c, i) => {
    const session = createPracticeSession(
      c.mode,
      c.levels,
      c.lang,
      c.reference,
      c.options ?? undefined,
      c.seed,
      c.includeUngraded,
      c.allowDecoys,
      c.customForms
    );
    const cards = Array.from({ length: Math.min(session.size, c.count) }, () => session.next());
    // The custom mode may ask one word in several forms.
    const asked = cards.map((q) => (c.mode === 'custom' ? q.id : q.meta.itemId));
    assert.equal(new Set(asked).size, cards.length, 'Repeats within one cycle');
    assert.equal(cards.length, expected.practice[i].length, JSON.stringify(c));
    cards.forEach((card, j) => {
      assert.deepStrictEqual(card, expected.practice[i][j], `${JSON.stringify(c)} card ${j + 1}`);
      assert.ok(card.options.includes(card.correctAnswer), card.id);
      tested++;
    });
  });

  lookup.forEach((c, i) => assert.deepStrictEqual(getQuestion(...c), expected.lookup[i], JSON.stringify(c)));
  const review = createWrongBookBatch(records, 'zh', 'masu', 4, 99, true);
  assert.deepStrictEqual(review, expected.review, 'Wrong-book replay differs');
  assert.equal(review.length, fixtures.length);
  assert.equal(review[0].meta.direction, fixtures[0].meta.direction);
  assert.equal(review[1].meta.formKey, fixtures[1].meta.formKey);
  const replayCase = practice[0];
  const { DEFAULT_PROGRESS } = await server.ssrLoadModule('/src/storage/index.ts');
  const progressWith = (settings, wrongRecords = {}) => ({
    value: {
      ...structuredClone(DEFAULT_PROGRESS),
      settings: { ...DEFAULT_PROGRESS.settings, ...settings },
      wrongRecords
    }
  });
  const { useQuiz } = await server.ssrLoadModule('/src/composables/useQuiz.ts');
  const previousWindow = globalThis.window;
  try {
    globalThis.window = { location: { search: '?seed=0&options=4' } };
    const quiz = useQuiz(
      progressWith({
        selectedLevels: replayCase.levels,
        language: replayCase.lang,
        referenceForm: replayCase.reference,
        ttsEnabled: false
      })
    );
    quiz.startMode(replayCase.mode);
    for (const card of expected.practice[0]) {
      assert.deepStrictEqual(quiz.currentQuestion.value, card, 'Web practice entry point differs');
      quiz.nextQuestion();
    }
  } finally {
    if (previousWindow === undefined) delete globalThis.window;
    else globalThis.window = previousWindow;
  }

  const previousUtterance = globalThis.SpeechSynthesisUtterance;
  let playing;
  let speechQuiz;
  let reviewQuiz;
  function finishSpeech(event = 'onend') {
    const finished = playing;
    playing = undefined;
    finished?.[event]?.();
  }
  try {
    globalThis.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
      }
    };
    globalThis.window = {
      location: { search: '?seed=0' },
      speechSynthesis: {
        cancel: () => finishSpeech('onerror'),
        getVoices: () => [{ lang: 'ja-JP', name: 'Test Japanese' }],
        speak: (utterance) => {
          playing = utterance;
        }
      }
    };
    const settings = {
      selectedLevels: replayCase.levels,
      language: replayCase.lang,
      referenceForm: replayCase.reference,
      ttsEnabled: true,
      autoAdvance: true,
      soundEnabled: false
    };
    const speechProgress = progressWith(settings);
    speechQuiz = useQuiz(speechProgress);
    speechQuiz.startMode(replayCase.mode);
    const first = speechQuiz.currentQuestion.value;
    await speechQuiz.selectAnswer(first.correctAnswer);
    assert.equal(playing?.text, first.correctAnswer);
    await delay(900);
    assert.equal(speechQuiz.currentQuestion.value, first, 'Auto-advance cut off the answer');

    speechQuiz.speakOptionCard(first.correctAnswer);
    await delay(900);
    assert.equal(
      speechQuiz.currentQuestion.value,
      first,
      'Cancelling the first reading advanced during replay'
    );
    finishSpeech();
    await delay(450);
    assert.equal(speechQuiz.currentQuestion.value, first, 'Auto-advance did not wait 800 ms after speech');
    await delay(450);
    const second = speechQuiz.currentQuestion.value;
    assert.notEqual(second, first, 'Finished speech did not advance');

    await speechQuiz.selectAnswer(second.correctAnswer);
    const cancelledAnswer = playing;
    speechQuiz.nextQuestion();
    const manual = speechQuiz.currentQuestion.value;
    cancelledAnswer.onend?.();
    await delay(900);
    assert.notEqual(manual, second, 'Manual advance was blocked by speech');
    assert.equal(speechQuiz.currentQuestion.value, manual, 'Stale speech advanced the next card');

    speechProgress.value.settings.ttsEnabled = false;
    await speechQuiz.selectAnswer(manual.correctAnswer);
    await delay(450);
    assert.equal(speechQuiz.currentQuestion.value, manual, 'Auto-advance did not wait 800 ms with TTS off');
    await delay(450);
    assert.notEqual(speechQuiz.currentQuestion.value, manual, 'Auto-advance stalled with TTS off');

    // One correct answer is already recorded, so the next one resolves this mistake.
    const reviewRecord = {
      recKey: 'one',
      wrongCount: 1,
      streakCorrect: 1,
      isResolved: false,
      lastUpdated: 0,
      meta: { type: 'verb', itemId: '1577980', formKey: 'te_form' }
    };
    let reviewFinished = 0;
    reviewQuiz = useQuiz(progressWith(settings, { one: reviewRecord }), () => {
      reviewFinished++;
    });
    assert.ok(reviewQuiz.startWrongReview());
    await reviewQuiz.selectAnswer(reviewQuiz.currentQuestion.value.correctAnswer);
    assert.equal(reviewFinished, 0, 'Review ended before its last reading');
    finishSpeech('onerror');
    await delay(900);
    assert.equal(reviewFinished, 1, 'Speech failure stalled the last review card');
    console.log('Verified quiz speech completion, replay, manual advance, TTS-off, and review completion.');
  } finally {
    speechQuiz?.resetQuizState();
    reviewQuiz?.resetQuizState();
    if (previousUtterance === undefined) delete globalThis.SpeechSynthesisUtterance;
    else globalThis.SpeechSynthesisUtterance = previousUtterance;
    if (previousWindow === undefined) delete globalThis.window;
    else globalThis.window = previousWindow;
  }

  const allCards = spawn(
    python,
    [
      '-X',
      'utf8',
      '-c',
      `
import json
from game_engine import GameEngine

engine = GameEngine()
for kind, items in engine.bank['items'].items():
    references = ('dict', 'masu') if kind == 'verb' else ('dict',)
    for item, question in items.items():
        for variant in engine.variants(kind, item):
            for reference in references:
                for language in ('en', 'zh', 'ja'):
                    args = [kind, item, variant, language, reference]
                    print(json.dumps([args, engine.get_question(*args).payload], ensure_ascii=False))
                if kind in engine.bank['decoys']:
                    args = [kind, item, variant, 'en', reference, None, 1, True]
                    print(json.dumps([args, engine.get_question(*args).payload], ensure_ascii=False))
`
    ],
    { cwd: root, stdio: ['ignore', 'pipe', 'inherit'] }
  );
  const finished = new Promise((resolve, reject) => {
    allCards.once('error', reject);
    allCards.once('close', resolve);
  });
  let exhaustiveCount = 0;
  try {
    const lines = createInterface({ input: allCards.stdout, crlfDelay: Infinity });
    for await (const line of lines) {
      const [args, expectedCard] = JSON.parse(line);
      const card = getQuestion(...args.map((value) => value ?? undefined));
      assert.deepStrictEqual(card, expectedCard, args.join('/'));
      assert.ok(!card.options.includes(card.lemma), card.id);
      assert.ok(card.options.includes(card.correctAnswer), card.id);
      assert.equal(new Set(card.options).size, card.options.length, card.id);
      exhaustiveCount++;
    }
    assert.equal(await finished, 0, 'CLI card enumeration failed');
  } finally {
    if (allCards.exitCode === null && allCards.signalCode === null) allCards.kill();
  }
  assert.ok(exhaustiveCount > 0);
  console.log(
    `Matched all fields of ${exhaustiveCount} card variants and ${tested + lookup.length + review.length} session and review cards across ${modes.length} modes.`
  );
} finally {
  await server.close();
}
