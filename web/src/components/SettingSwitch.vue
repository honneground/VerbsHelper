<template>
  <button type="button" role="switch" :aria-label="label" :aria-checked="modelValue" :disabled="disabled"
    :aria-describedby="descriptionId" @click="$emit('update:modelValue', !modelValue)">
    <span class="text-left">
      <span class="block text-sm font-semibold">{{ label }}</span>
      <span :id="descriptionId" class="mt-1 block text-xs leading-relaxed text-m3-on-surface-variant">{{ description }}</span>
    </span>
    <span class="track" aria-hidden="true"><span class="thumb"><Check v-if="modelValue" :size="16" :stroke-width="3" /></span></span>
  </button>
</template>

<script setup lang="ts">
import { useId } from 'vue';
import { Check } from 'lucide-vue-next';
defineProps<{ label: string; description: string; modelValue: boolean; disabled?: boolean }>();
defineEmits<{ (e: 'update:modelValue', value: boolean): void }>();
const descriptionId = useId();
</script>

<style scoped>
button[role="switch"] {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  width: 100%;
  color: rgb(var(--m3-on-surface));
  font-weight: 400;
}
button + button { border-top: 1px solid rgb(var(--m3-outline-variant) / .6); padding-top: 1rem; }
.track {
  display: flex;
  align-items: center;
  flex: none;
  width: 52px;
  height: 32px;
  background: rgb(var(--m3-surface-container-highest));
  border: 2px solid rgb(var(--m3-outline));
  border-radius: 20px;
}
.thumb {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: rgb(var(--m3-outline));
  transform: translateX(2px) scale(.67);
  transition: transform .24s cubic-bezier(.2,.8,.3,1.3);
}
[aria-checked="true"] .track { background: rgb(var(--m3-primary)); border-color: transparent; }
[aria-checked="true"] .thumb {
  background: rgb(var(--m3-on-primary));
  color: rgb(var(--m3-primary));
  transform: translateX(22px);
}
:disabled .track { opacity: .4; }
</style>
