<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="kinds my-2 grid shrink-0 grid-cols-3 gap-2" role="group" :aria-label="t.wordType">
      <button v-for="option in customKinds" :key="option" type="button" class="m3-toggle"
        :aria-pressed="option === kind" @click="$emit('update:kind', option)">
        {{ t[kindTitles[option]] }}
      </button>
    </div>
    <div ref="picker" class="m3-scroll picker">
      <section v-for="side in sides" :key="side.id" class="m3-card" :aria-labelledby="`custom-${side.id}`">
        <div class="flex items-center justify-between gap-2">
          <div>
            <h2 :id="`custom-${side.id}`" class="text-base font-bold sm:text-lg">{{ side.title }}</h2>
            <p class="text-xs text-m3-on-surface-variant sm:text-sm">{{ side.description }}</p>
          </div>
          <button type="button" class="m3-btn m3-btn-sm m3-tonal shrink-0" :aria-describedby="`custom-${side.id}`" @click="toggleAll(side.id)">
            {{ isFull(side.id) ? t.clearAll : t.selectAll }}
          </button>
        </div>
        <div class="choices">
          <button v-for="form in choices[side.id]" :key="form" type="button" class="m3-toggle"
            :aria-pressed="chosen[side.id].includes(form)" @click="toggle(side.id, form)">
            <span><template v-for="(part, i) in labelParts(form)" :key="part">{{ i && part.startsWith('(') ? ' ' : '' }}<span class="inline-block">{{ part }}</span></template></span>
          </button>
        </div>
      </section>
    </div>
    <button type="button" class="m3-btn m3-filled my-2 shrink-0" :disabled="!count" :aria-busy="starting" @click="$emit('start')">
      <LoaderCircle v-if="starting" class="animate-spin" aria-hidden="true" />
      <Play v-else aria-hidden="true" />
      {{ count ? `${t.startPractice} · ${t.formsChosen.replace('{count}', String(count))}` : t[problem] }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { LoaderCircle, Play } from 'lucide-vue-next';
import { askableTargets, customChoices, customKinds, formLabel } from '../engine/gameEngine';
import { kindTitles } from '../practiceModes';
import type { CustomForms, CustomKind, Language } from '../types';

type Side = keyof CustomForms;

const props = defineProps<{
  kind: CustomKind;
  forms: Record<CustomKind, CustomForms>;
  language: Language;
  starting: boolean;
  t: Record<string, string>;
}>();
const emit = defineEmits<{
  (e: 'update:kind', kind: CustomKind): void;
  (e: 'update:forms', forms: Record<CustomKind, CustomForms>): void;
  (e: 'start'): void;
}>();

const picker = ref<HTMLElement>();
watch(() => props.kind, () => picker.value?.scrollTo({ top: 0, behavior: 'instant' }));

const sides = computed(() => [
  { id: 'from' as const, title: props.t.startForms, description: props.t.startFormsDesc },
  { id: 'to' as const, title: props.t.targetForms, description: props.t.targetFormsDesc }
]);
const choices = computed(() => customChoices(props.kind));
const chosen = computed(() => props.forms[props.kind]);
/** A label that needs two lines breaks before the parenthesis, and never right after the 〜 of an ending. */
const labelParts = (form: string) =>
  formLabel(`${props.kind}/${form}`, props.language).replace(/〜/g, '〜\u2060').split(/ ?(?=[(（])/);
const isFull = (side: Side) => choices.value[side].every((form) => chosen.value[side].includes(form));

const count = computed(() => askableTargets(props.kind, chosen.value).length);
const problem = computed(() => {
  if (!chosen.value.from.length) return 'chooseStartForm';
  return chosen.value.to.length ? 'chooseOtherForm' : 'chooseForms';
});

function update(side: Side, forms: string[]) {
  emit('update:forms', { ...props.forms, [props.kind]: { ...chosen.value, [side]: forms } });
}

function toggle(side: Side, form: string) {
  const forms = chosen.value[side];
  update(side, forms.includes(form) ? forms.filter((other) => other !== form) : [...forms, form]);
}

function toggleAll(side: Side) {
  update(side, isFull(side) ? [] : choices.value[side]);
}
</script>

<style scoped>
.picker { display: grid; gap: .75rem; align-content: start; padding-block: .25rem .5rem; }
@media (min-width: 768px) {
  .picker { grid-template-columns: 1fr 1fr; }
}
.kinds .m3-toggle { font-size: 1rem; }
.choices {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr));
  gap: .5rem;
  margin-top: .75rem;
}
.choices:lang(zh) { grid-template-columns: repeat(auto-fill, minmax(6.25rem, 1fr)); }
/* The Japanese names include the endings. */
.choices:lang(ja) { grid-template-columns: repeat(auto-fill, minmax(min(9rem, 50% - .25rem), 1fr)); }
.choices:lang(ja) .m3-toggle { padding-inline: .25rem; }
@media (max-width: 400px) {
  .choices:lang(ja) .m3-toggle { font-size: .75rem; }
}
.choices .m3-toggle { word-break: keep-all; overflow-wrap: anywhere; text-wrap: balance; }
</style>
