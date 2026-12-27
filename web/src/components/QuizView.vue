<template>
  <!-- One layout for all widths: a single column on phones, word and options side by side from md up. -->
  <div ref="scroller" class="m3-scroll flex flex-col py-1 overflow-x-hidden" :class="[tightness, { answered: hasAnswered }]">
    <div class="quiz-layout grow shrink-0 flex flex-col md:grid md:grid-cols-12 md:gap-8 lg:gap-12 xl:gap-16 md:items-stretch md:content-start lg:content-center md:py-2 lg:pb-[6vh]">
      <div class="question-stack grow shrink-0 md:col-span-5 flex flex-col md:gap-3 lg:gap-5">
        <QuizWordCard
          class="grow md:flex-1"
          :question="currentQuestion"
          :current-word-mastery-tag="currentWordMasteryTag"
          :should-show-furigana="shouldShowFurigana"
          :language="settings.language"
          :tts-enabled="settings.ttsEnabled"
          :t="t"
          @speak-word="$emit('speakWord')"
        />

        <QuizHintCard
          :question="currentQuestion"
          :has-answered="hasAnswered"
          :has-rule-explanation="hasRuleExplanation"
          :is-rule-blurred="isRuleBlurred"
          :is-pos-blurred="isPosBlurred"
          :t="t"
          @open-hint-from-card="$emit('openHintFromCard')"
        />
      </div>

      <div class="grow shrink-0 md:col-span-7 flex flex-col md:justify-between md:gap-4 lg:gap-7">
        <div class="quiz-space md:hidden flex-1"></div>

        <div ref="answers" role="group" aria-labelledby="quiz-prompt" class="answer-grid grid md:gap-2.5 lg:gap-4 shrink-0" :class="optionsGridClass">
          <h2 id="quiz-prompt" class="col-span-full md:mb-4 text-center text-sm min-[360px]:text-base sm:text-lg lg:text-xl font-semibold">
            <span class="prompt-icon" aria-hidden="true">
              <ArrowLeftRight v-if="currentQuestion.type === 'pair'" />
              <ListChecks v-else />
            </span>
            <span class="target">{{ promptParts[0] }}<strong class="text-m3-primary" v-html="formatBalancedLabel(currentQuestion.promptFormLabel)"></strong>{{ promptParts[1] }}</span>
          </h2>
          <button
            v-for="(opt, optIdx) in currentQuestion.options"
            :key="optIdx"
            type="button"
            @click="hasAnswered ? settings.ttsEnabled && $emit('speakOption', opt) : $emit('selectAnswer', opt)"
            class="m3-option md:min-h-[4rem] lg:min-h-[4.5rem] group"
            :class="getOptionClass(opt)"
            :aria-keyshortcuts="String(optIdx + 1)"
            :aria-label="hasAnswered && settings.ttsEnabled ? `${t.speakOption} ${opt}${currentQuestion.decoys.includes(opt) ? ` (${t.notRealForm})` : ''}` : undefined"
            :aria-disabled="hasAnswered && !settings.ttsEnabled"
            :title="hasAnswered && settings.ttsEnabled ? t.speakOption : undefined"
          >
            <span v-if="hasAnswered && settings.ttsEnabled" class="hidden min-[360px]:block w-4 h-4 shrink-0"></span>
            <span
              lang="ja"
              class="flex-1 text-center min-w-0 md:px-1 leading-tight"
              :class="opt.length >= 8 ? 'text-sm sm:text-base lg:text-lg' : 'text-base sm:text-lg lg:text-xl'"
              style="text-wrap: balance;"
              v-html="formatBalancedOption(opt)"
            ></span>
            <span v-if="hasAnswered && currentQuestion.decoys.includes(opt)" class="sr-only">{{ t.notRealForm }}</span>
            <Volume2
              aria-hidden="true"
              v-if="hasAnswered && settings.ttsEnabled"
              class="w-4 h-4 shrink-0 opacity-80"
            />
          </button>
        </div>

        <div class="quiz-space md:hidden flex-1"></div>

        <QuizControls
          class="quiz-actions"
          :has-answered="hasAnswered"
          :is-current-correct="isCurrentCorrect"
          :is-current-skipped="isCurrentSkipped"
          :show-rule-on-demand="showRuleOnDemand"
          :has-maskable-hint="hasMaskableHint"
          :t="t"
          @toggle-hint-mask="$emit('toggleHintMask')"
          @skip-question="$emit('skipQuestion')"
          @next-question="$emit('nextQuestion')"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { ArrowLeftRight, ListChecks, Volume2 } from 'lucide-vue-next';
import { Question, UserSettings } from '../types';
import QuizWordCard from './QuizWordCard.vue';
import QuizHintCard from './QuizHintCard.vue';
import QuizControls from './QuizControls.vue';

const props = defineProps<{
  currentQuestion: Question;
  hasAnswered: boolean;
  selectedAnswer: string | null;
  isCurrentCorrect: boolean;
  isCurrentSkipped: boolean;
  showRuleOnDemand: boolean;
  currentWordMasteryTag: string;
  shouldShowFurigana: boolean;
  hasRuleExplanation: boolean;
  hasMaskableHint: boolean;
  isRuleBlurred: boolean;
  isPosBlurred: boolean;
  formatBalancedLabel: (label?: string) => string;
  formatBalancedOption: (opt?: string) => string;
  getOptionClass: (opt: string) => string;
  settings: UserSettings;
  t: any;
}>();

defineEmits<{
  (e: 'selectAnswer', opt: string): void;
  (e: 'skipQuestion'): void;
  (e: 'nextQuestion'): void;
  (e: 'toggleHintMask'): void;
  (e: 'openHintFromCard'): void;
  (e: 'speakWord'): void;
  (e: 'speakOption', opt: string): void;
}>();

const scroller = ref<HTMLElement>();
const answers = ref<HTMLElement>();

// The explanation can push the options under the buttons, so bring them all back into view.
watch(
  () => props.hasAnswered,
  async (answered) => {
    if (!answered) return;
    await nextTick();
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    // The last row: the whole group plus its margin can be taller than a phone held sideways.
    answers.value?.lastElementChild?.scrollIntoView({ block: 'nearest', behavior: still ? 'instant' : 'smooth' });
  }
);

/** Classes that shrink a question too tall for the screen, the least noticeable savings first. */
const TIGHT = ['', 'tight-1', 'tight-1 tight-2', 'tight-1 tight-2 tight-3', 'tight-1 tight-2 tight-3 tight-4'];
const tightness = ref('');
let fitting = 0;

async function fit() {
  const run = ++fitting;
  for (const level of TIGHT) {
    tightness.value = level;
    await nextTick();
    const el = scroller.value;
    if (run !== fitting || !el || el.scrollHeight <= el.clientHeight) return;
  }
}

watch(
  () => props.currentQuestion,
  () => {
    scroller.value?.scrollTo({ top: 0, behavior: 'instant' });
    void fit();
  }
);

// Also runs once at the start. After an answer the layout stays put under the finger.
const resized = new ResizeObserver(() => {
  if (!props.hasAnswered) void fit();
});
onMounted(() => scroller.value && resized.observe(scroller.value));
onBeforeUnmount(() => resized.disconnect());

const promptParts = computed(() => {
  const type = props.currentQuestion.type;
  // Particle labels already contain the instruction.
  if (type === 'noun_particle') return ['', ''];
  return (type === 'pair' ? props.t.choosePair : props.t.chooseForm).split('{target}');
});

const optionsGridClass = computed(() => {
  const count = props.currentQuestion.options.length;
  if (count <= 2) return 'grid-cols-2';
  if (count === 3) {
    const short = props.currentQuestion.options.every((opt) => opt.length <= 2);
    return short ? 'grid-cols-3' : 'grid-cols-1 sm:grid-cols-3';
  }
  return 'grid-cols-2';
});
</script>

<style scoped>
@media (max-width: 767px) {
  .quiz-layout {
    --card-gap: clamp(.5rem, 2dvh - .25rem, .875rem);
    --prompt-gap: clamp(1.125rem, 4dvh - .25rem, 2rem);
  }
  .question-stack, .answer-grid { gap: var(--card-gap); }
  .quiz-space { min-height: clamp(.75rem, 10dvh - 3.5rem, 2rem); }
  #quiz-prompt { margin-bottom: calc(var(--prompt-gap) - var(--card-gap)); }
  .m3-option { min-height: clamp(2.75rem, 7.4dvh, 4rem); }
}
/* Phones held sideways */
@media (min-width: 768px) and (max-height: 500px) {
  .m3-option { min-height: 2.75rem; }
  #quiz-prompt { margin-bottom: .5rem; }
}
/* Stop above the buttons when the last option is scrolled into view. */
.m3-option { scroll-margin-bottom: 4.5rem; }
@media (min-width: 560px) and (max-width: 767px) and (max-height: 500px) {
  .quiz-layout { display: grid; grid-template-columns: 5fr 7fr; gap: 1rem; }
  .quiz-layout > div { justify-content: space-between; }
  .quiz-space { display: none; }
  .quiz-actions { margin-top: 0; }
}
/* A question too long for the screen scrolls under the buttons. */
.quiz-actions {
  position: sticky;
  bottom: 0;
  z-index: 1;
  margin-top: -.5rem;
  padding-top: .5rem;
  background: rgb(var(--m3-surface));
}
/* Tight 1: less empty space. 2: one-line hint, no second gloss. 3 and 4: fewer meanings until answered. */
.tight-1 {
  .quiz-layout { --card-gap: .375rem; }
  .quiz-space { min-height: .5rem; }
  .quiz-actions :deep(.m3-btn) { height: 2.75rem; }
  :deep(.word-card) { gap: .125rem; padding: .5rem .75rem .625rem; }
  :deep(.word-bar) { min-height: 2rem; }
  :deep(.word-bar .m3-icon-btn) { width: 2rem; height: 2rem; }
  :deep(.hint-card) { padding-block: .375rem; }
}
.tight-2 {
  .m3-option { min-height: 2.5rem; padding-block: .25rem; }
  :deep(.supplement) { display: none; }
}
.tight-2:not(.answered) {
  :deep(:is(.hint-label, .hint-rule)) { display: inline; }
  :deep(.hint-label:not(:last-child))::after { content: ' · '; }
}
.tight-3:not(.answered) :deep(.gloss) {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.tight-4 .quiz-layout { --card-gap: .25rem; --prompt-gap: 1rem; }
.tight-4:not(.answered) :deep(.gloss) { -webkit-line-clamp: 1; }
/* A made-up form, crossed out once the question is answered. */
.is-decoy [lang='ja'] { text-decoration: line-through 2px; }
#quiz-prompt { line-height: 1.5; word-break: keep-all; overflow-wrap: anywhere; text-wrap: balance; }
/* Inline, so the icon stays beside the text when a long prompt wraps. */
.prompt-icon {
  display: inline-grid;
  place-items: center;
  vertical-align: middle;
  margin-right: .625em;
  width: 2.35em;
  height: 2em;
  border-radius: 50% 14%;
  background: rgb(var(--m3-primary));
  color: rgb(var(--m3-on-primary));
}
.prompt-icon svg { width: 1.2em; height: 1.2em; }
.target { vertical-align: middle; }
</style>
