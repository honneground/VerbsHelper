import {
  Flower2,
  Leaf,
  Puzzle,
  ArrowLeftRight,
  Palette,
  Dices,
  BookOpen,
  MapPin,
  Boxes,
  SlidersHorizontal,
  type LucideIcon
} from 'lucide-vue-next';
import type { UI_STRINGS } from './engine/i18n';
import type { CustomKind, PracticeModeId } from './types';

type StringKey = keyof typeof UI_STRINGS.en;

interface PracticeMode {
  icon: LucideIcon;
  title: StringKey;
  subtitle: StringKey;
  group: 'inflection' | 'noun' | 'custom';
}

/** The names of the word types in the custom mode. */
export const kindTitles: Record<CustomKind, StringKey> = {
  verb: 'kindVerb',
  adjective: 'kindAdjective',
  noun_copula: 'kindNoun'
};

/** The practice modes in menu order. */
export const PRACTICE_MODES: Record<PracticeModeId, PracticeMode> = {
  polite: { icon: Flower2, title: 'modePolite', subtitle: 'modePoliteSub', group: 'inflection' },
  plain: { icon: Leaf, title: 'modePlain', subtitle: 'modePlainSub', group: 'inflection' },
  syntax: { icon: Puzzle, title: 'modeSyntax', subtitle: 'modeSyntaxSub', group: 'inflection' },
  transitive_intransitive: {
    icon: ArrowLeftRight,
    title: 'modePairs',
    subtitle: 'modePairsSub',
    group: 'inflection'
  },
  adjective: { icon: Palette, title: 'modeAdj', subtitle: 'modeAdjSub', group: 'inflection' },
  mixed: { icon: Dices, title: 'modeMixed', subtitle: 'modeMixedSub', group: 'inflection' },
  noun_copula: { icon: BookOpen, title: 'modeNounCopulaTitle', subtitle: 'modeNounCopulaSub', group: 'noun' },
  noun_particles: {
    icon: MapPin,
    title: 'modeNounParticlesTitle',
    subtitle: 'modeNounParticlesSub',
    group: 'noun'
  },
  noun_counters: {
    icon: Boxes,
    title: 'modeNounCountersTitle',
    subtitle: 'modeNounCountersSub',
    group: 'noun'
  },
  custom: { icon: SlidersHorizontal, title: 'modeCustom', subtitle: 'modeCustomSub', group: 'custom' }
};
