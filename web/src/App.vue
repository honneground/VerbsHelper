<template>
  <div class="h-[100dvh] w-full flex flex-col bg-m3-surface text-m3-on-surface overflow-hidden select-none" @click="activeDropdown = null">
    <!-- Header Bar: Expressive M3 Navigation -->
    <HeaderBar
      :current-view="currentView"
      :current-mode-title="currentModeTitle"
      :level-label="quiz.levelLabel.value"
      :session-correct-count="quiz.sessionCorrectCount.value"
      :session-wrong-count="quiz.sessionWrongCount.value"
      :progress="progress"
      :is-dark="isDarkMode"
      :is-audio-active="isAudioActive"
      :is-lang-dropdown-open="activeDropdown === 'lang'"
      :t="t"
      @back="navigateBack"
      @toggle-settings="navigation.navigateTo('settings')"
      @set-language="setLanguage"
      @toggle-audio="toggleAudioMute"
      @toggle-theme="toggleThemeQuick"
      @toggle-lang-dropdown="activeDropdown = activeDropdown === 'lang' ? null : 'lang'"
      @close-lang-dropdown="activeDropdown = null"
    />

    <!-- Main View Canvas: Responsive container (Desktop expands up to 5xl/6xl, Mobile compact) -->
    <main class="flex-1 overflow-hidden flex flex-col w-full max-w-md sm:max-w-2xl md:max-w-4xl lg:max-w-5xl mx-auto px-3 sm:px-6 py-1 sm:py-2">
      <p v-if="currentView === 'menu' || currentView === 'custom'" role="status"
        :class="questionNotice ? 'py-2 text-center text-sm text-m3-on-surface-variant' : 'sr-only'">
        {{ pendingMode ? t.loadingQuestions : questionNotice ? t[questionNotice] : '' }}
      </p>
      <!-- Updates wait for a tap, so a new release never reloads the page during practice. -->
      <div v-if="currentView === 'menu' && updateReady" role="status"
        class="m3-banner bg-m3-primary-container text-m3-on-primary-container">
        <span>{{ t.updateReady }}</span>
        <button type="button" class="m3-btn m3-btn-sm m3-filled"
          @click="onApplyUpdate">
          {{ t.updateNow }}
        </button>
      </div>

      <!-- The reset also cleared the chosen language, so this follows the browser's. -->
      <div v-if="currentView === 'menu' && progressWasReset" role="status" :lang="noticeLanguage"
        class="m3-banner bg-m3-secondary-container text-m3-on-secondary-container">
        <span>{{ UI_STRINGS[noticeLanguage].progressReset }}</span>
        <button type="button" class="m3-btn m3-btn-sm m3-filled"
          @click="dismissResetNotice">
          {{ UI_STRINGS[noticeLanguage].gotIt }}
        </button>
      </div>

      <!-- 1. Menu View -->
      <MenuView
        v-if="currentView === 'menu'"
        :pending-mode="pendingMode"
        :active-wrong-count="quiz.activeWrongCount.value"
        :level-label="quiz.levelLabel.value"
        :selected-levels="progress.settings.selectedLevels"
        :matched-vocab-counts="matchedVocabCounts"
        :mode-scopes="modeScopes"
        :custom-summary="customSummary"
        :is-dropdown-open="activeDropdown === 'level'"
        :t="t"
        @start-mode="onStartMode"
        @start-wrong-review="onStartWrongReview"
        @open-custom="navigation.navigateTo('custom')"
        @open-dashboard="openDashboard"
        @toggle-level="toggleLevel"
        @select-all-levels="selectAllLevels"
        @toggle-level-dropdown="activeDropdown = activeDropdown === 'level' ? null : 'level'"
      />

      <!-- Form picker of the custom mode -->
      <CustomView
        v-else-if="currentView === 'custom'"
        v-model:kind="progress.settings.customKind"
        v-model:forms="progress.settings.customForms"
        :language="progress.settings.language"
        :starting="pendingMode === 'custom'"
        :t="t"
        @start="onStartMode('custom')"
      />

      <!-- 2. Quiz View -->
      <QuizView
        v-else-if="currentView === 'quiz' && quiz.currentQuestion.value"
        :current-question="quiz.currentQuestion.value"
        :has-answered="quiz.hasAnswered.value"
        :selected-answer="quiz.selectedAnswer.value"
        :is-current-correct="quiz.isCurrentCorrect.value"
        :is-current-skipped="quiz.isCurrentSkipped.value"
        :show-rule-on-demand="quiz.showRuleOnDemand.value"
        :current-word-mastery-tag="quiz.currentWordMasteryTag.value"
        :should-show-furigana="quiz.shouldShowFurigana.value"
        :has-rule-explanation="quiz.hasRuleExplanation.value"
        :has-maskable-hint="quiz.hasMaskableHint.value"
        :is-rule-blurred="quiz.isRuleBlurred.value"
        :is-pos-blurred="quiz.isPosBlurred.value"
        :format-balanced-label="quiz.formatBalancedLabel"
        :format-balanced-option="quiz.formatBalancedOption"
        :get-option-class="quiz.getOptionClass"
        :settings="quizSettings"
        :t="t"
        @select-answer="quiz.selectAnswer"
        @skip-question="quiz.skipQuestion"
        @next-question="onNextQuestion"
        @toggle-hint-mask="quiz.toggleHintMask"
        @open-hint-from-card="quiz.openHintFromCard"
        @speak-word="quiz.speakCurrentWord"
        @speak-option="quiz.speakOptionCard"
      />

      <!-- 3. Dashboard View -->
      <DashboardView
        v-else-if="currentView === 'dashboard'"
        :progress="progress"
        :total-verbs-count="totalVerbsCount"
        :total-adjs-count="totalAdjsCount"
        :verb-pairs-count="verbPairsCount"
        :total-nouns-count="totalNounsCount"
        :nouns-copula-count="nounsCopulaCount"
        :noun-particles-count="nounParticlesCount"
        :noun-counters-count="nounCountersCount"
        :get-counts-by-level="getCountsByLevel"
        :t="t"
        @reset-mastery="handleResetMastery"
        @clear-mistakes="handleClearMistakes"
      />

      <!-- 4. Settings View -->
      <SettingsView
        v-else-if="currentView === 'settings'"
        :progress="progress"
        :tts-available="hasJapaneseVoice"
        :backup-status="backupStatus ? t[backupStatus] : ''"
        :importing-backup="importingBackup"
        :t="t"
        @toggle-level="toggleLevel"
        @select-all-levels="selectAllLevels"
        @set-language="setLanguage"
        @export-backup="exportBackupJSON"
        @import-backup="importBackupJSON"
      />
    </main>

  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue';

import {
  JLPTLevel,
  Language,
  PracticeModeId,
  UserProgress
} from './types';
import { applyColors } from './theme';
import { UI_STRINGS } from './engine/i18n';
import { askableTargets, countQuestions, formLabel, loadPracticeMode, loadReviewKinds, practiceScope } from './engine/gameEngine';
import {
  decodeProgressBackup, discardOutdatedProgress, encodeProgressBackup, hasOutdatedProgress, IncompatibleBackup,
  loadLocalProgress, loadProgress, saveProgress, DEFAULT_PROGRESS
} from './storage';
import { useNavigation } from './composables/useNavigation';
import { useQuiz } from './composables/useQuiz';
import { soundService } from './services/soundService';
import { applyUpdate, updateReady } from './services/appUpdate';
import { kindTitles, PRACTICE_MODES } from './practiceModes';

// Modular Child Components
import HeaderBar from './components/HeaderBar.vue';
import MenuView from './components/MenuView.vue';
import CustomView from './components/CustomView.vue';
import QuizView from './components/QuizView.vue';
import DashboardView from './components/DashboardView.vue';
import SettingsView from './components/SettingsView.vue';

const activeDropdown = ref<'level' | 'lang' | null>(null);
const localProgress = loadLocalProgress();
const progress = ref<UserProgress>(localProgress ?? structuredClone(DEFAULT_PROGRESS));
/** Settles once saved progress is in place; only a missing local copy has to wait for IndexedDB. */
const progressLoaded = localProgress
  ? Promise.resolve()
  : loadProgress().then((saved) => { progress.value = saved; });
const navigation = useNavigation(() => {
  quiz.cancelPlayback();
  void saveProgress(progress.value);
});
const { currentView, navigateBack } = navigation;
const quiz = useQuiz(progress, navigateBack);
const t = computed(() => UI_STRINGS[progress.value.settings.language]);

const hasJapaneseVoice = soundService.japaneseVoiceAvailable;
const quizSettings = computed(() => ({
  ...progress.value.settings,
  ttsEnabled: hasJapaneseVoice.value && progress.value.settings.ttsEnabled
}));
const isAudioActive = computed(() => progress.value.settings.soundEnabled || quizSettings.value.ttsEnabled);
const pendingMode = ref<PracticeModeId | 'review' | null>(null);
const questionNotice = ref<'questionLoadFailed' | 'noPracticeQuestions' | null>(null);
let loadRevision = 0;
watch(currentView, () => {
  loadRevision++;
  pendingMode.value = null;
  questionNotice.value = null;
}, { flush: 'sync' });

// Dynamic Title for Header in Quiz
const currentModeTitle = computed(() => {
  if (quiz.isWrongReviewSession.value) return t.value.mistakeReview;
  return t.value[PRACTICE_MODES[quiz.currentMode.value].title];
});

// Vocab counts (Dynamic & Exact)
const totalVerbsCount = countQuestions('verb');
const totalAdjsCount = countQuestions('adjective');
const verbPairsCount = countQuestions('pair');
const nounsCopulaCount = countQuestions('noun_copula');
const nounParticlesCount = countQuestions('noun_particle');
const nounCountersCount = countQuestions('noun_counter');
const totalNounsCount = nounsCopulaCount + nounParticlesCount + nounCountersCount;

const matchedVocabCounts = computed(() => {
  const { selectedLevels, includeUngraded } = progress.value.settings;
  return {
    verbs: countQuestions('verb', selectedLevels, includeUngraded),
    adjs: countQuestions('adjective', selectedLevels, includeUngraded)
  };
});

type FixedMode = Exclude<PracticeModeId, 'custom'>;
const modeScopes = computed(() => {
  const { selectedLevels, includeUngraded } = progress.value.settings;
  const modes = (Object.keys(PRACTICE_MODES) as PracticeModeId[]).filter((mode): mode is FixedMode => mode !== 'custom');
  return Object.fromEntries(
    modes.map((mode) => [mode, practiceScope(mode, selectedLevels, includeUngraded)])
  ) as Record<FixedMode, ReturnType<typeof practiceScope>>;
});

/** What the custom mode asks now, such as "Verbs · Dictionary form → 3 forms". */
const customSummary = computed(() => {
  const { customKind: kind, customForms, language } = progress.value.settings;
  const targets = askableTargets(kind, customForms[kind]);
  if (!targets.length) return t.value.modeCustomSub;
  // The tile has one line, so a single form goes without the endings in its parentheses.
  const describe = (forms: string[]) =>
    forms.length === 1
      ? formLabel(`${kind}/${forms[0]}`, language).split(/ ?[(（]/)[0]
      : t.value.formsChosen.replace('{count}', String(forms.length));
  return `${t.value[kindTitles[kind]]} · ${describe(customForms[kind].from)} → ${describe(targets)}`;
});

function getCountsByLevel(level: string) {
  const levels = [level as JLPTLevel];
  const verbs = countQuestions('verb', levels);
  const adjs = countQuestions('adjective', levels);
  const nouns = countQuestions('noun_copula', levels);
  return { verbs, adjs, nouns, total: verbs + adjs + nouns };
}

/** The views that practice can start from. */
const startViews = ['menu', 'custom'];

async function enterPractice(mode: PracticeModeId | 'review', load: () => Promise<void>, start: () => boolean | void) {
  if (pendingMode.value || !startViews.includes(currentView.value)) return;
  const revision = ++loadRevision;
  pendingMode.value = mode;
  questionNotice.value = null;
  try {
    await progressLoaded;
    await load();
    if (revision === loadRevision && start() !== false) navigation.navigateTo('quiz');
  } catch (error) {
    if (revision === loadRevision) questionNotice.value = 'questionLoadFailed';
    console.error('Failed to start practice:', error);
  } finally {
    if (revision === loadRevision) pendingMode.value = null;
  }
}

function onStartMode(modeId: PracticeModeId) {
  if (pendingMode.value || !startViews.includes(currentView.value)) return;
  if (modeId !== 'custom' && !modeScopes.value[modeId].size) {
    questionNotice.value = 'noPracticeQuestions';
    return;
  }
  return enterPractice(modeId, () => loadPracticeMode(modeId, progress.value.settings.customKind), () => {
    const started = quiz.startMode(modeId);
    if (!started) questionNotice.value = 'noPracticeQuestions';
    return started;
  });
}

function onStartWrongReview() {
  return enterPractice('review', () => loadReviewKinds(progress.value.wrongRecords), quiz.startWrongReview);
}

function onNextQuestion() {
  quiz.nextQuestion();
}

function openDashboard() {
  navigation.navigateTo('dashboard');
}

function toggleAudioMute() {
  const enabled = !isAudioActive.value;
  progress.value.settings.soundEnabled = enabled;
  progress.value.settings.ttsEnabled = enabled;
}

const PREV_LEVELS_KEY = 'verbshelper_prev_levels_cache';
const previousLevelsState = ref<JLPTLevel[] | null>((() => {
  try {
    const raw = typeof localStorage !== 'undefined' ? localStorage.getItem(PREV_LEVELS_KEY) : null;
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
})());

function savePreviousLevels(levels: JLPTLevel[]) {
  previousLevelsState.value = [...levels];
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(PREV_LEVELS_KEY, JSON.stringify(levels));
    }
  } catch {
    // ignore
  }
}

function toggleLevel(lvl: JLPTLevel) {
  savePreviousLevels(progress.value.settings.selectedLevels);
  const list = [...progress.value.settings.selectedLevels];
  const idx = list.indexOf(lvl);
  if (idx >= 0) {
    if (list.length > 1) list.splice(idx, 1);
  } else {
    list.push(lvl);
  }
  progress.value.settings.selectedLevels = list;
}

function selectAllLevels() {
  const current = progress.value.settings.selectedLevels;
  // All five levels are selected:
  if (current.length === 5) {
    // Revert to previous selection (if exists, valid, and < 5)
    if (
      previousLevelsState.value &&
      previousLevelsState.value.length > 0 &&
      previousLevelsState.value.length < 5
    ) {
      progress.value.settings.selectedLevels = [...previousLevelsState.value];
    } else {
      // Fallback: If cache has no previous data, default to N5
      progress.value.settings.selectedLevels = ['N5'];
    }
  } else {
    // Otherwise remember the current selection and select all five
    savePreviousLevels(current);
    progress.value.settings.selectedLevels = ['N5', 'N4', 'N3', 'N2', 'N1'];
  }
}

function setLanguage(lang: Language) {
  progress.value.settings.language = lang;
}

const systemTheme = window.matchMedia?.('(prefers-color-scheme: dark)');
const systemDark = ref(systemTheme?.matches ?? false);
function onSystemThemeChange() {
  systemDark.value = systemTheme?.matches ?? false;
}
const isDarkMode = computed(() => {
  const mode = progress.value.settings.theme;
  return mode === 'system' ? systemDark.value : mode === 'dark';
});
watch([() => progress.value.settings.palette, isDarkMode], ([palette, dark]) => {
  applyColors(palette, dark);
}, { immediate: true });

function toggleThemeQuick() {
  progress.value.settings.theme = isDarkMode.value ? 'light' : 'dark';
}

function handleResetMastery() {
  if (confirm(t.value.confirmReset)) {
    progress.value.masteryMatrix = {};
    progress.value.learning = {};
    progress.value.stats = { forms: {}, days: {} };
  }
}

function handleClearMistakes() {
  if (confirm(t.value.confirmClear)) {
    progress.value.wrongRecords = {};
  }
}

const progressWasReset = ref(hasOutdatedProgress());
const browserLanguage = navigator.language.slice(0, 2);
const noticeLanguage: Language = browserLanguage === 'zh' || browserLanguage === 'ja' ? browserLanguage : 'en';
function dismissResetNotice() {
  discardOutdatedProgress();
  progressWasReset.value = false;
}

const importingBackup = ref(false);
const backupStatus = ref<'backupImported' | 'backupInvalid' | 'backupIncompatible' | 'backupSaveFailed' | null>(null);

function exportBackupJSON() {
  const blob = new Blob([encodeProgressBackup(progress.value)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `verbshelper_backup_${new Date().toISOString().slice(0, 10)}.json`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function importBackupJSON(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = '';
  if (!file || importingBackup.value) return;
  importingBackup.value = true;
  backupStatus.value = null;
  try {
    await progressLoaded;
    const restored = decodeProgressBackup(await file.text());
    clearTimeout(saveTimer);
    if (await saveProgress(restored)) {
      progress.value = restored;
      backupStatus.value = 'backupImported';
    } else {
      void saveProgress(progress.value);
      backupStatus.value = 'backupSaveFailed';
    }
  } catch (error) {
    backupStatus.value = error instanceof IncompatibleBackup ? 'backupIncompatible' : 'backupInvalid';
  } finally {
    importingBackup.value = false;
  }
}

function onKeyDown(event: KeyboardEvent) {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
  if (event.key === 'Escape' && activeDropdown.value) {
    activeDropdown.value = null;
    return;
  }
  if (event.key === 'Escape' && (currentView.value === 'settings' || currentView.value === 'custom')) {
    navigateBack();
    return;
  }
  const question = quiz.currentQuestion.value;
  if (currentView.value !== 'quiz' || !question) return;
  const target = event.target instanceof HTMLElement ? event.target : null;
  if (target?.closest('input, textarea, select, [contenteditable]')) return;
  if (event.key === 'Escape') {
    navigateBack();
  } else if (/^[1-6]$/.test(event.key) && !event.repeat) {
    const option = question.options[Number(event.key) - 1];
    if (!option) return;
    event.preventDefault();
    if (!quiz.hasAnswered.value) void quiz.selectAnswer(option);
    else if (quizSettings.value.ttsEnabled) quiz.speakOptionCard(option);
  } else if (event.key.toLowerCase() === 'h' && !event.repeat) {
    quiz.toggleHintMask();
  } else if (event.key === ' ' || event.key === 'Enter') {
    if (target?.closest('button, a, [role="button"]')) return;
    event.preventDefault();
    if (event.repeat) return;
    if (quiz.hasAnswered.value) onNextQuestion();
    else quiz.skipQuestion();
  }
}

// Auto-persistence watcher
let saveTimer: ReturnType<typeof setTimeout> | undefined;
watch(
  progress,
  () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(flushProgress, 200);
  },
  { deep: true }
);

/** Write a pending change now. Also runs when the page is hidden, before the delay would have ended. */
function flushProgress() {
  if (saveTimer === undefined) return;
  clearTimeout(saveTimer);
  saveTimer = undefined;
  return saveProgress(progress.value);
}

async function onApplyUpdate() {
  await flushProgress();
  await applyUpdate();
}

// Screen readers and font selection follow the interface language; Japanese text is marked separately.
watch(
  () => progress.value.settings.language,
  (language) => {
    document.documentElement.lang = language === 'zh' ? 'zh-CN' : language;
  },
  { immediate: true }
);

onMounted(() => {
  navigation.init();
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('pagehide', flushProgress);
  systemTheme?.addEventListener('change', onSystemThemeChange);
});

onUnmounted(() => {
  navigation.dispose();
  quiz.cancelPlayback();
  window.removeEventListener('keydown', onKeyDown);
  window.removeEventListener('pagehide', flushProgress);
  systemTheme?.removeEventListener('change', onSystemThemeChange);
});
</script>
