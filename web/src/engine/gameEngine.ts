import indexJson from '@data/question_bank_index.json';
import type {
  CustomForms,
  CustomKind,
  JLPTLevel,
  Language,
  PracticeModeId,
  Question,
  ReferenceForm,
  WrongRecord
} from '../types';

type Kind = Question['type'];

interface PromptData {
  meaning_en?: string;
  meaning_zh?: string;
  lemma?: string;
  reading?: string;
  readingText?: number;
  meaning_ja?: string;
  classLabel?: LocalizedText;
  options?: string[];
}

/** Either an index into the shard's texts, or the en, zh and ja texts themselves. */
type LocalizedText = number | [string, string, string];

interface Variant extends PromptData {
  answer: string;
  label: LocalizedText;
  rule: LocalizedText;
  explanation?: LocalizedText;
  targetReading?: string;
}

interface Item extends PromptData {
  level: string;
  /** Which patterns make up wrong forms of the word, and the results that are real Japanese. */
  decoys?: string;
  realForms?: string[];
  /** Absent when every item of the kind follows the template in the index. */
  variants?: Record<string, Variant>;
}

interface Template {
  classLabel: LocalizedText;
  decoys?: string;
  variants: Record<string, Omit<Variant, 'answer'> & { suffix: string }>;
}

type BankMode = Exclude<PracticeModeId, 'custom'>;

interface QuestionIndex {
  modes: Record<BankMode, { kind: Kind; forms: string[] }>;
  customForms: Record<CustomKind, { from: string[][]; to: string[][] }>;
  /** kind -> word pattern -> form -> [characters to cut, ending to add] */
  decoys: Partial<Record<Kind, Record<string, Record<string, [number, string][]>>>>;
  behaviors: Record<Kind, Question['behavior']>;
  counts: Record<Kind, Partial<Record<JLPTLevel | 'ungraded', number>>>;
  files: Record<Kind, string[]>;
  templates: Partial<Record<Kind, Template>>;
  formLabels: Record<string, [string, string, string]>;
  startRules: { fromDictionary: [string, string, string]; toDictionary: [string, string, string] };
}

interface QuestionShard {
  texts: [string, string, string][];
  items: Record<string, Item>;
  order: string[];
}

interface QuestionPool {
  order: string[];
  byId: Map<string, QuestionShard>;
}

const index = indexJson as unknown as QuestionIndex;
const pools = new Map<Kind, QuestionPool>();
const loading = new Map<Kind, Promise<void>>();
const languageIndex = { en: 0, zh: 1, ja: 2 };
const gradedLevels: JLPTLevel[] = ['N5', 'N4', 'N3', 'N2', 'N1'];

export const questionKinds = Object.keys(index.files) as Kind[];

export const customKinds = Object.keys(index.customForms) as CustomKind[];

/** The forms to choose from in the custom mode. The first form of a group names the choice. */
export function customChoices(kind: CustomKind): CustomForms {
  const { from, to } = index.customForms[kind];
  return { from: from.map(([form]) => form), to: to.map(([form]) => form) };
}

/** The chosen targets that differ from at least one chosen start. */
export function askableTargets(kind: CustomKind, selection: CustomForms): string[] {
  const { from, to } = customChoices(kind);
  const starts = from.filter((form) => selection.from.includes(form));
  return to.filter((form) => selection.to.includes(form) && starts.some((start) => start !== form));
}

async function fetchShard(name: string): Promise<QuestionShard> {
  const response = await fetch(`${import.meta.env.BASE_URL}question-bank/${name}`);
  if (!response.ok) throw new Error(`Could not load ${name} (${response.status})`);
  return response.json();
}

export async function loadQuestionKinds(kinds: Iterable<Kind>, read = fetchShard): Promise<void> {
  await Promise.all(
    Array.from(kinds, (kind) => {
      if (pools.has(kind)) return;
      let pending = loading.get(kind);
      if (!pending) {
        pending = Promise.all(index.files[kind].map(read))
          .then((shards) => {
            const pool: QuestionPool = { order: [], byId: new Map() };
            for (const shard of shards) {
              if (!shard?.items || !Array.isArray(shard.texts) || !Array.isArray(shard.order)) {
                throw new Error(`Invalid question data for ${kind}`);
              }
              for (const id of Object.keys(shard.items)) pool.byId.set(id, shard);
              pool.order.push(...shard.order);
            }
            pools.set(kind, pool);
          })
          .finally(() => loading.delete(kind));
        loading.set(kind, pending);
      }
      return pending;
    })
  );
}

export function loadPracticeMode(mode: PracticeModeId, customKind: CustomKind) {
  return loadQuestionKinds([mode === 'custom' ? customKind : (index.modes[mode] ?? index.modes.polite).kind]);
}

export function loadReviewKinds(records: Record<string, WrongRecord>) {
  const needed = new Set<Kind>();
  for (const record of Object.values(records)) {
    if (!record.isResolved && record.meta && questionKinds.includes(record.meta.type)) {
      needed.add(record.meta.type);
    }
  }
  return loadQuestionKinds(needed);
}

export function countQuestions(kind: Kind, levels: JLPTLevel[] = ['ALL'], includeUngraded = true) {
  const counts = index.counts[kind];
  const selected = includesAllLevels(levels)
    ? Object.entries(counts)
        .filter(([level]) => includeUngraded || level !== 'ungraded')
        .map(([, count]) => count)
    : [...new Set(levels)].map((level) => counts[level] ?? 0);
  return selected.reduce((sum, count) => sum + count, 0);
}

/** How many questions a mode draws from. A mode without items at the chosen levels uses all of its items. */
export function practiceScope(mode: BankMode, levels: JLPTLevel[], includeUngraded: boolean) {
  const { kind } = index.modes[mode];
  const matching = countQuestions(kind, levels, includeUngraded);
  return {
    size: matching || countQuestions(kind, ['ALL'], includeUngraded),
    levelsApply: matching > 0
  };
}

/** The localized name of a "type/form" key in the statistics. Empty for types with a single form. */
export function formLabel(key: string, lang: Language) {
  return index.formLabels[key]?.[languageIndex[lang]] ?? '';
}

function includesAllLevels(levels: JLPTLevel[]) {
  return levels.includes('ALL') || gradedLevels.every((level) => levels.includes(level));
}

function randomSeed() {
  return Math.floor(Math.random() * 0x100000000);
}

/** The form that the fixed modes show, and therefore never ask for. */
function promptForm(kind: Kind, referenceForm: ReferenceForm) {
  return kind === 'verb' && referenceForm === 'masu' ? 'polite_nonpast' : 'dictionary';
}

/** The form on a card without a chosen start: the preferred one, unless that is the answer. */
function startForm(kind: Kind, variants: Record<string, Variant>, key: string, referenceForm: ReferenceForm) {
  if (kind === 'noun_copula') return 'noun';
  if (kind !== 'verb' && kind !== 'adjective') return null;
  const preferred = promptForm(kind, referenceForm);
  if (key !== preferred) return preferred;
  if (key !== 'dictionary') return 'dictionary';
  // The い-adjectives have no polite form of their own.
  return 'polite_nonpast' in variants ? 'polite_nonpast' : 'past';
}

/** The word in one of its forms and the reading, or undefined when the word lacks the form. */
function wordForm(item: Item, variants: Record<string, Variant>, form: string): [string, string] | undefined {
  const { lemma = '', reading = '' } = item;
  if (form === 'dictionary' || form === 'noun') return [lemma, reading];
  const text = variants[form]?.answer;
  if (text === undefined) return undefined;
  // The kana that the lemma shares with the end of its reading are the part that inflects.
  let shared = 0;
  while (
    shared < Math.min(lemma.length, reading.length) &&
    lemma[lemma.length - 1 - shared] === reading[reading.length - 1 - shared]
  ) {
    shared++;
  }
  const stem = lemma.slice(0, lemma.length - shared);
  if (!text.startsWith(stem)) return [text, text];
  return [text, reading.slice(0, reading.length - shared) + text.slice(stem.length)];
}

/** Whether a card can show the start form and ask for the target without giving it away. */
function canStart(item: Item, variants: Record<string, Variant>, key: string, start: string) {
  const shown = wordForm(item, variants, start);
  return start !== key && shown !== undefined && shown[0] !== variants[key].answer;
}

function getPool(kind: Kind): QuestionPool {
  const pool = pools.get(kind);
  if (!pool) throw new Error(`Questions for ${kind} must be loaded before practice`);
  return pool;
}

function nextState(state: number) {
  // The CLI uses the same unsigned 32-bit generator and scaled index.
  return (Math.imul(1664525, state) + 1013904223) >>> 0;
}

function scaled(state: number, length: number) {
  return Math.floor((state * length) / 0x100000000);
}

function textHash(text: string) {
  let value = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) value = Math.imul(value ^ text.charCodeAt(i), 0x01000193);
  return value >>> 0;
}

/**
 * Pick distractors evenly, then put the answer at an equally likely position.
 * Decoys take up to half of the wrong answers, rounded up, and are mixed in between the others.
 */
function drawOptions(candidates: string[], answer: string, count: number, state: number, decoys: string[]) {
  const pool = candidates.filter((option) => option !== answer);
  const madeUp = [...decoys];
  const wrong = Math.max(1, count - 1);
  const options: string[] = [];
  while (madeUp.length && options.length < Math.floor((wrong + 1) / 2)) {
    state = nextState(state);
    options.push(...madeUp.splice(scaled(state, madeUp.length), 1));
  }
  const mixed = options.length > 0;
  while (pool.length && options.length < wrong) {
    state = nextState(state);
    const [option] = pool.splice(scaled(state, pool.length), 1);
    if (mixed) state = nextState(state);
    options.splice(mixed ? scaled(state, options.length + 1) : options.length, 0, option);
  }
  state = nextState(state);
  options.splice(scaled(state, options.length + 1), 0, answer);
  return options;
}

function variantsOf(kind: Kind, item: Item): Record<string, Variant> {
  if (item.variants) return item.variants;
  const template = index.templates[kind];
  if (!template) throw new Error(`Missing answers for ${kind}`);
  const forms = Object.entries(template.variants);
  const options = forms.map(([, form]) => item.lemma + form.suffix);
  return Object.fromEntries(
    forms.map(([key, form], i) => [
      key,
      { ...form, classLabel: template.classLabel, answer: options[i], options }
    ])
  );
}

/** Made-up forms of a word for one target form. */
function decoysOf(kind: Kind, item: Item, form: string): string[] {
  const lemma = item.lemma ?? '';
  const patterns = index.decoys[kind]?.[item.decoys ?? index.templates[kind]?.decoys ?? '']?.[form] ?? [];
  return patterns
    .map(([cut, ending]) => lemma.slice(0, lemma.length - cut) + ending)
    .filter((text) => !item.realForms?.includes(text));
}

export function getQuestion(
  kind: Kind,
  itemId: string,
  variantKey?: string,
  lang: Language = 'en',
  referenceForm: ReferenceForm = 'dict',
  optionsCount?: number,
  seed = 0,
  allowDecoys = false,
  chosenStart?: string
): Question {
  const shard = getPool(kind).byId.get(itemId);
  if (!shard) throw new Error(`Unknown ${kind} question: ${itemId}`);
  const item = shard.items[itemId];
  const variants = variantsOf(kind, item);
  const key = variantKey || Object.keys(variants)[0];
  const variant = variants[key];
  const data = { ...item, ...variant };
  const localized = (value: LocalizedText | undefined) =>
    value === undefined
      ? ''
      : (typeof value === 'number' ? shard.texts[value] : value)[languageIndex[lang] ?? 0];
  // Review and redraw keep the target, even after a change to the preferred prompt.
  const start = chosenStart ?? startForm(kind, variants, key, referenceForm);
  const [lemma, reading] = (start && wordForm(item, variants, start)) || [
    data.lemma ?? '',
    data.readingText === undefined ? (data.reading ?? '') : localized(data.readingText)
  ];
  const startFormLabel = start ? formLabel(`${kind}/${start}`, lang) : '';
  const behavior = index.behaviors[kind];
  const id = [kind, itemId, key, start].filter(Boolean).join('/');
  const candidates = (data.options ?? []).filter((option) => option !== lemma);
  const decoys = allowDecoys ? decoysOf(kind, item, key) : [];
  const options = drawOptions(
    candidates,
    variant.answer,
    optionsCount ?? behavior.defaultOptionsCount,
    (textHash(id) ^ seed) >>> 0,
    decoys
  );

  let meta: Question['meta'] = { itemId };
  if (kind === 'pair') {
    meta = { itemId, pairId: itemId, direction: key };
  } else if (kind === 'verb' || kind === 'adjective' || kind === 'noun_copula') {
    meta.formKey = key;
  }
  if (chosenStart) meta.startKey = chosenStart;

  let hint = localized(variant.rule);
  let ruleExplanation = variant.explanation === undefined ? hint : localized(variant.explanation);
  if ((kind === 'verb' || kind === 'adjective') && start && start !== 'dictionary') {
    const { fromDictionary, toDictionary } = index.startRules;
    if (key !== 'dictionary') {
      const rule = hint;
      hint = localized(fromDictionary)
        .replace('{word}', () => item.lemma ?? '')
        .replace('{rule}', () => rule);
      ruleExplanation = hint;
    } else if (kind === 'adjective' || !start.startsWith('polite')) {
      // The rule of the start names the ending of the answer, so it is not a hint.
      hint = '';
      ruleExplanation = localized(toDictionary)
        .replace('{start}', () => startFormLabel)
        .replace('{rule}', () => localized(variants[start].rule));
    }
  }
  return {
    id,
    type: kind,
    lemma,
    reading,
    startForm: start,
    startFormLabel,
    level: item.level,
    classLabel: localized(data.classLabel),
    meaning_en: data.meaning_en ?? '',
    meaning_zh: data.meaning_zh ?? '',
    meaning_ja: data.meaning_ja ?? '',
    promptFormLabel: localized(variant.label),
    options,
    correctAnswer: variant.answer,
    decoys: options.filter((option) => decoys.includes(option)),
    targetReading: variant.targetReading ?? '',
    hint,
    ruleExplanation,
    behavior,
    meta
  };
}

function itemPool(kind: Kind, levels: JLPTLevel[], includeUngraded: boolean) {
  const { byId, order } = getPool(kind);
  const levelOf = (id: string) => byId.get(id)!.items[id].level;
  const eligible = includeUngraded ? order : order.filter((id) => levelOf(id) !== 'ungraded');
  const matching = includesAllLevels(levels)
    ? eligible
    : eligible.filter((id) => levels.includes(levelOf(id) as JLPTLevel));
  return matching.length ? matching : eligible;
}

function itemOf(kind: Kind, id: string) {
  return getPool(kind).byId.get(id)!.items[id];
}

export type CustomSelection = CustomForms & { kind: CustomKind };

/** Asks the chosen targets equally often, whatever the number of words that have them. */
function createCustomSession(
  { kind, from, to }: CustomSelection,
  levels: JLPTLevel[],
  lang: Language,
  referenceForm: ReferenceForm,
  optionsCount: number | undefined,
  seed: number,
  includeUngraded: boolean,
  allowDecoys: boolean
) {
  const choices = index.customForms[kind];
  const chosenStarts = choices.from.filter(([form]) => from.includes(form)).flat();
  /** The word's form for a target, and the chosen starts that do not already show it. */
  const combine = (id: string, forms: string[]) => {
    const item = itemOf(kind, id);
    const variants = variantsOf(kind, item);
    const key = forms.find((form) => form in variants);
    return { key, starts: key ? chosenStarts.filter((start) => canStart(item, variants, key, start)) : [] };
  };
  const words = itemPool(kind, levels, includeUngraded);
  const targets = choices.to
    .filter(([form]) => to.includes(form))
    .map((forms) => {
      const pool = words.filter((id) => combine(id, forms).starts.length);
      return { forms, pool, remaining: [...pool] };
    })
    .filter(({ pool }) => pool.length);
  let state = seed;

  function nextIndex(length: number) {
    state = nextState(state);
    return scaled(state, length);
  }

  return {
    size: targets.reduce((sum, { pool }) => sum + pool.length, 0),
    next() {
      if (!targets.length) throw new Error('No questions match the practice settings');
      const { forms, pool, remaining } = targets[nextIndex(targets.length)];
      if (!remaining.length) remaining.push(...pool);
      const slot = nextIndex(remaining.length);
      const id = remaining[slot];
      remaining[slot] = remaining[remaining.length - 1];
      remaining.pop();
      const { key, starts } = combine(id, forms);
      const start = starts[nextIndex(starts.length)];
      return getQuestion(kind, id, key, lang, referenceForm, optionsCount, state, allowDecoys, start);
    }
  };
}

export function createPracticeSession(
  modeId: PracticeModeId,
  levels: JLPTLevel[],
  lang: Language = 'en',
  referenceForm: ReferenceForm = 'dict',
  optionsCount?: number,
  seed = randomSeed(),
  includeUngraded = true,
  allowDecoys = false,
  custom?: CustomSelection
) {
  if (modeId === 'custom') {
    if (!custom) throw new Error('The custom mode needs forms');
    return createCustomSession(
      custom,
      levels,
      lang,
      referenceForm,
      optionsCount,
      seed,
      includeUngraded,
      allowDecoys
    );
  }
  const { kind, forms } = index.modes[modeId] ?? index.modes.polite;
  const pool = itemPool(kind, levels, includeUngraded);
  let remaining = [...pool];
  let state = seed;
  const excluded = promptForm(kind, referenceForm);

  function nextIndex(length: number) {
    state = nextState(state);
    return scaled(state, length);
  }

  return {
    size: pool.length,
    next() {
      if (!pool.length) throw new Error('No questions match the practice settings');
      if (!remaining.length) remaining = [...pool];
      const slot = nextIndex(remaining.length);
      const id = remaining[slot];
      remaining[slot] = remaining[remaining.length - 1];
      remaining.pop();

      const variants = variantsOf(kind, itemOf(kind, id));
      const keys = Object.keys(variants);
      const permitted = (forms.length ? forms : keys).filter((key) => key in variants && key !== excluded);
      const choices = permitted.length ? permitted : keys;
      const key = choices[nextIndex(choices.length)];
      return getQuestion(kind, id, key, lang, referenceForm, optionsCount, state, allowDecoys);
    }
  };
}

/** Ask the same question again with freshly drawn options. */
export function redrawQuestion(
  question: Question,
  lang: Language,
  referenceForm: ReferenceForm,
  optionsCount?: number,
  seed = randomSeed(),
  allowDecoys = false
): Question {
  const { itemId, direction, formKey, startKey } = question.meta;
  const redrawn = getQuestion(
    question.type,
    itemId,
    direction ?? formKey,
    lang,
    referenceForm,
    optionsCount,
    seed,
    allowDecoys,
    startKey
  );
  return question.reviewRecordKey ? { ...redrawn, reviewRecordKey: question.reviewRecordKey } : redrawn;
}

/** The verb forms that can be asked, given that the form on the card never is. */
export function askableForms(itemId: string, startForm: string | null): string[] {
  const item = pools.get('verb')?.byId.get(itemId)?.items[itemId];
  return item ? Object.keys(variantsOf('verb', item)).filter((key) => key !== startForm) : [];
}

export function createWrongBookBatch(
  wrongRecords: Record<string, WrongRecord>,
  lang: Language = 'en',
  referenceForm: ReferenceForm = 'dict',
  optionsCount?: number,
  seed = randomSeed(),
  allowDecoys = false
): Question[] {
  const questions: Question[] = [];
  for (const [recordKey, record] of Object.entries(wrongRecords)) {
    if (record.isResolved || !record.meta) continue;
    const { type, itemId, pairId, direction, formKey, startKey } = record.meta;
    const id = type === 'pair' ? pairId || itemId : itemId;
    const item = pools.get(type)?.byId.get(id)?.items[id];
    if (!item) continue;
    const key = type === 'pair' ? direction : formKey;
    const variants = variantsOf(type, item);
    if (key && !Object.prototype.hasOwnProperty.call(variants, key)) continue;
    const start = key && startKey && canStart(item, variants, key, startKey) ? startKey : undefined;
    const question = getQuestion(type, id, key, lang, referenceForm, optionsCount, seed, allowDecoys, start);
    questions.push({ ...question, reviewRecordKey: recordKey });
  }
  return questions;
}
