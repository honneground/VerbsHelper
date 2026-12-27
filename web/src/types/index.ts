import type { Palette } from '../theme';

export type JLPTLevel = 'N5' | 'N4' | 'N3' | 'N2' | 'N1' | 'ALL';
export type Language = 'en' | 'zh' | 'ja';
export type RuleHintMode = 'always' | 'on_demand' | 'never';
export type ReferenceForm = 'dict' | 'masu';
export type ThemeMode = 'system' | 'dark' | 'light';

export type QuestionType = 'verb' | 'adjective' | 'pair' | 'noun_copula' | 'noun_particle' | 'noun_counter';

export type PracticeModeId =
  | 'polite'
  | 'plain'
  | 'syntax'
  | 'transitive_intransitive'
  | 'adjective'
  | 'mixed'
  | 'custom'
  | 'noun_copula'
  | 'noun_particles'
  | 'noun_counters';

/** The types of word with forms to choose in the custom mode. */
export type CustomKind = 'verb' | 'adjective' | 'noun_copula';

/** The forms that cards show and the forms they ask for. */
export interface CustomForms {
  from: string[];
  to: string[];
}

export interface QuestionBehavior {
  autoSpeakPrompt: boolean;
  showFurigana: boolean;
  forceBlurRuleBeforeAnswer: boolean;
  showRuleBulbIcon: boolean;
  showCategorySubtitle: boolean;
  defaultOptionsCount: number;
}

export interface Question {
  id: string;
  type: QuestionType;
  /** The form of the word on the card, and its name. Empty for types without forms. */
  startForm: string | null;
  startFormLabel: string;
  lemma: string;
  reading: string;
  level: string;
  classLabel: string;
  meaning_en: string;
  meaning_zh: string;
  meaning_ja?: string;
  promptFormLabel: string;
  options: string[];
  /** The options that are made-up forms. Empty unless the learner allows them. */
  decoys: string[];
  correctAnswer: string;
  targetReading: string;
  hint: string;
  ruleExplanation: string;
  behavior: QuestionBehavior;
  reviewRecordKey?: string;
  meta: {
    itemId: string;
    formKey?: string;
    /** The form chosen as the start in the custom mode. */
    startKey?: string;
    pairId?: string;
    direction?: string;
  };
}

export interface WrongRecord {
  recKey: string;
  wrongCount: number;
  streakCorrect: number;
  isResolved: boolean;
  lastUpdated: number;
  meta: {
    type: QuestionType;
    itemId: string;
    formKey?: string;
    startKey?: string;
    pairId?: string;
    direction?: string;
  };
}

export interface UserSettings {
  language: Language;
  currentLevel: JLPTLevel;
  selectedLevels: JLPTLevel[];
  includeUngraded: boolean;
  batchSize: number;
  activeMode: PracticeModeId;
  autoAdvance: boolean;
  ruleHintMode: RuleHintMode;
  referenceForm: ReferenceForm;
  soundEnabled: boolean;
  ttsEnabled: boolean;
  theme: ThemeMode;
  palette: Palette;
  optionsCount?: number;
  /** The type of word that the custom mode practises. */
  customKind: CustomKind;
  customForms: Record<CustomKind, CustomForms>;
  allowDecoys: boolean;
}

/** [correct, wrong] */
export type Tally = [number, number];

export interface PracticeStats {
  forms: Record<string, Tally>; // "type/form" -> answers
  days: Record<string, Tally>; // "YYYY-MM-DD" -> answers
}

export interface UserProgress {
  settings: UserSettings;
  masteryMatrix: Record<string, string[]>; // itemId -> forms answered correctly twice in a row
  learning: Record<string, string[]>; // itemId -> forms answered correctly once
  stats: PracticeStats;
  wrongRecords: Record<string, WrongRecord>; // recKey -> WrongRecord
}
