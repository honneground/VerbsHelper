<template>
  <div class="m3-scroll py-2 sm:py-4 space-y-3 sm:space-y-4">
    <!-- What the learner has done; dataset totals come below. -->
    <section class="m3-card space-y-4">
      <h2 class="text-lg font-bold text-m3-on-surface">{{ t.myProgress }}</h2>
      <dl class="grid grid-cols-2 md:grid-cols-4 gap-2 sm:gap-3">
        <div v-for="tile in tiles" :key="tile.label" class="flex flex-col rounded-[1.25rem] px-4 py-3"
          :class="tile.tone">
          <dt class="text-sm font-medium">{{ tile.label }}</dt>
          <dd class="mt-1 text-3xl font-bold tabular-nums">{{ tile.value }}</dd>
          <dd class="mt-1 text-xs leading-snug">{{ tile.detail }}</dd>
        </div>
      </dl>
      <p v-if="!answers.total" class="text-sm text-m3-on-surface-variant">{{ t.noStats }}</p>
      <div v-else>
        <h3 class="text-base font-bold text-m3-on-surface">{{ t.weakForms }}</h3>
        <p class="text-xs text-m3-on-surface-variant">{{ weakForms.length ? t.weakFormsDesc : t.noWeakForms }}</p>
        <ul class="mt-2 space-y-2">
          <li v-for="form in weakForms" :key="form.key" :title="`${form.name}: ${form.correct}/${form.total}`"
            class="grid grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[14rem_1fr_auto] items-center gap-x-3 gap-y-1 text-sm">
            <span class="text-m3-on-surface">{{ form.name }}</span>
            <span class="order-3 md:order-none col-span-2 md:col-span-1 h-2 rounded-full bg-m3-surface-container-highest" aria-hidden="true">
              <span class="block h-full rounded-full bg-m3-primary" :style="{ width: `${form.percent}%` }"></span>
            </span>
            <span class="text-right tabular-nums text-m3-on-surface">
              <b>{{ form.percent }}%</b>
              <span class="text-m3-on-surface-variant"> · {{ form.correct }}/{{ form.total }}</span>
            </span>
          </li>
        </ul>
      </div>
    </section>

    <!-- Responsive Desktop Layout: 2 Columns on md+, 1 Column on Mobile -->
    <div class="grid grid-cols-1 md:grid-cols-12 gap-3 sm:gap-4">
      <!-- Left / Top: JLPT Level Matrix Table (M3 Expressive Card) -->
      <section class="m3-card md:col-span-7">
        <h2 class="text-lg font-bold text-m3-on-surface">{{ t.itemsByLevel }}</h2>
        <table class="mt-2 w-full border-separate border-spacing-0 text-left text-sm tabular-nums">
          <thead class="text-xs text-m3-on-surface-variant capitalize">
            <tr>
              <th class="p-2 sm:px-3 font-semibold">JLPT</th>
              <th class="p-2 sm:px-3 font-semibold">{{ t.verbs }}</th>
              <th class="p-2 sm:px-3 font-semibold">{{ t.adjectives }}</th>
              <th class="p-2 sm:px-3 font-semibold">{{ t.nouns }}</th>
              <th class="p-2 sm:px-3 font-semibold text-right">{{ t.total }}</th>
            </tr>
          </thead>
          <tbody class="text-m3-on-surface">
            <tr
              v-for="lvl in ['N5', 'N4', 'N3', 'N2', 'N1']"
              :key="lvl"
              :class="progress.settings.selectedLevels.includes(lvl as any) ? 'font-bold text-m3-on-secondary-container [&>td]:bg-m3-secondary-container' : ''"
            >
              <td class="rounded-l-xl px-2 py-2.5 sm:px-3 font-semibold">{{ lvl }}</td>
              <td class="px-2 py-2.5 sm:px-3">{{ getCountsByLevel(lvl).verbs }}</td>
              <td class="px-2 py-2.5 sm:px-3">{{ getCountsByLevel(lvl).adjs }}</td>
              <td class="px-2 py-2.5 sm:px-3">{{ getCountsByLevel(lvl).nouns }}</td>
              <td class="rounded-r-xl px-2 py-2.5 sm:px-3 text-right font-bold">{{ getCountsByLevel(lvl).total }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- Right / Bottom: Dynamic Dataset Summary & Open Source Citations -->
      <section class="m3-card md:col-span-5 space-y-3 text-sm text-m3-on-surface">
        <h2 class="text-lg font-bold">
            {{ progress.settings.language === 'zh' ? '全库总词汇总计' : (progress.settings.language === 'ja' ? '収録語彙・問題総計' : 'Total Vocabulary') }}
        </h2>
        <div class="space-y-1.5">
          <div class="flex items-center justify-between">
            <span class="text-m3-on-surface-variant">{{ progress.settings.language === 'zh' ? '动词 (16种活用)' : (progress.settings.language === 'ja' ? '動詞（16活用形）' : 'Verbs (16 forms)') }}</span>
            <span class="font-bold tabular-nums">{{ totalVerbsCount }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-m3-on-surface-variant">{{ progress.settings.language === 'zh' ? '形容词' : (progress.settings.language === 'ja' ? '形容詞' : 'Adjectives') }}</span>
            <span class="font-bold tabular-nums">{{ totalAdjsCount }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-m3-on-surface-variant">{{ progress.settings.language === 'zh' ? '自他动词配对' : (progress.settings.language === 'ja' ? '自他動詞対比' : 'Transitive/Intransitive') }}</span>
            <span class="font-bold tabular-nums">{{ verbPairsCount }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-m3-on-surface-variant">{{ progress.settings.language === 'zh' ? '名词与语法' : (progress.settings.language === 'ja' ? '名詞・助詞・助数詞' : 'Nouns & Collocations') }}</span>
            <span class="font-bold tabular-nums">{{ totalNounsCount }}</span>
          </div>
          <div class="text-xs text-m3-on-surface-variant">
            {{ progress.settings.language === 'zh' ? `断定活用 ${nounsCopulaCount} · 格助词 ${nounParticlesCount} · 助数词 ${nounCountersCount}` : (progress.settings.language === 'ja' ? `断定 ${nounsCopulaCount} · 助詞 ${nounParticlesCount} · 助数詞 ${nounCountersCount}` : `Copula ${nounsCopulaCount} · Particles ${nounParticlesCount} · Counters ${nounCountersCount}`) }}
          </div>
        </div>

        <div class="rounded-[1.25rem] bg-m3-surface-container-high px-4 py-3">
          <div class="font-bold mb-1">
            {{ progress.settings.language === 'zh' ? '权威开源数据源致谢' : (progress.settings.language === 'ja' ? '典拠・オープンデータ謝辞' : 'Dataset Sources & Citations') }}
          </div>
          <ul class="text-xs text-m3-on-surface-variant space-y-1">
            <li>JMdict (EDRDG)</li>
            <li>NINJAL Basic Verbs &amp; Case Particles</li>
            <li>Japanese Wiktionary &amp; WordNet 2.1</li>
          </ul>
          <a :href="dataLicensesUrl" class="mt-1 inline-block py-1 text-sm font-semibold text-m3-primary underline" target="_blank" rel="noopener">
            {{ progress.settings.language === 'zh' ? '数据许可与署名' : (progress.settings.language === 'ja' ? 'データのライセンスと出典' : 'Data licenses and attribution') }}
          </a>
        </div>
      </section>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3 pb-4">
      <button type="button" @click="$emit('resetMastery')" class="m3-btn m3-error">{{ t.resetMastery }}</button>
      <button type="button" @click="$emit('clearMistakes')" class="m3-btn m3-tonal">{{ t.clearMistakes }}</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { formLabel } from '../engine/gameEngine';
import { localDay } from '../storage';
import type { Tally, UserProgress } from '../types';

const dataLicensesUrl = `${import.meta.env.BASE_URL}data-licenses.txt`;

const MIN_ANSWERS = 5;
const MAX_WEAK_FORMS = 5;

const props = defineProps<{
  progress: UserProgress;
  totalVerbsCount: number;
  totalAdjsCount: number;
  verbPairsCount: number;
  totalNounsCount: number;
  nounsCopulaCount: number;
  nounParticlesCount: number;
  nounCountersCount: number;
  getCountsByLevel: (lvl: string) => { verbs: number; adjs: number; nouns: number; total: number };
  t: any;
}>();

function summarize(tallies: Tally[]) {
  const correct = tallies.reduce((sum, tally) => sum + tally[0], 0);
  const total = tallies.reduce((sum, tally) => sum + tally[0] + tally[1], 0);
  return { correct, total, percent: total ? Math.round((100 * correct) / total) : 0 };
}

const answers = computed(() => summarize(Object.values(props.progress.stats.forms)));

const tiles = computed(() => {
  const { t, progress } = props;
  const today = new Date();
  const firstDay = localDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() - 6));
  const days = Object.entries(progress.stats.days);
  const week = summarize(days.filter(([day]) => day >= firstDay).map(([, tally]) => tally));
  const day = summarize(days.filter(([key]) => key === localDay(today)).map(([, tally]) => tally));
  const accuracyTone = 'bg-m3-primary-container text-m3-on-primary-container';
  const countTone = 'bg-m3-secondary-container text-m3-on-secondary-container';
  const period = (label: string, { correct, total, percent }: ReturnType<typeof summarize>) => ({
    label,
    tone: accuracyTone,
    value: total ? `${percent}%` : '–',
    detail: `${correct}/${total} ${t.answersUnit}`
  });
  const mastered = Object.values(progress.masteryMatrix).reduce((sum, forms) => sum + forms.length, 0);
  return [
    period(`${t.accuracy} · ${t.answeredToday}`, day),
    period(`${t.accuracy} · ${t.answeredWeek}`, week),
    { label: t.masteredForms, tone: countTone, value: String(mastered), detail: t.masteredFormsDesc },
    {
      label: t.activeMistakes,
      tone: countTone,
      value: String(Object.values(progress.wrongRecords).filter((record) => !record.isResolved).length),
      detail: t.toReview
    }
  ];
});

const weakForms = computed(() => {
  const { t, progress } = props;
  const kinds: Record<string, string> = {
    verb: t.verbs,
    adjective: t.adjectives,
    pair: t.modePairs,
    noun_copula: t.modeNounCopulaTitle,
    noun_particle: t.modeNounParticlesTitle,
    noun_counter: t.modeNounCountersTitle
  };
  return Object.entries(progress.stats.forms)
    .map(([key, tally]) => {
      const names = [kinds[key.split('/')[0]], formLabel(key, progress.settings.language)];
      return { key, name: names.filter(Boolean).join(' · '), ...summarize([tally]) };
    })
    .filter((form) => form.total >= MIN_ANSWERS)
    .sort((a, b) => a.percent - b.percent || b.total - a.total)
    .slice(0, MAX_WEAK_FORMS);
});

defineEmits<{
  (e: 'resetMastery'): void;
  (e: 'clearMistakes'): void;
}>();
</script>
