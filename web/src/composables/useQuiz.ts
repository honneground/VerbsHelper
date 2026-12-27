import { ref, computed } from 'vue';
import confetti from 'canvas-confetti';
import type { PracticeModeId, Question, UserProgress } from '../types';
import {
  askableForms,
  createPracticeSession,
  createWrongBookBatch,
  redrawQuestion
} from '../engine/gameEngine';
import { recordAnswerInState, recordFormResultInState, recordStatsInState } from '../storage';
import { soundService } from '../services/soundService';

// Other questions shown before a missed one comes back.
const REVIEW_GAP = 3;
const RETRY_GAP = 5;

export function useQuiz(progress: { value: UserProgress }, onReviewFinished?: () => void) {
  const currentMode = ref<PracticeModeId>('polite');
  const currentQuestion = ref<Question | null>(null);
  const isWrongReviewSession = ref(false);
  const wrongQueue = ref<Question[]>([]);
  // Questions missed in normal practice, with the number of questions left until each returns.
  let retries: { question: Question; wait: number }[] = [];
  let isRetry = false;

  const hasAnswered = ref(false);
  const selectedAnswer = ref<string | null>(null);
  const isCurrentCorrect = ref(false);
  const isCurrentSkipped = ref(false);
  const showRuleOnDemand = ref(false);

  const sessionCorrectCount = ref(0);
  const sessionWrongCount = ref(0);

  let autoAdvanceTimer: ReturnType<typeof setTimeout> | undefined;
  let promptSpeechTimer: ReturnType<typeof setTimeout> | undefined;
  let questionRevision = 0;
  let speechRevision = 0;
  let practiceSession: ReturnType<typeof createPracticeSession> | undefined;
  let practiceSettings = '';
  const query = new URLSearchParams(typeof window === 'undefined' ? '' : window.location.search);
  const rawSeed = query.get('seed') ?? '';
  const seed = /^\d+$/.test(rawSeed) && Number(rawSeed) <= 0xffffffff ? Number(rawSeed) : undefined;
  const rawOptions = query.get('options') ?? '';
  const fixedOptions =
    /^\d+$/.test(rawOptions) && Number.isSafeInteger(Number(rawOptions)) && Number(rawOptions) >= 2
      ? Number(rawOptions)
      : undefined;

  // Active Mistake count
  const activeWrongCount = computed(() => {
    return Object.values(progress.value.wrongRecords).filter((w) => !w.isResolved).length;
  });

  // Level badge string (e.g. ALL or N5+N4)
  const levelLabel = computed(() => {
    const lvls = progress.value.settings.selectedLevels;
    if (lvls.length === 5 || lvls.includes('ALL')) return 'ALL';
    return lvls.join('+');
  });

  // Form-level mastery indicator on current card
  const currentWordMasteryTag = computed(() => {
    if (!currentQuestion.value || currentQuestion.value.type !== 'verb') return '';
    const {
      startForm,
      meta: { itemId }
    } = currentQuestion.value;
    const forms = askableForms(itemId, startForm);
    const mastered = progress.value.masteryMatrix[itemId] ?? [];
    const tally = `${forms.filter((form) => mastered.includes(form)).length}/${forms.length}`;
    if (progress.value.settings.language === 'zh') return `掌握 ${tally} 形`;
    if (progress.value.settings.language === 'ja') return `習得 ${tally} 形`;
    return `Mastered ${tally}`;
  });

  const shouldShowFurigana = computed(() => {
    if (!currentQuestion.value) return false;
    if (!currentQuestion.value.behavior.showFurigana) return false;
    return !!currentQuestion.value.reading && currentQuestion.value.reading !== currentQuestion.value.lemma;
  });

  const hasRuleExplanation = computed(() => {
    const question = currentQuestion.value;
    return !!(hasAnswered.value ? question?.ruleExplanation : question?.hint);
  });

  const hasMaskableHint = computed(() => {
    if (!hasRuleExplanation.value) return false;
    if (hasAnswered.value) return false;
    if (progress.value.settings.ruleHintMode === 'never') return false;
    if (currentQuestion.value?.behavior.forceBlurRuleBeforeAnswer) return false;
    return progress.value.settings.ruleHintMode !== 'always';
  });

  const isRuleBlurred = computed(() => {
    if (!hasRuleExplanation.value) return false;
    if (hasAnswered.value) return false;
    if (progress.value.settings.ruleHintMode === 'never') return true;
    if (currentQuestion.value?.behavior.forceBlurRuleBeforeAnswer) return true;
    if (progress.value.settings.ruleHintMode === 'always') return false;
    return !showRuleOnDemand.value;
  });

  const isPosBlurred = computed(() => {
    if (hasAnswered.value) return false;
    return progress.value.settings.ruleHintMode === 'never';
  });

  function formatBalancedLabel(label?: string): string {
    if (!label) return '';
    // A label that needs two lines breaks before the parenthesis.
    if (label.includes('（')) {
      return label.replace('（', '<wbr>（');
    }
    if (label.includes('(')) {
      return label.replace('(', '<wbr>(');
    }
    return label;
  }

  function formatBalancedOption(opt?: string): string {
    if (!opt) return '';
    // Break opportunities before common long auxiliary endings
    return opt.replace(/(ませんでした|なかった|ました|ません|だった|ければ|かった)/g, '<wbr>$1');
  }

  function cancelPlayback() {
    questionRevision++;
    clearTimeout(autoAdvanceTimer);
    clearTimeout(promptSpeechTimer);
    soundService.stopAll();
  }

  function resetQuizState() {
    cancelPlayback();
    hasAnswered.value = false;
    selectedAnswer.value = null;
    isCurrentCorrect.value = false;
    isCurrentSkipped.value = false;
    showRuleOnDemand.value = false;

    if (typeof document !== 'undefined') {
      (document.activeElement as HTMLElement)?.blur?.();
    }
  }

  function startMode(modeId: PracticeModeId) {
    currentMode.value = modeId;
    practiceSession = undefined;
    retries = [];
    isWrongReviewSession.value = false;
    sessionCorrectCount.value = 0;
    sessionWrongCount.value = 0;
    loadNextInfiniteQuestion();
    return currentQuestion.value !== null;
  }

  function startWrongReview(): boolean {
    if (activeWrongCount.value === 0) return false;
    isWrongReviewSession.value = true;
    isRetry = false;
    sessionCorrectCount.value = 0;
    sessionWrongCount.value = 0;
    resetQuizState();

    wrongQueue.value = createWrongBookBatch(
      progress.value.wrongRecords,
      progress.value.settings.language,
      progress.value.settings.referenceForm,
      fixedOptions ?? progress.value.settings.optionsCount,
      seed,
      progress.value.settings.allowDecoys
    );
    if (wrongQueue.value.length === 0) return false;
    currentQuestion.value = wrongQueue.value.shift() || null;
    triggerQuestionLoadTTS();
    return true;
  }

  function redraw(question: Question) {
    const { language, referenceForm, optionsCount, allowDecoys } = progress.value.settings;
    const options = fixedOptions ?? optionsCount;
    return redrawQuestion(question, language, referenceForm, options, undefined, allowDecoys);
  }

  function loadNextInfiniteQuestion() {
    resetQuizState();
    const {
      selectedLevels,
      language,
      referenceForm,
      optionsCount,
      includeUngraded,
      allowDecoys,
      customKind,
      customForms
    } = progress.value.settings;
    const options = fixedOptions ?? optionsCount;
    const custom = { kind: customKind, ...customForms[customKind] };
    const settingsKey = JSON.stringify([
      currentMode.value,
      selectedLevels,
      language,
      referenceForm,
      options,
      includeUngraded,
      allowDecoys,
      custom
    ]);
    if (!practiceSession || practiceSettings !== settingsKey) {
      practiceSession = createPracticeSession(
        currentMode.value,
        selectedLevels,
        language,
        referenceForm,
        options,
        seed,
        includeUngraded,
        allowDecoys,
        custom
      );
      practiceSettings = settingsKey;
    }
    for (const retry of retries) retry.wait -= 1;
    const due = retries.findIndex((retry) => retry.wait <= 0);
    isRetry = due >= 0;
    if (isRetry) currentQuestion.value = redraw(retries.splice(due, 1)[0].question);
    else currentQuestion.value = practiceSession.size ? practiceSession.next() : null;
    triggerQuestionLoadTTS();
  }

  /**
   * Passive TTS Call 1: Read question prompt lemma when behavior permits
   */
  function triggerQuestionLoadTTS() {
    if (!currentQuestion.value) return;
    if (!currentQuestion.value.behavior.autoSpeakPrompt) return;
    if (!progress.value.settings.ttsEnabled) return;

    // Small delay so speech synthesis starts smoothly with screen transition
    promptSpeechTimer = setTimeout(() => {
      if (currentQuestion.value && !hasAnswered.value && progress.value.settings.ttsEnabled) {
        soundService.speakJapanese(currentQuestion.value.lemma);
      }
    }, 120);
  }

  function scheduleAutoAdvance(revision: number) {
    if (revision !== questionRevision || !progress.value.settings.autoAdvance) return;
    clearTimeout(autoAdvanceTimer);
    autoAdvanceTimer = setTimeout(() => {
      if (revision === questionRevision && progress.value.settings.autoAdvance) {
        nextQuestion();
      }
    }, 800);
  }

  function speakQuestionText(text: string) {
    clearTimeout(promptSpeechTimer);
    const speech = ++speechRevision;
    const revision = questionRevision;
    const waitToAdvance = hasAnswered.value && isCurrentCorrect.value && progress.value.settings.autoAdvance;
    if (waitToAdvance) clearTimeout(autoAdvanceTimer);
    soundService.speakJapanese(
      text,
      waitToAdvance
        ? () => {
            if (speech === speechRevision) scheduleAutoAdvance(revision);
          }
        : undefined
    );
  }

  /**
   * Answer checking & passive sound / TTS call 2
   */
  async function selectAnswer(opt: string) {
    const q = currentQuestion.value;
    if (!q || hasAnswered.value) return;
    const revision = questionRevision;
    hasAnswered.value = true;
    selectedAnswer.value = opt;

    const correct = opt === q.correctAnswer;
    isCurrentCorrect.value = correct;

    if (correct) {
      sessionCorrectCount.value += 1;
    } else {
      sessionWrongCount.value += 1;
    }
    if (q.type === 'verb' && q.meta.formKey) {
      recordFormResultInState(progress.value, q.meta.itemId, q.meta.formKey, correct);
    }

    // Record into wrong records
    const recKey =
      q.type === 'pair'
        ? `pair_${q.meta.pairId}_${q.meta.direction}`
        : `${q.type}_${q.meta.itemId}_${q.meta.formKey || ''}${q.meta.startKey ? `_${q.meta.startKey}` : ''}`;

    const meta = {
      type: q.type,
      itemId: q.meta.itemId,
      formKey: q.meta.formKey,
      startKey: q.meta.startKey,
      pairId: q.meta.pairId,
      direction: q.meta.direction
    };
    recordStatsInState(progress.value.stats, meta, correct);
    const { resolved } = recordAnswerInState(
      progress.value,
      q.reviewRecordKey || recKey,
      correct,
      isWrongReviewSession.value || isRetry,
      meta
    );
    if (isWrongReviewSession.value) {
      if (!resolved) wrongQueue.value.splice(REVIEW_GAP, 0, redraw(q));
    } else if (!correct || (isRetry && !resolved)) {
      retries.push({ question: q, wait: RETRY_GAP });
    }

    if (resolved && typeof document !== 'undefined') {
      confetti({ particleCount: 50, spread: 55, origin: { y: 0.6 } });
    }

    if (!correct && progress.value.settings.soundEnabled && !isCurrentSkipped.value) {
      await soundService.playErrorSound();
    }
    if (revision !== questionRevision) return;
    if (progress.value.settings.ttsEnabled && (correct || q.behavior.autoSpeakPrompt)) {
      speakQuestionText(q.correctAnswer);
    } else if (correct) {
      scheduleAutoAdvance(revision);
    }
  }

  function skipQuestion() {
    isCurrentSkipped.value = true;
    if (progress.value.settings.soundEnabled) {
      soundService.playSkipSound();
    }
    selectAnswer('__SKIPPED__');
  }

  function nextQuestion() {
    if (isWrongReviewSession.value) {
      resetQuizState();
      if (wrongQueue.value.length > 0) {
        currentQuestion.value = wrongQueue.value.shift() || null;
        triggerQuestionLoadTTS();
      } else {
        onReviewFinished?.();
      }
    } else {
      loadNextInfiniteQuestion();
    }
  }

  /**
   * Active TTS Call: Tapping the Word Card
   */
  function speakCurrentWord() {
    if (!currentQuestion.value) return;
    speakQuestionText(currentQuestion.value.lemma);
  }

  /**
   * Active TTS Call: Tapping an Option Card (ONLY allowed after answering)
   */
  function speakOptionCard(opt: string) {
    if (!hasAnswered.value) return;
    speakQuestionText(opt);
  }

  function openHintFromCard() {
    if (!hasMaskableHint.value) return;
    if (!showRuleOnDemand.value) {
      showRuleOnDemand.value = true;
    }
  }

  function toggleHintMask() {
    if (!hasMaskableHint.value) return;
    showRuleOnDemand.value = !showRuleOnDemand.value;
  }

  function getOptionClass(opt: string): string {
    if (!hasAnswered.value) return '';
    if (opt === currentQuestion.value?.correctAnswer) return 'is-correct';
    const decoy = currentQuestion.value?.decoys.includes(opt) ? ' is-decoy' : '';
    return (opt === selectedAnswer.value ? 'is-wrong' : 'is-other') + decoy;
  }

  return {
    currentMode,
    currentQuestion,
    isWrongReviewSession,
    wrongQueue,
    hasAnswered,
    selectedAnswer,
    isCurrentCorrect,
    isCurrentSkipped,
    showRuleOnDemand,
    sessionCorrectCount,
    sessionWrongCount,
    activeWrongCount,
    levelLabel,
    currentWordMasteryTag,
    shouldShowFurigana,
    hasRuleExplanation,
    hasMaskableHint,
    isRuleBlurred,
    isPosBlurred,
    formatBalancedLabel,
    formatBalancedOption,
    resetQuizState,
    cancelPlayback,
    startMode,
    startWrongReview,
    loadNextInfiniteQuestion,
    selectAnswer,
    skipQuestion,
    nextQuestion,
    speakCurrentWord,
    speakOptionCard,
    openHintFromCard,
    toggleHintMask,
    getOptionClass
  };
}
