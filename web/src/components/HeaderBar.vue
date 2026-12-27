<template>
  <header
    ref="headerRef"
    :class="{ 'menu-header': currentView === 'menu' }"
    class="w-full shrink-0 bg-m3-surface z-30 transition-colors relative"
  >
    <div class="max-w-md sm:max-w-2xl md:max-w-4xl lg:max-w-5xl mx-auto px-3 sm:px-6 h-14 [@media(max-height:600px)]:h-12 sm:h-16 lg:h-[4.5rem] flex items-center justify-between relative">
      <!-- Left Slot: Back Button (if not on menu) OR Brand Logo (if on menu) without flicker -->
      <div ref="leftControlsRef" class="flex items-center shrink-0 min-h-[2.25rem] z-20">
        <Transition name="header-left">
          <!-- Back Button for Subviews -->
          <button
            v-if="currentView !== 'menu'"
            key="back-btn"
            @click="$emit('back')"
            class="m3-icon-btn"
            :title="t.back"
            :aria-label="t.back"
          >
            <ArrowLeft />
          </button>

          <!-- Home Menu Brand Logo & Single-line Title -->
          <div
            v-else
            key="brand-logo"
            class="flex items-center space-x-1.5 sm:space-x-2.5 min-w-0"
          >
            <img :src="logoUrl" alt="Logo" class="w-9 h-9 shrink-0 select-none pointer-events-none rounded-xl" />
            <div class="flex flex-col justify-center min-w-0">
              <h1 class="text-[.9375rem] min-[360px]:text-lg md:text-xl font-bold tracking-tight text-m3-on-surface whitespace-nowrap select-none">
                {{ t.appTitle }}
              </h1>
            </div>
          </div>
        </Transition>
      </div>

      <!-- Center Title: Absolute Dead-Center when not colliding with right/left controls -->
      <div
        v-if="currentView !== 'menu' && !isTitleOverlapping"
        class="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-10 pointer-events-none flex items-center justify-center max-w-[calc(100%-140px)]"
      >
        <Transition name="header-title">
          <div
            :key="currentView + currentModeTitle"
            class="font-bold text-lg md:text-xl text-m3-on-surface whitespace-nowrap truncate select-none text-center"
          >
            {{ activeTitleText }}
          </div>
        </Transition>
      </div>

      <!-- Center long titles in the space between the controls. -->
      <div
        v-if="currentView !== 'menu' && isTitleOverlapping"
        class="flex-1 min-w-0 flex items-center justify-center px-2 sm:px-3 z-10"
      >
        <Transition name="header-title">
          <div
            :key="currentView + currentModeTitle"
            class="font-bold text-lg md:text-xl text-m3-on-surface truncate text-right select-none"
          >
            {{ activeTitleText }}
          </div>
        </Transition>
      </div>

      <!-- Right Controls: Smooth FLIP Animated Group (Enables smooth sliding for volume button) -->
      <div ref="rightControlsRef" class="flex items-center shrink-0 z-20">
        <TransitionGroup
          name="header-ctrl"
          tag="div"
          class="flex items-center gap-1 min-[360px]:gap-2 sm:gap-2.5 relative"
        >
          <!-- Quiz Mode: Score Pill placed immediately before Audio button -->
          <div
            v-if="currentView === 'quiz'"
            key="score-pill"
            class="score-pill flex h-10 items-center gap-1.5 sm:gap-2 rounded-full px-2.5 sm:px-3 text-sm font-bold tabular-nums shrink-0"
          >
            <span class="text-m3-success flex items-center gap-0.5"><Check class="w-4 h-4" :stroke-width="3" />{{ sessionCorrectCount }}</span>
            <span class="text-m3-error flex items-center gap-0.5"><X class="w-4 h-4" :stroke-width="3" />{{ sessionWrongCount }}</span>
          </div>

          <!-- Sound & Speech Quick Toggle (Always present; smoothly slides via FLIP) -->
          <button
            key="audio-btn"
            @click="toggleAudioMute"
            class="m3-icon-btn"
            :title="t.toggleAudio"
            :aria-label="t.toggleAudio"
            :aria-pressed="isAudioActive"
          >
            <Volume2 v-if="isAudioActive" />
            <VolumeX v-else />
          </button>

          <!-- Menu View Only: Theme Toggle -->
          <button
            v-if="currentView === 'menu'"
            key="theme-btn"
            @click="$emit('toggleTheme')"
            class="m3-icon-btn hidden min-[360px]:flex"
            :title="t.toggleTheme"
            :aria-label="t.toggleTheme"
          >
            <Moon v-if="isDark" />
            <Sun v-else />
          </button>

          <!-- Menu View Only: Smooth Native Language Dropdown Popover -->
          <div
            v-if="currentView === 'menu'"
            key="lang-btn"
            class="relative shrink-0"
          >
            <button
              @click.stop="$emit('toggleLangDropdown')"
              class="m3-icon-btn"
              :title="t.language"
              :aria-label="t.language"
              :aria-expanded="isLangDropdownOpen"
            >
              <Globe />
            </button>

            <!-- Smooth Native Dropdown Popover with MD3 Expressive Motion -->
            <Transition name="m3-dropdown">
              <div
                v-if="isLangDropdownOpen"
                @click.stop
                class="m3-menu top-[calc(100%+8px)] right-0 z-50 grid min-w-[9rem] gap-1 p-2 origin-top-right"
              >
                <button
                  v-for="lang in (['en', 'ja', 'zh'] as const)"
                  :key="lang"
                  type="button"
                  @click="onSelectLang(lang)"
                  :lang="lang"
                  :aria-pressed="progress.settings.language === lang"
                  class="m3-toggle"
                >
                  {{ lang === 'en' ? 'English' : (lang === 'ja' ? '日本語' : '简体中文') }}
                </button>
              </div>
            </Transition>
          </div>

          <button
            v-if="currentView === 'menu'"
            key="settings-btn"
            @click="$emit('toggleSettings')"
            class="m3-icon-btn settings-button"
            :title="t.settings"
            :aria-label="t.settings"
          >
            <Settings />
          </button>
        </TransitionGroup>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue';
import {
  ArrowLeft,
  Check,
  Settings,
  Globe,
  Volume2,
  VolumeX,
  Sun,
  Moon,
  X
} from 'lucide-vue-next';
import logoUrl from '@/assets/logo.svg';
import { UserProgress, Language } from '../types';

const props = defineProps<{
  currentView: 'menu' | 'custom' | 'quiz' | 'dashboard' | 'settings';
  currentModeTitle: string;
  levelLabel: string;
  sessionCorrectCount: number;
  sessionWrongCount: number;
  progress: UserProgress;
  isDark: boolean;
  isAudioActive: boolean;
  isLangDropdownOpen: boolean;
  t: Record<string, string>;
}>();

const emit = defineEmits<{
  (e: 'back'): void;
  (e: 'toggleSettings'): void;
  (e: 'setLanguage', lang: Language): void;
  (e: 'toggleAudio'): void;
  (e: 'toggleTheme'): void;
  (e: 'toggleLangDropdown'): void;
  (e: 'closeLangDropdown'): void;
}>();

const headerRef = ref<HTMLElement | null>(null);
const leftControlsRef = ref<HTMLElement | null>(null);
const rightControlsRef = ref<HTMLElement | null>(null);
const isTitleOverlapping = ref(false);

const activeTitleText = computed(() => {
  if (props.currentView === 'quiz') return props.currentModeTitle;
  if (props.currentView === 'custom') return props.t.modeCustom;
  if (props.currentView === 'dashboard') return props.t.dashboard;
  if (props.currentView === 'settings') return props.t.settings;
  return '';
});

/**
 * Fast off-screen measurement of intrinsic text pixel width at MD3 header typography
 */
function measureTitleWidth(text: string): number {
  if (!text || typeof document === 'undefined') return 0;
  try {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) return text.length * 15;
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    ctx.font = `700 ${(window.innerWidth < 768 ? 1.125 : 1.25) * rem}px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;
    return ctx.measureText(text).width;
  } catch {
    return text.length * 15;
  }
}

/**
 * Detect collision between dead-centered title and right-side counter / audio buttons.
 * Leave breathing room on both sides of the title.
 */
function updateOverlap() {
  if (props.currentView === 'menu') {
    isTitleOverlapping.value = false;
    return;
  }
  const headerEl = headerRef.value;
  const rightEl = rightControlsRef.value;
  const leftEl = leftControlsRef.value;
  if (!headerEl || !rightEl) {
    isTitleOverlapping.value = false;
    return;
  }

  const headerRect = headerEl.getBoundingClientRect();
  const rightRect = rightEl.getBoundingClientRect();
  const leftRect = leftEl ? leftEl.getBoundingClientRect() : null;

  const titleText = activeTitleText.value;
  const titleWidth = measureTitleWidth(titleText);

  // Header center X relative to header left
  const headerCenterX = headerRect.width / 2;
  const halfWidth = titleWidth / 2;

  // Centered title boundaries relative to header left
  const titleIdealLeft = headerCenterX - halfWidth;
  const titleIdealRight = headerCenterX + halfWidth;

  // Right controls start relative to header left
  const rightBoundary = rightRect.left - headerRect.left;
  // Left controls end relative to header left
  const leftBoundary = leftRect ? (leftRect.right - headerRect.left) : 48;

  const safetyMargin = 16;

  // Check collision: if centered title encroaches upon right controls or left button
  const collidesWithRight = titleIdealRight > (rightBoundary - safetyMargin);
  const collidesWithLeft = titleIdealLeft < (leftBoundary + safetyMargin);

  isTitleOverlapping.value = collidesWithRight || collidesWithLeft;
}

let resizeObserver: ResizeObserver | null = null;

onMounted(() => {
  updateOverlap();
  window.addEventListener('resize', updateOverlap, { passive: true });
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => {
      updateOverlap();
    });
    if (headerRef.value) resizeObserver.observe(headerRef.value);
    if (rightControlsRef.value) resizeObserver.observe(rightControlsRef.value);
  }
});

onUnmounted(() => {
  window.removeEventListener('resize', updateOverlap);
  if (resizeObserver) {
    resizeObserver.disconnect();
    resizeObserver = null;
  }
});

watch(
  [
    () => props.currentView,
    () => props.currentModeTitle,
    () => props.sessionCorrectCount,
    () => props.sessionWrongCount,
    () => props.t
  ],
  () => {
    nextTick(updateOverlap);
  }
);

function toggleAudioMute() {
  emit('toggleAudio');
}

function onSelectLang(lang: Language) {
  emit('setLanguage', lang);
  emit('closeLangDropdown');
}
</script>

<style scoped>
.score-pill, .m3-icon-btn:not([aria-pressed="true"], .settings-button) { background: rgb(var(--m3-card)); }
.settings-button { background: rgb(var(--m3-primary)); color: rgb(var(--m3-on-primary)); }
/* Leave space for all four controls next to the longer English name. */
@media (max-width: 409px) {
  .menu-header:lang(en) h1 { font-size: .875rem; }
  .menu-header:lang(en) img { width: 2rem; height: 2rem; }
  .menu-header:lang(en) .m3-icon-btn { width: 2.25rem; height: 2.25rem; }
  .menu-header:lang(en) .m3-icon-btn svg { width: 1.125rem; height: 1.125rem; }
}
@media (prefers-reduced-motion: no-preference) {
  .settings-button svg { transition: transform .38s cubic-bezier(.2,.8,.3,1.3); }
  .settings-button:is(:hover, :focus-visible, :active) svg { transform: rotate(38deg); }
}
</style>
