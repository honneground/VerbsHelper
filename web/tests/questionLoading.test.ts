import { afterEach, expect, it, vi } from 'vitest';
import { readQuestionShard } from '../scripts/read-question-shard.mjs';
import bankIndex from '@data/question_bank_index.json';

afterEach(() => vi.unstubAllGlobals());

it('starts with counts alone, fetches only the selected kind and can retry a failed load', async () => {
  const fetch = vi
    .fn<(url: string) => Promise<Response>>()
    .mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockImplementation(
      async (url) => new Response(JSON.stringify(await readQuestionShard(url.split('/').at(-1))))
    );
  vi.stubGlobal('fetch', fetch);
  const { countQuestions, createPracticeSession, loadPracticeMode } =
    await import('../src/engine/gameEngine');

  expect(countQuestions('adjective')).toBeGreaterThan(728);
  expect(fetch).not.toHaveBeenCalled();
  await expect(loadPracticeMode('adjective')).rejects.toThrow('503');
  await Promise.all([loadPracticeMode('adjective'), loadPracticeMode('adjective')]);
  await loadPracticeMode('adjective');
  expect(fetch).toHaveBeenCalledTimes(bankIndex.files.adjective.length * 2);
  expect(fetch.mock.calls.every(([url]) => /question-bank\/adjective-[0-9a-f]{16}\.json$/.test(url))).toBe(
    true
  );
  expect(createPracticeSession('adjective', ['ALL'], 'en').next().type).toBe('adjective');
});
