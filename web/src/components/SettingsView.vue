<template>
  <div class="settings">
    <div class="segments" role="group" :aria-label="t.settings">
      <button v-for="tab in tabs" :key="tab.key" :aria-pressed="active === tab.key" @click="active = tab.key">
        <component :is="tab.icon" :size="18" aria-hidden="true" />
        {{ t[tab.key] }}
      </button>
    </div>

    <div :key="active" class="panel m3-scroll">
      <div v-if="active === 'appearance'" class="layout appearance">
        <section>
          <h2>{{ t.themeMode }}</h2>
          <div class="choices" role="group" :aria-label="t.themeMode">
            <button v-for="mode in modes" :key="mode.id" class="choice mode m3-toggle"
              :aria-pressed="settings.theme === mode.id" @click="settings.theme = mode.id">
              <component :is="mode.icon" :size="22" aria-hidden="true" />
              {{ t[mode.label] }}
            </button>
          </div>
        </section>
        <section class="colors">
          <h2>{{ t.colorTheme }}</h2>
          <div class="choices" role="group" :aria-label="t.colorTheme">
            <button v-for="name in paletteNames" :key="name" class="choice color"
              :aria-pressed="settings.palette === name" @click="settings.palette = name">
              <span class="swatch" aria-hidden="true" :style="swatchStyle(name)">
                <span v-if="settings.palette === name" class="check"><Check :size="21" :stroke-width="3" /></span>
              </span>
              {{ t[name] }}
            </button>
          </div>
          <p>{{ t.appearanceHint }}</p>
        </section>
        <section>
          <h2>{{ t.language }}</h2>
          <div class="choices" role="group" :aria-label="t.language">
            <button v-for="(title, lang) in languages" :key="lang" class="choice m3-toggle"
              :lang="lang" :aria-pressed="settings.language === lang" @click="$emit('setLanguage', lang)">
              {{ title }}
            </button>
          </div>
        </section>
      </div>

      <div v-else-if="active === 'practice'" class="layout">
        <div class="stack">
          <section>
            <h2>{{ t.multiLevelPrompt }}</h2>
            <div class="choices" role="group" :aria-label="t.multiLevelPrompt">
              <button v-for="level in levels" :key="level" class="choice m3-toggle"
                :aria-pressed="settings.selectedLevels.includes(level)" @click="$emit('toggleLevel', level)">
                {{ level }}
              </button>
              <button class="choice m3-toggle" @click="$emit('selectAllLevels')">{{ t.selectAll }}</button>
            </div>
            <SettingSwitch v-model="settings.includeUngraded" :label="t.includeUngraded" :description="t.includeUngradedDesc" />
          </section>
          <section>
            <h2>{{ t.audio }}</h2>
            <SettingSwitch v-model="settings.soundEnabled" :label="t.soundEffects" :description="t.soundEffectsDesc" />
            <SettingSwitch :model-value="ttsAvailable && settings.ttsEnabled"
              :disabled="!ttsAvailable" :label="t.ttsVoice"
              :description="ttsAvailable ? t.ttsVoiceDesc : t.japaneseVoiceMissing"
              @update:model-value="settings.ttsEnabled = $event" />
          </section>
        </div>
        <div class="stack">
          <section>
            <h2>{{ t.referenceForm }}</h2>
            <div class="choices pair" role="group" :aria-label="t.referenceForm">
              <button v-for="form in (['dict','masu'] as const)" :key="form" class="choice m3-toggle"
                :aria-pressed="settings.referenceForm === form" @click="settings.referenceForm = form">
                {{ form === 'dict' ? t.referenceFormDict : t.referenceFormMasu }}
              </button>
            </div>
            <p>{{ t.referenceFormDesc }}</p>
          </section>
          <section>
            <h2>{{ t.ruleHintMode }}</h2>
            <div class="choices" role="group" :aria-label="t.ruleHintMode">
              <button v-for="(label, mode) in hints" :key="mode" class="choice m3-toggle"
                :aria-pressed="settings.ruleHintMode === mode" @click="settings.ruleHintMode = mode">
                {{ t[label] }}
              </button>
            </div>
            <SettingSwitch v-model="settings.allowDecoys" :label="t.allowDecoys" :description="t.allowDecoysDesc" />
            <SettingSwitch v-model="settings.autoAdvance" :label="t.autoAdvance" :description="t.autoAdvanceDesc" />
          </section>
        </div>
      </div>

      <div v-else class="layout">
        <section>
          <h2>{{ t.backupTitle }}</h2>
          <div class="choices pair">
            <button class="choice mode m3-toggle" @click="$emit('exportBackup')">
              <Download :size="22" />{{ t.exportBackup }}
            </button>
            <button class="choice mode m3-toggle" :disabled="importingBackup" @click="backupFile?.click()">
              <Upload :size="22" />{{ t.importBackup }}
            </button>
            <input ref="backupFile" type="file" accept=".json,application/json" hidden @change="$emit('importBackup', $event)" />
          </div>
          <p>{{ t.backupRestoreHint }}</p>
          <p v-if="backupStatus" role="status">{{ backupStatus }}</p>
        </section>
        <section>
          <div class="flex items-center justify-between">
            <h2>{{ t.about }}</h2>
            <span class="rounded-full bg-m3-primary-container px-3 py-1 text-xs text-m3-on-primary-container">{{ APP_VERSION }}</span>
          </div>
          <p>{{ t.aboutText }}</p>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { Check, Database, Download, GraduationCap, Monitor, Moon, Palette as PaletteIcon, Sun, Upload } from 'lucide-vue-next';
import { paletteNames, palettes, type Palette } from '../theme';
import type { UserProgress, JLPTLevel, Language } from '../types';
import SettingSwitch from './SettingSwitch.vue';
import { APP_VERSION } from '../version';

const props = defineProps<{
  progress: UserProgress;
  ttsAvailable: boolean;
  backupStatus: string;
  importingBackup: boolean;
  t: Record<string, string>;
}>();

const settings = computed(() => props.progress.settings);
const tabs = [
  { key: 'appearance', icon: PaletteIcon },
  { key: 'practice', icon: GraduationCap },
  { key: 'data', icon: Database }
] as const;
const active = ref<(typeof tabs)[number]['key']>('appearance');
const modes = [
  { id: 'light', label: 'themeLight', icon: Sun },
  { id: 'dark', label: 'themeDark', icon: Moon },
  { id: 'system', label: 'themeSystem', icon: Monitor }
] as const;
const languages = { en: 'English', ja: '日本語', zh: '简体中文' };
const levels = ['N5', 'N4', 'N3', 'N2', 'N1'] as const;
const hints = { always: 'ruleAlways', on_demand: 'ruleOnDemand', never: 'ruleNever' };
const backupFile = ref<HTMLInputElement | null>(null);
function swatchStyle(name: Palette) {
  const [main, accent, pale] = palettes[name];
  return { '--swatch': main, background: `conic-gradient(from -45deg, ${main} 50%, ${accent} 50% 75%, ${pale} 75%)` };
}

defineEmits<{
  (e: 'toggleLevel', lvl: JLPTLevel): void;
  (e: 'selectAllLevels'): void;
  (e: 'setLanguage', lang: Language): void;
  (e: 'exportBackup'): void;
  (e: 'importBackup', event: Event): void;
}>();
</script>

<style scoped>
.settings {
  display: flex;
  flex-direction: column;
  flex: 1;
  width: 100%;
  min-height: 0;
  padding-top: .5rem;
  gap: .75rem;
  --gap: .75rem;
}
h2 { font-size: 1.125rem; font-weight: 700; line-height: 1.35; }
p { font-size: .8125rem; line-height: 1.6; color: rgb(var(--m3-on-surface-variant)); }
/* Connected button group: the selected segment becomes fully round. */
.segments { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .125rem; }
.segments button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: .5rem;
  min-height: 3rem;
  border-radius: .5rem;
  font-size: .875rem;
  font-weight: 650;
  color: rgb(var(--m3-on-surface-variant));
  background: rgb(var(--m3-card));
  transition: border-radius .3s cubic-bezier(.2,.9,.3,1.3), background-color .2s;
}
.segments button:first-child { border-radius: 1.5rem .5rem .5rem 1.5rem; }
.segments button:last-child { border-radius: .5rem 1.5rem 1.5rem .5rem; }
.segments button[aria-pressed="true"] {
  border-radius: 1.5rem;
  background: rgb(var(--m3-primary));
  color: rgb(var(--m3-on-primary));
}
.panel { padding-bottom: 1.5rem; animation: reveal .21s ease-out; }
.layout, .stack, section { display: grid; gap: var(--gap); align-content: start; }
section { border-radius: 1.75rem; padding: 1.125rem; gap: .875rem; background: rgb(var(--m3-card)); }
.choices { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .5rem; }
.pair { grid-template-columns: repeat(2,minmax(0,1fr)); }
.choice { overflow-wrap: anywhere; }
.mode { flex-direction: column; gap: .5rem; min-height: 5rem; border-radius: 1.25rem; }
.appearance .choice {
  background: rgb(var(--m3-surface));
  transition: background-color .18s, border-radius .28s cubic-bezier(.2,.9,.3,1.3), transform .18s;
}
.appearance .choice[aria-pressed="true"] {
  color: rgb(var(--m3-on-primary-container));
  background: rgb(var(--m3-primary-container));
  box-shadow: inset 0 0 0 2px rgb(var(--m3-primary));
}
.appearance .choice:active { transform: scale(.96); }
.mode:disabled { opacity: .45; }
.color {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: .625rem;
  min-height: 7rem;
  border-radius: 1.25rem;
  font-size: .875rem;
  font-weight: 650;
  color: rgb(var(--m3-on-surface-variant));
}
.appearance :is(.mode,.color)[aria-pressed="true"] { border-radius: 1.6rem; }
.swatch, .check { display: grid; place-items: center; border-radius: 50%; }
.swatch { width: 3.5rem; aspect-ratio: 1; }
.check { width: 2rem; height: 2rem; background: var(--swatch); color: white; animation: pop .26s cubic-bezier(.2,.9,.35,1.45); }
@media (hover: hover) {
  .appearance .choice:not([aria-pressed="true"]):hover { background: rgb(var(--m3-surface-container-high)); }
}
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .swatch { transition: transform .35s cubic-bezier(.2,.85,.25,1.3); }
  .color:not([aria-pressed="true"]):hover .swatch { transform: rotate(12deg) scale(1.06); }
}
@keyframes pop { from { transform: scale(.5); opacity: 0; } }
@keyframes reveal { from { transform: translateY(.4rem); opacity: .4; } }
@media (max-width: 359px) {
  .segments button svg { display: none; }
  section { padding: .875rem; }
}
@media (min-width: 768px) {
  .settings { padding-top: 1rem; gap: 1rem; --gap: 1rem; }
  .layout { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .layout { align-items: start; }
  .appearance { grid-template-rows: auto 1fr; }
  .appearance .colors { grid-column: 2; grid-row: 1 / span 2; }
  .appearance section { align-content: center; height: 100%; }
  .appearance .m3-toggle { min-height: 5rem; }
}
</style>
