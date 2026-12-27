<template>
  <div @click="onClick" class="word-card m3-card flex flex-col shrink-0 lg:p-6" :class="{ 'cursor-pointer': ttsEnabled }">
    <div class="word-bar flex items-center justify-between gap-2 min-h-[2.5rem]">
      <div class="flex flex-wrap items-center gap-2 text-sm text-m3-on-surface-variant">
        <span class="m3-chip">{{ question.level === 'ungraded' ? t.ungradedLevel : question.level }}</span>
        <span v-if="question.startFormLabel && (question.meta.startKey || question.reviewRecordKey)" class="m3-chip">
          {{ question.startFormLabel }}
        </span>
        <span v-if="currentWordMasteryTag" class="tabular-nums">{{ currentWordMasteryTag }}</span>
      </div>
      <button v-if="ttsEnabled" type="button" @click.stop="onClick" class="m3-icon-btn"
        :aria-label="t.speakWord + ' ' + question.lemma" :title="t.speakWord">
        <Volume2 aria-hidden="true" />
      </button>
    </div>

    <div class="flex-1 flex flex-col items-center justify-center text-center md:pb-2 lg:py-6">
      <div lang="ja" class="font-bold text-m3-on-surface select-text leading-tight" :class="lemmaSize">
        <template v-if="shouldShowFurigana"><ruby>{{ furigana.base }}<rt>{{ furigana.reading }}</rt></ruby>{{ furigana.ending }}</template>
        <span v-else>{{ question.lemma }}</span>
      </div>
      <div v-if="question.behavior.showCategorySubtitle && question.reading" class="mt-1 text-sm text-m3-on-surface-variant">
        {{ question.reading }}
      </div>
    </div>

    <!-- Japanese mode shows meaning_ja only and never falls back to another language. -->
    <div v-if="hasVisibleGloss" class="gloss text-center text-sm lg:text-base leading-snug text-m3-on-surface">
      <span class="sr-only">{{ t.meaning }}: </span>
      <template v-if="language === 'zh'">
        <p class="senses font-semibold">{{ question.meaning_zh || question.meaning_en }}</p>
        <p v-if="question.meaning_zh && question.meaning_en" class="supplement mt-1 text-xs lg:text-sm text-m3-on-surface-variant">{{ question.meaning_en }}</p>
      </template>
      <p v-else-if="language === 'ja'" lang="ja" class="font-semibold">{{ question.meaning_ja }}</p>
      <p v-else class="font-semibold">{{ question.meaning_en }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { Volume2 } from 'lucide-vue-next';
import { Language, Question } from '../types';

const props = defineProps<{
  question: Question;
  currentWordMasteryTag: string;
  shouldShowFurigana: boolean;
  language: Language;
  ttsEnabled: boolean;
  t: any;
}>();

const emit = defineEmits<{
  (e: 'speakWord'): void;
}>();

// Particle questions show a whole sentence here, so the size follows the length.
const lemmaSize = computed(() => {
  const { length } = props.question.lemma;
  if (length > 20) return 'text-lg sm:text-xl lg:text-2xl';
  return length > 8 ? 'text-2xl sm:text-3xl lg:text-4xl' : 'text-4xl [@media(max-height:600px)]:text-3xl lg:text-6xl';
});

/** The reading goes above the stem only, without the kana that the word already ends in. */
const furigana = computed(() => {
  const { lemma, reading } = props.question;
  let stem = 1;
  while (stem < lemma.length && !reading.endsWith(lemma.slice(stem))) stem++;
  const ending = lemma.slice(stem);
  return { base: lemma.slice(0, stem), reading: reading.slice(0, reading.length - ending.length), ending };
});

const hasVisibleGloss = computed(() => {
  if (props.language === 'ja') return !!props.question.meaning_ja;
  if (props.language === 'zh') return !!props.question.meaning_zh || !!props.question.meaning_en;
  return !!props.question.meaning_en;
});

function onClick() {
  if (props.ttsEnabled) emit('speakWord');
}
</script>

<style scoped>
@media (max-width: 767px) {
  .word-card { gap: clamp(.25rem, 3dvh - .875rem, .875rem); }
}
@media (max-height: 700px) and (max-width: 767px) {
  .word-card { padding: .5rem .75rem .75rem; }
  /* The English gloss only supplements the Chinese one. */
  .supplement { display: -webkit-box; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 1; }
}
.gloss { text-wrap: balance; }
/* Break between the listed senses, not inside a word. */
.senses { word-break: keep-all; overflow-wrap: anywhere; }
</style>
