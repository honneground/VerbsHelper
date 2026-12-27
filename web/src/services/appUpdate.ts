import { ref } from 'vue';
import { registerSW } from 'virtual:pwa-register';

/** Whether a new release is downloaded and waiting. */
export const updateReady = ref(false);

/** Switch to the waiting release; the page reloads once it takes over. */
export const applyUpdate = registerSW({
  immediate: true,
  onNeedRefresh() {
    updateReady.value = true;
  }
});
