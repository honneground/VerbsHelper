<template>
  <div class="m3-scroll practice-menu">
    <div class="relative">
      <button type="button" :aria-expanded="isDropdownOpen" @click.stop="$emit('toggleLevelDropdown')" class="level-card">
        <GraduationCap class="w-6 h-6 shrink-0" aria-hidden="true" />
        <span class="flex-1 text-left text-base font-bold">{{ t.level }}</span>
        <span class="level-value">
          {{ levelLabel }}
          <ChevronDown class="w-4 h-4 shrink-0 transition-transform duration-200" :class="{ 'rotate-180': isDropdownOpen }" aria-hidden="true" />
        </span>
      </button>

      <Transition name="m3-dropdown">
        <div v-if="isDropdownOpen" @click.stop class="m3-menu top-[calc(100%+8px)] inset-x-0 z-40 p-3 origin-top">
          <div class="flex items-center justify-between pb-2 pl-1">
            <span class="text-sm font-semibold text-m3-on-surface-variant">{{ t.multiLevelPrompt }}</span>
            <button type="button" @click="$emit('selectAllLevels')" class="rounded-full px-3 py-1.5 text-sm font-bold text-m3-primary">
              {{ t.selectAll }}
            </button>
          </div>
          <div class="grid grid-cols-5 gap-1.5">
            <button v-for="lvl in (['N5', 'N4', 'N3', 'N2', 'N1'] as const)" :key="lvl" type="button"
              :aria-pressed="selectedLevels.includes(lvl)" @click="$emit('toggleLevel', lvl)" class="m3-toggle">
              {{ lvl }}
            </button>
          </div>
        </div>
      </Transition>
    </div>

    <section v-for="group in groups" :key="group.id">
      <div class="group-heading flex flex-wrap gap-x-2 items-center justify-between px-1">
        <h2 class="flex items-center gap-1.5 text-base sm:text-lg font-bold">
          <component :is="group.icon" class="w-5 h-5 text-m3-primary" aria-hidden="true" />
          {{ group.title }}
        </h2>
        <span class="text-xs sm:text-sm text-m3-on-surface-variant tabular-nums">{{ group.summary }}</span>
      </div>

      <div class="grid grid-cols-3 gap-2 sm:gap-3">
        <button v-for="([id, mode], index) in group.modes" :key="id" type="button"
          :aria-busy="pendingMode === id" :aria-disabled="!!pendingMode"
          :style="{ '--order': index + group.offset }" class="mode-card m3-tile" @click="$emit('startMode', id)">
          <span class="mode-icon" aria-hidden="true">
            <LoaderCircle v-if="pendingMode === id" class="spinner" />
            <component v-else :is="mode.icon" />
          </span>
          <span class="min-w-0">
            <span class="mode-title block font-bold leading-tight">{{ t[mode.title] }}</span>
            <span class="mode-example block text-m3-on-surface-variant mt-1 leading-snug">{{ t[mode.subtitle] }}</span>
          </span>
        </button>
      </div>

      <button v-if="group.id === 'inflection'" type="button" class="mode-card custom-card m3-tile" @click="$emit('openCustom')">
        <span class="mode-icon" aria-hidden="true"><SlidersHorizontal /></span>
        <span class="min-w-0 flex-1">
          <span class="mode-title block font-bold leading-tight">{{ t.modeCustom }}</span>
          <span class="mode-example block truncate text-m3-on-surface-variant mt-1 leading-snug">{{ customSummary }}</span>
        </span>
        <ChevronRight class="w-5 h-5 shrink-0 text-m3-on-surface-variant" aria-hidden="true" />
      </button>

      <p v-for="[id, mode] in unscopedModes(group.modes)" :key="id" class="flex items-start gap-1.5 mt-2 px-1 text-xs leading-relaxed text-m3-on-surface-variant">
        <Info aria-hidden="true" class="mt-0.5 w-4 h-4 shrink-0" />
        <span><b class="font-semibold">{{ t[mode.title] }}</b> · {{ t.levelsNotApplied }}</span>
      </p>
    </section>

    <div class="menu-actions grid grid-cols-2 gap-2 sm:gap-3">
      <button type="button" @click="$emit('startWrongReview')" :disabled="activeWrongCount === 0"
        :aria-busy="pendingMode === 'review'" :aria-disabled="!activeWrongCount || !!pendingMode" class="m3-btn m3-filled">
        <LoaderCircle v-if="pendingMode === 'review'" class="spinner" aria-hidden="true" />
        <PencilLine v-else aria-hidden="true" />
        <span>{{ t.mistakeReview }}</span>
        <span v-if="activeWrongCount > 0" class="rounded-full bg-m3-on-primary px-2 py-0.5 text-xs font-bold tabular-nums text-m3-primary">
          {{ activeWrongCount }}
        </span>
      </button>
      <button type="button" @click="$emit('openDashboard')" class="m3-btn" :class="activeWrongCount ? 'm3-tonal' : 'm3-filled'">
        <BarChart2 aria-hidden="true" />
        <span>{{ t.dashboard }}</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { BarChart2, ChevronDown, ChevronRight, GraduationCap, Info, Layers, LoaderCircle, PencilLine, SlidersHorizontal, Sparkles } from 'lucide-vue-next';
import { PRACTICE_MODES } from '../practiceModes';
import { PracticeModeId, JLPTLevel } from '../types';

const props = defineProps<{
  pendingMode: PracticeModeId | 'review' | null;
  activeWrongCount: number;
  levelLabel: string;
  selectedLevels: JLPTLevel[];
  matchedVocabCounts: { verbs: number; adjs: number };
  customSummary: string;
  modeScopes: Record<Exclude<PracticeModeId, 'custom'>, { size: number; levelsApply: boolean }>;
  isDropdownOpen: boolean;
  t: Record<string, string>;
}>();

const groups = computed(() => {
  const { t, matchedVocabCounts, modeScopes } = props;
  const modes = Object.entries(PRACTICE_MODES) as [
    Exclude<PracticeModeId, 'custom'>, (typeof PRACTICE_MODES)[PracticeModeId]
  ][];
  const inflections = modes.filter(([, mode]) => mode.group === 'inflection');
  const nouns = modes.filter(([, mode]) => mode.group === 'noun');
  return [
    {
      id: 'inflection',
      icon: Sparkles,
      offset: 0,
      title: t.categoryVerbs,
      summary: `${matchedVocabCounts.verbs} ${t.verbs} · ${matchedVocabCounts.adjs} ${t.adjectives}`,
      modes: inflections
    },
    {
      id: 'noun',
      icon: Layers,
      offset: inflections.length,
      title: t.categoryNouns,
      summary: `${nouns.reduce((sum, [id]) => sum + modeScopes[id].size, 0)} ${t.questions}`,
      modes: nouns
    }
  ];
});

/** Modes that the chosen levels cannot narrow, so the learner knows what they will ask instead. */
const unscopedModes = (modes: (typeof groups.value)[number]['modes']) =>
  modes.filter(([id]) => props.modeScopes[id].size && !props.modeScopes[id].levelsApply);

defineEmits<{
  (e: 'startMode', mode: PracticeModeId): void;
  (e: 'startWrongReview'): void;
  (e: 'openCustom'): void;
  (e: 'openDashboard'): void;
  (e: 'toggleLevel', lvl: JLPTLevel): void;
  (e: 'selectAllLevels'): void;
  (e: 'toggleLevelDropdown'): void;
}>();
</script>

<style scoped>
.practice-menu {
  --spring: cubic-bezier(.2,.85,.25,1.25);
  --spacing: clamp(1rem, 2.7dvh, 1.75rem);
  padding-block: .5rem .875rem;
}
.practice-menu > * + * { margin-top: var(--spacing); }
.group-heading { margin-bottom: .625rem; }
.level-card, .level-value {
  display: flex;
  align-items: center;
  gap: .5rem;
  border-radius: 2rem;
  font-weight: 700;
  transition: border-radius .32s var(--spring), background-color .18s;
}
.level-card {
  width: 100%;
  min-height: 3.625rem;
  padding: .5rem .75rem .5rem 1.125rem;
  color: rgb(var(--m3-on-primary-container));
  background: rgb(var(--m3-card));
}
.level-value {
  padding: .45rem .875rem;
  font-size: .875rem;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--m3-on-primary));
  background: rgb(var(--m3-primary));
}
.level-card:is(:active, [aria-expanded="true"]) { border-radius: 1.125rem; }
.level-card[aria-expanded="true"] .level-value { border-radius: .75rem; }

.mode-card {
  --tilt: -6deg;
  --tone: var(--m3-primary-container);
  --ink: var(--m3-on-primary-container);
  --accent: var(--m3-primary);
  --on-accent: var(--m3-on-primary);
  gap: .8rem;
  padding: .875rem .75rem;
  min-width: 0;
  text-align: left;
  text-wrap: balance;
  word-break: keep-all;
  overflow-wrap: anywhere;
  box-shadow: 0 1px 3px rgb(0 0 0 / .08);
  transition: transform .32s var(--spring), box-shadow .2s;
}
.mode-card:nth-child(3n + 2) {
  --tone: var(--m3-secondary-container);
  --ink: var(--m3-on-secondary-container);
  --accent: var(--m3-secondary);
  --on-accent: var(--m3-on-secondary);
}
.mode-card:nth-child(3n) {
  --tone: var(--m3-tertiary-container);
  --ink: var(--m3-on-tertiary-container);
  --accent: var(--m3-tertiary);
  --on-accent: var(--m3-on-tertiary);
}
.mode-title { font-size: .875rem; }
.mode-example { font-size: .75rem; }
.mode-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 3rem;
  height: 2.625rem;
  border-radius: 50% 14%;
  background: rgb(var(--tone));
  color: rgb(var(--ink));
  transition: border-radius .36s var(--spring), transform .34s var(--spring), background-color .18s, color .18s;
}
.mode-icon svg { width: 1.45rem; height: 1.45rem; }
@media (prefers-reduced-motion: no-preference) {
  .mode-icon { animation: unfurl .38s var(--spring) calc(22ms * var(--order)) backwards; }
  .spinner { animation: spin .8s linear infinite; }
  @keyframes unfurl {
    from { scale: .72; rotate: var(--tilt); border-radius: 50%; }
  }
  @keyframes spin { to { transform: rotate(1turn); } }
}
@media (hover: hover) and (pointer: fine) {
  .mode-card:hover {
    box-shadow: 0 4px 12px rgb(0 0 0 / .12);
    transform: translateY(-2px);
  }
  .mode-card:hover .mode-icon {
    transform: rotate(var(--tilt)) scale(1.09);
    border-radius: 44% 22%;
    background: rgb(var(--accent));
    color: rgb(var(--on-accent));
  }
  .level-card:hover .level-value { border-radius: .85rem; }
}
.mode-card:is(:focus-visible, :active, [aria-busy="true"]) .mode-icon {
  border-radius: 44% 22%;
  background: rgb(var(--accent));
  color: rgb(var(--on-accent));
}
.mode-card:active, .mode-card[aria-busy="true"] {
  transform: scale(.97);
  transition-duration: .1s;
}
.mode-card:active .mode-icon { transform: rotate(var(--tilt)) scale(.92); transition-duration: .1s; }
.menu-actions .m3-btn { padding-inline: .625rem; }

.custom-card.custom-card {
  flex-direction: row;
  align-items: center;
  width: 100%;
  min-height: 0;
  margin-top: .5rem;
  padding-block: .5rem;
}
.custom-card .mode-icon.mode-icon { width: 2.5rem; height: 2.25rem; }
.custom-card .mode-icon.mode-icon svg { width: 1.25rem; height: 1.25rem; }
@media (min-width: 640px) { .custom-card.custom-card { margin-top: .75rem; } }
@media (max-height: 760px) {
  .custom-card.custom-card { padding-block: .25rem; }
  .custom-card .mode-icon.mode-icon { height: 2rem; }
  .custom-card .mode-example { margin-top: 0; }
}

@media (max-width: 389px) {
  .mode-card { padding: .75rem .55rem; gap: .625rem; }
  .mode-title { font-size: .8125rem; }
  .mode-icon { width: 2.75rem; height: 2.375rem; }
  .menu-actions .m3-btn { font-size: .875rem; gap: .375rem; }
}
@media (max-width: 359px), (max-height: 760px) {
  .practice-menu { --spacing: .625rem; }
  .level-card { min-height: 3rem; padding: .375rem .5rem .375rem .875rem; }
  .group-heading { margin-bottom: .4rem; }
  .group-heading h2 { font-size: .875rem; }
  .mode-card { border-radius: 1rem; padding: .5rem; gap: .4375rem; }
  .mode-example { font-size: .6875rem; }
  .mode-icon { width: 2.375rem; height: 1.9375rem; }
  .mode-icon svg { width: 1.25rem; height: 1.25rem; }
}
@media (max-width: 639px) and (max-height: 600px) {
  .practice-menu { --spacing: .375rem; padding-block: .125rem 0; }
  .group-heading { margin-bottom: .125rem; }
  .level-card { min-height: 2.75rem; }
  .mode-card { padding: .375rem .4375rem; gap: .25rem; }
  .custom-card.custom-card { margin-top: .375rem; }
  .mode-icon { width: 2.125rem; height: 1.75rem; }
  .custom-card .mode-example { display: none; }
  .menu-actions .m3-btn { height: auto; min-height: 2.5rem; }
}
@media (max-width: 359px) {
  .mode-title { font-size: .75rem; }
  .mode-example:is(:lang(zh), :lang(ja)) { word-spacing: -.18em; }
}
@media (min-width: 640px) {
  .mode-title { font-size: 1rem; }
  .mode-example { font-size: .875rem; }
  .mode-card { padding: 1rem; }
}
@media (min-width: 768px) {
  .mode-card {
    border-radius: 1.5rem;
    flex-direction: row;
    align-items: center;
    min-height: clamp(5.75rem, 12.25dvh, 8.25rem);
    gap: .875rem;
    padding: 1rem 1.125rem;
  }
  .mode-icon { width: 3.5rem; height: 3.25rem; }
  .mode-icon svg { width: 1.625rem; height: 1.625rem; }
}
@media (min-width: 1024px) {
  .mode-card { gap: 1.125rem; padding: 1.25rem; }
  .mode-title { font-size: 1.125rem; }
  .mode-icon { width: 4rem; height: 3.625rem; }
  .mode-icon svg { width: 1.875rem; height: 1.875rem; }
}
/* Laptops */
@media (min-width: 768px) and (max-height: 760px) {
  .practice-menu { --spacing: .875rem; }
  .mode-card { min-height: 5rem; padding-block: .75rem; }
  .mode-icon { width: 3.25rem; height: 3rem; }
}
@media (prefers-reduced-motion: reduce) {
  .mode-card, .mode-card .mode-icon { transform: none !important; }
}
</style>
