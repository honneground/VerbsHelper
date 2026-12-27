<template>
  <div class="shrink-0 grid grid-cols-2 gap-[var(--card-gap)] md:gap-3 lg:gap-4 pb-2 [@media(max-height:600px)]:pb-0 md:pb-0">
    <div v-if="hasAnswered && !isCurrentSkipped" class="m3-btn" :class="isCurrentCorrect ? 'm3-success' : 'm3-error'">
      <Check v-if="isCurrentCorrect" :stroke-width="2.5" aria-hidden="true" />
      <X v-else :stroke-width="2.5" aria-hidden="true" />
      <span>{{ isCurrentCorrect ? t.correct : t.incorrect }}</span>
    </div>
    <button v-else type="button" @click="$emit('toggleHintMask')" :disabled="hasAnswered || !hasMaskableHint" class="m3-btn m3-tonal">
      <Lightbulb aria-hidden="true" />
      <span>{{ showRuleOnDemand && !hasAnswered ? t.hideRule : t.hint }}</span>
    </button>

    <button v-if="!hasAnswered" type="button" @click="$emit('skipQuestion')" class="m3-btn m3-tonal">
      <FastForward aria-hidden="true" />
      <span>{{ t.skip }}</span>
    </button>
    <button v-else type="button" @click="$emit('nextQuestion')" class="m3-btn m3-filled">
      <span>{{ t.next }}</span>
      <ArrowRight aria-hidden="true" />
    </button>
  </div>
</template>

<script setup lang="ts">
import { ArrowRight, Check, FastForward, Lightbulb, X } from 'lucide-vue-next';

defineProps<{
  hasAnswered: boolean;
  isCurrentCorrect: boolean;
  isCurrentSkipped: boolean;
  showRuleOnDemand: boolean;
  hasMaskableHint: boolean;
  t: any;
}>();

defineEmits<{
  (e: 'toggleHintMask'): void;
  (e: 'skipQuestion'): void;
  (e: 'nextQuestion'): void;
}>();
</script>
