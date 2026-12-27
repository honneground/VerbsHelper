<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="m3-scroll picker">
      <section v-for="group in groups" :key="group.kind" class="m3-card" :aria-labelledby="`custom-${group.kind}`">
        <div class="flex items-center justify-between gap-2">
          <h2 :id="`custom-${group.kind}`" class="text-base font-bold sm:text-lg">{{ group.title }}</h2>
          <button type="button" class="m3-btn m3-btn-sm m3-tonal" :aria-describedby="`custom-${group.kind}`" @click="toggleGroup(group.keys)">
            {{ isFull(group.keys) ? t.clearAll : t.selectAll }}
          </button>
        </div>
        <div class="choices">
          <button v-for="key in group.keys" :key="key" type="button" class="m3-toggle"
            :aria-pressed="modelValue.includes(key)" @click="toggle(key)">
            <span><template v-for="(part, i) in labelParts(key)" :key="part">{{ i && part.startsWith('(') ? ' ' : '' }}<span class="inline-block">{{ part }}</span></template></span>
          </button>
        </div>
      </section>
    </div>
    <button type="button" class="m3-btn m3-filled my-2 shrink-0" :disabled="!count" :aria-busy="starting" @click="$emit('start')">
      <LoaderCircle v-if="starting" class="animate-spin" aria-hidden="true" />
      <Play v-else aria-hidden="true" />
      {{ count ? `${t.startPractice} · ${t.formsChosen.replace('{count}', String(count))}` : t.chooseForms }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { LoaderCircle, Play } from 'lucide-vue-next';
import { customChoices, formLabel } from '../engine/gameEngine';
import type { Language } from '../types';

const props = defineProps<{
  modelValue: string[];
  language: Language;
  starting: boolean;
  t: Record<string, string>;
}>();
const emit = defineEmits<{
  (e: 'update:modelValue', forms: string[]): void;
  (e: 'start'): void;
}>();

const keysOf = (kind: string) => customChoices.filter((choice) => choice.kind === kind).map(({ key }) => key);
const groups = computed(() => [
  { kind: 'verb', title: props.t.customVerbs, keys: keysOf('verb') },
  { kind: 'adjective', title: props.t.modeAdj, keys: keysOf('adjective') },
  { kind: 'noun_copula', title: props.t.modeNounCopulaTitle, keys: keysOf('noun_copula') }
]);
/** A label that needs two lines breaks before the parenthesis. */
const labelParts = (key: string) => formLabel(key, props.language).split(/ ?(?=[(（])/);
const count = computed(() => customChoices.filter(({ key }) => props.modelValue.includes(key)).length);
const isFull = (keys: string[]) => keys.every((key) => props.modelValue.includes(key));

function toggle(key: string) {
  const chosen = props.modelValue.includes(key);
  emit('update:modelValue', chosen ? props.modelValue.filter((form) => form !== key) : [...props.modelValue, key]);
}

function toggleGroup(keys: string[]) {
  const others = props.modelValue.filter((form) => !keys.includes(form));
  emit('update:modelValue', isFull(keys) ? others : [...others, ...keys]);
}
</script>

<style scoped>
.picker { display: grid; gap: .75rem; align-content: start; padding-block: .5rem; }
.choices {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(max(7.5rem, 18%), 1fr));
  gap: .5rem;
  margin-top: .75rem;
}
.choices:is(:lang(zh), :lang(ja)) { grid-template-columns: repeat(auto-fill, minmax(6.25rem, 1fr)); }
.m3-toggle { word-break: keep-all; overflow-wrap: anywhere; text-wrap: balance; }
</style>
