<template>
  <div
    @click="$emit('openHintFromCard')"
    @keydown.enter.stop.prevent="$emit('openHintFromCard')"
    @keydown.space.stop.prevent="$emit('openHintFromCard')"
    role="button"
    tabindex="0"
    class="hint-card rounded-[1.25rem] bg-m3-secondary-container px-4 py-3 [@media(max-height:700px)]:py-2 lg:py-4 text-center text-m3-on-secondary-container shrink-0 cursor-pointer select-none"
  >
    <div v-if="question.classLabel" :aria-hidden="isPosBlurred" class="hint-label text-sm lg:text-base font-bold leading-snug" :class="{ 'mask-blur': isPosBlurred }">
      {{ question.classLabel }}
    </div>

    <div v-if="hasRuleExplanation"
      class="hint-rule mt-1 text-sm lg:text-base leading-relaxed [@media(max-height:700px)]:leading-snug break-words whitespace-pre-line"
      :aria-hidden="isRuleBlurred"
      :class="{ 'mask-blur': isRuleBlurred, 'max-h-28 overflow-y-auto': hasAnswered && question.type === 'noun_particle' }"
    ><Lightbulb v-if="question.behavior.showRuleBulbIcon" class="mr-1 inline w-4 h-4 align-[-0.15em]" aria-hidden="true" />{{ hasAnswered ? question.ruleExplanation : question.hint }}</div>

    <!-- Answer reading, shown after answering to prevent spoiling -->
    <div v-if="showAnswerReading" class="mt-1.5 text-base font-semibold">
      <ruby lang="ja">{{ question.correctAnswer }}<rt>{{ question.targetReading }}</rt></ruby>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { Lightbulb } from 'lucide-vue-next';
import { Question } from '../types';

const props = defineProps<{
  question: Question;
  hasAnswered: boolean;
  hasRuleExplanation: boolean;
  isRuleBlurred: boolean;
  isPosBlurred: boolean;
  t: any;
}>();

// Verb pair explanations already spell out both readings.
const showAnswerReading = computed(() => {
  const { targetReading, correctAnswer, ruleExplanation } = props.question;
  if (!props.hasAnswered || !targetReading || targetReading === correctAnswer) return false;
  return props.isRuleBlurred || !props.hasRuleExplanation || !ruleExplanation?.includes(targetReading);
});

defineEmits<{
  (e: 'openHintFromCard'): void;
}>();
</script>
