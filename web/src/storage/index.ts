import { get, set } from 'idb-keyval';
import { defaultPalette, paletteNames } from '../theme';
import progressFormat from '@data/progress_format.json';
import type { CustomKind, JLPTLevel, PracticeStats, Tally, UserProgress, WrongRecord } from '../types';

const STORAGE_KEY = `${progressFormat.format}:v${progressFormat.version}`;
/** Local copies written by earlier save versions, which this version cannot use. */
const OUTDATED_KEYS = [
  'verbshelper_local_backup_v2',
  ...Array.from({ length: progressFormat.version - 1 }, (_, i) => `${progressFormat.format}:v${i + 1}`)
];
const LEVELS: JLPTLevel[] = ['N5', 'N4', 'N3', 'N2', 'N1'];
const RESOLVE_STREAK = 2;
const MAX_DAYS = 90;
const QUESTION_TYPES = ['verb', 'adjective', 'pair', 'noun_copula', 'noun_particle', 'noun_counter'];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function safeKey(key: string) {
  return (
    key.length > 0 && !Object.prototype.hasOwnProperty.call(Object.prototype, key) && key !== 'prototype'
  );
}

function nonNegativeInteger(value: unknown) {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export const DEFAULT_PROGRESS: UserProgress = {
  settings: {
    language: 'en',
    currentLevel: 'N5',
    selectedLevels: ['N5'],
    includeUngraded: true,
    batchSize: 10,
    activeMode: 'polite',
    autoAdvance: true,
    ruleHintMode: 'on_demand',
    referenceForm: 'dict',
    soundEnabled: true,
    ttsEnabled: true,
    theme: 'system',
    palette: defaultPalette,
    customKind: 'verb',
    customForms: {
      verb: { from: ['dictionary'], to: ['te_form', 'ta_form', 'nai_form'] },
      adjective: { from: ['dictionary'], to: ['te_form', 'past', 'negative'] },
      noun_copula: { from: ['noun'], to: ['plain_nonpast', 'plain_past', 'plain_negative'] }
    },
    allowDecoys: false
  },
  masteryMatrix: {},
  learning: {},
  stats: { forms: {}, days: {} },
  wrongRecords: {}
};

/**
 * Clean any reactive Proxy or circular references to avoid DataCloneError in IndexedDB
 */
function sanitize<T>(obj: T): T {
  try {
    return JSON.parse(JSON.stringify(obj));
  } catch {
    return obj;
  }
}

/** Read the local copy without waiting, so the first paint already uses the saved settings. */
export function loadLocalProgress(): UserProgress | null {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    return isRecord(saved) ? normalizeProgress(saved) : null;
  } catch (e) {
    console.warn('Failed to read from localStorage:', e);
    return null;
  }
}

export async function loadProgress(): Promise<UserProgress> {
  const local = loadLocalProgress();
  if (local) return local;
  try {
    return normalizeProgress((await get<UserProgress>(STORAGE_KEY)) ?? DEFAULT_PROGRESS);
  } catch (e) {
    console.warn('Failed to read from IndexedDB:', e);
    return normalizeProgress(DEFAULT_PROGRESS);
  }
}

export function hasOutdatedProgress(): boolean {
  try {
    return OUTDATED_KEYS.some((key) => localStorage.getItem(key) !== null);
  } catch {
    return false;
  }
}

export function discardOutdatedProgress() {
  try {
    OUTDATED_KEYS.forEach((key) => localStorage.removeItem(key));
  } catch {
    // Some browsers block localStorage entirely.
  }
}

/** The saved start and target forms, with the defaults in place of anything invalid. */
function normalizeCustomForms(saved: unknown): UserProgress['settings']['customForms'] {
  const defaults = structuredClone(DEFAULT_PROGRESS.settings.customForms);
  for (const kind of Object.keys(defaults) as CustomKind[]) {
    const chosen = isRecord(saved) ? saved[kind] : undefined;
    if (!isRecord(chosen)) continue;
    for (const side of ['from', 'to'] as const) {
      const forms = chosen[side];
      if (!Array.isArray(forms)) continue;
      defaults[kind][side] = [...new Set(forms.filter((form) => typeof form === 'string'))];
    }
  }
  return defaults;
}

function normalizeProgress(base: Partial<UserProgress>): UserProgress {
  const progress: UserProgress = {
    settings: {
      ...DEFAULT_PROGRESS.settings,
      ...(base.settings || {})
    },
    masteryMatrix: { ...base.masteryMatrix },
    learning: { ...base.learning },
    stats: { forms: { ...base.stats?.forms }, days: { ...base.stats?.days } },
    wrongRecords: { ...base.wrongRecords }
  };
  if (typeof progress.settings.includeUngraded !== 'boolean') {
    progress.settings.includeUngraded = DEFAULT_PROGRESS.settings.includeUngraded;
  }

  if (typeof progress.settings.autoAdvance !== 'boolean') {
    progress.settings.autoAdvance = true;
  }
  if (!['always', 'on_demand', 'never'].includes(progress.settings.ruleHintMode)) {
    progress.settings.ruleHintMode = 'on_demand';
  }
  if (!['dict', 'masu'].includes(progress.settings.referenceForm)) {
    progress.settings.referenceForm = 'dict';
  }
  if (typeof progress.settings.soundEnabled !== 'boolean') {
    progress.settings.soundEnabled = true;
  }
  if (typeof progress.settings.ttsEnabled !== 'boolean') {
    progress.settings.ttsEnabled = true;
  }
  if (!['en', 'zh', 'ja'].includes(progress.settings.language)) {
    progress.settings.language = DEFAULT_PROGRESS.settings.language;
  }
  if (!LEVELS.includes(progress.settings.currentLevel) && progress.settings.currentLevel !== 'ALL') {
    progress.settings.currentLevel = DEFAULT_PROGRESS.settings.currentLevel;
  }

  if (!['light', 'dark', 'system'].includes(progress.settings.theme)) {
    progress.settings.theme = 'system';
  }
  if (typeof progress.settings.allowDecoys !== 'boolean') progress.settings.allowDecoys = false;
  progress.settings.customForms = normalizeCustomForms(progress.settings.customForms);
  if (!Object.keys(DEFAULT_PROGRESS.settings.customForms).includes(progress.settings.customKind)) {
    progress.settings.customKind = DEFAULT_PROGRESS.settings.customKind;
  }
  if (!paletteNames.includes(progress.settings.palette)) progress.settings.palette = defaultPalette;
  if (!Number.isSafeInteger(progress.settings.optionsCount) || (progress.settings.optionsCount ?? 0) < 2) {
    delete progress.settings.optionsCount;
  }

  if (Array.isArray(base.settings?.selectedLevels)) {
    progress.settings.selectedLevels = [
      ...new Set(base.settings.selectedLevels.filter((level) => LEVELS.includes(level) || level === 'ALL'))
    ];
  } else {
    progress.settings.selectedLevels = [];
  }
  if (!progress.settings.selectedLevels.length) {
    progress.settings.selectedLevels =
      progress.settings.currentLevel === 'ALL' ? [...LEVELS] : [progress.settings.currentLevel];
  }

  return progress;
}

export function encodeProgressBackup(progress: UserProgress): string {
  return JSON.stringify({ ...progressFormat, progress }, null, 2);
}

/** A backup from another save version, as opposed to a file that is not a backup at all. */
export class IncompatibleBackup extends Error {}

export function decodeProgressBackup(json: string): UserProgress {
  const file: unknown = JSON.parse(json);
  if (!isRecord(file)) throw new Error('Invalid progress backup');
  if (file.format !== progressFormat.format || file.version !== progressFormat.version) {
    // Backups from before the format field had the settings at the top level.
    if (file.format === progressFormat.format || (!('format' in file) && isRecord(file.settings))) {
      throw new IncompatibleBackup('Incompatible progress version');
    }
    throw new Error('Invalid progress backup');
  }
  const base = file.progress;
  if (
    !isRecord(base) ||
    !isRecord(base.settings) ||
    !isRecord(base.masteryMatrix) ||
    !isRecord(base.wrongRecords)
  ) {
    throw new Error('Invalid progress backup');
  }
  const { learning, stats } = base;
  if (!isRecord(learning) || !isRecord(stats)) throw new Error('Invalid progress backup');
  for (const tallies of [stats.forms, stats.days]) {
    if (
      !isRecord(tallies) ||
      !Object.entries(tallies).every(
        ([key, tally]) =>
          safeKey(key) && Array.isArray(tally) && tally.length === 2 && tally.every(nonNegativeInteger)
      )
    ) {
      throw new Error('Invalid practice statistics');
    }
  }
  for (const [id, forms] of [...Object.entries(base.masteryMatrix), ...Object.entries(learning)]) {
    if (!safeKey(id) || !Array.isArray(forms) || !forms.every((form) => typeof form === 'string')) {
      throw new Error('Invalid mastery record');
    }
  }
  for (const [key, record] of Object.entries(base.wrongRecords)) {
    if (
      !safeKey(key) ||
      !isRecord(record) ||
      record.recKey !== key ||
      !nonNegativeInteger(record.wrongCount) ||
      !nonNegativeInteger(record.streakCorrect) ||
      !nonNegativeInteger(record.lastUpdated) ||
      typeof record.isResolved !== 'boolean' ||
      !isRecord(record.meta) ||
      typeof record.meta.type !== 'string' ||
      !QUESTION_TYPES.includes(record.meta.type) ||
      typeof record.meta.itemId !== 'string' ||
      !safeKey(record.meta.itemId) ||
      ![record.meta.formKey, record.meta.startKey, record.meta.pairId, record.meta.direction].every(
        (value) => value === undefined || typeof value === 'string'
      )
    ) {
      throw new Error('Invalid mistake record');
    }
  }
  return normalizeProgress(base as unknown as UserProgress);
}

export async function saveProgress(progress: UserProgress): Promise<boolean> {
  const cleanData = sanitize(progress);
  let savedLocally = false;
  let staleLocal: string | null = null;

  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(cleanData));
    savedLocally = true;
  } catch (error) {
    console.warn('localStorage save failed:', error);
    try {
      staleLocal = localStorage.getItem(STORAGE_KEY);
    } catch {
      // Some browsers block localStorage entirely.
    }
  }

  try {
    await set(STORAGE_KEY, cleanData);
    // An older local copy would otherwise take precedence on reload.
    if (staleLocal !== null && localStorage.getItem(STORAGE_KEY) === staleLocal) {
      localStorage.removeItem(STORAGE_KEY);
    }
    return true;
  } catch (error) {
    console.warn('Progress fallback save failed:', error);
    return savedLocally;
  }
}

/**
 * Record an answer result.
 * CRITICAL FIX: Only add to wrongRecords when the user actually makes a mistake (!isCorrect)!
 * If the answer is correct and not currently reviewing a mistake, DO NOT create a wrong record!
 */
export function recordAnswerInState(
  progress: UserProgress,
  recKey: string,
  isCorrect: boolean,
  isWrongMode: boolean,
  meta: WrongRecord['meta']
): { streak: number; resolved: boolean } {
  let resolved = false;
  let streak = 0;

  if (isCorrect) {
    if (isWrongMode && progress.wrongRecords[recKey]) {
      const rec = progress.wrongRecords[recKey];
      rec.streakCorrect = (rec.streakCorrect || 0) + 1;
      rec.lastUpdated = Date.now();
      streak = rec.streakCorrect;
      if (rec.streakCorrect >= RESOLVE_STREAK) {
        rec.isResolved = true;
        resolved = true;
      }
    }
  } else {
    // Only record when answering incorrectly!
    const existing = progress.wrongRecords[recKey] || {
      recKey,
      wrongCount: 0,
      streakCorrect: 0,
      isResolved: false,
      lastUpdated: Date.now(),
      meta
    };
    existing.wrongCount += 1;
    existing.streakCorrect = 0;
    existing.isResolved = false;
    existing.lastUpdated = Date.now();
    progress.wrongRecords[recKey] = existing;
    streak = 0;
  }

  return { streak, resolved };
}

/**
 * A verb form counts as mastered after two correct answers in a row, and stops counting after a mistake.
 */
export function recordFormResultInState(
  progress: UserProgress,
  itemId: string,
  formKey: string,
  isCorrect: boolean
): void {
  const mastered = progress.masteryMatrix[itemId] ?? [];
  const learning = progress.learning[itemId] ?? [];
  const without = (forms: string[]) => forms.filter((form) => form !== formKey);
  const update = (rows: Record<string, string[]>, forms: string[]) => {
    if (forms.length) rows[itemId] = forms;
    else delete rows[itemId];
  };
  if (!isCorrect) {
    update(progress.masteryMatrix, without(mastered));
    update(progress.learning, without(learning));
  } else if (learning.includes(formKey)) {
    update(progress.learning, without(learning));
    update(progress.masteryMatrix, [...without(mastered), formKey]);
  } else if (!mastered.includes(formKey)) {
    update(progress.learning, [...learning, formKey]);
  }
}

/** The local calendar day, so that late-evening practice is not filed under the next UTC day. */
export function localDay(date = new Date()): string {
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function recordStatsInState(
  stats: PracticeStats,
  meta: WrongRecord['meta'],
  isCorrect: boolean,
  day = localDay()
): void {
  const add = (rows: Record<string, Tally>, key: string) => {
    const [correct, wrong] = rows[key] ?? [0, 0];
    rows[key] = isCorrect ? [correct + 1, wrong] : [correct, wrong + 1];
  };
  add(stats.forms, `${meta.type}/${meta.formKey ?? meta.direction ?? ''}`);
  add(stats.days, day);
  for (const old of Object.keys(stats.days).sort().slice(0, -MAX_DAYS)) delete stats.days[old];
}
