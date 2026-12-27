import { afterEach, beforeEach, expect, it, vi } from 'vitest';

type Voice = { lang: string; name: string };
type Utterance = {
  text: string;
  lang?: string;
  voice?: Voice;
  onstart?: () => void;
  onend?: () => void;
  onerror?: () => void;
};

let voices: Voice[];
let notifyVoicesChanged: (() => void) | undefined;
const speak = vi.fn<(utterance: Utterance) => void>();

beforeEach(() => {
  vi.resetModules();
  speak.mockReset();
  notifyVoicesChanged = undefined;
  vi.stubGlobal('window', {
    speechSynthesis: {
      getVoices: () => voices,
      addEventListener: (_event: string, listener: () => void) => {
        notifyVoicesChanged = listener;
      },
      speak,
      cancel: vi.fn()
    }
  });
  vi.stubGlobal(
    'SpeechSynthesisUtterance',
    class {
      constructor(public text: string) {}
    }
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function loadService(initialVoices: Voice[]) {
  voices = initialVoices;
  return (await import('../src/services/soundService')).soundService;
}

const lastUtterance = () => speak.mock.calls.at(-1)![0];

it('still speaks with lang ja-JP when the browser lists no voices', async () => {
  const soundService = await loadService([]);
  expect(soundService.japaneseVoiceAvailable.value).toBe(true);

  const onEnd = vi.fn();
  soundService.speakJapanese('食べる', onEnd);
  const utterance = lastUtterance();
  expect(utterance).toMatchObject({ text: '食べる', lang: 'ja-JP' });
  expect(utterance.voice).toBeUndefined();
  expect(onEnd).not.toHaveBeenCalled();
  utterance.onend!();
  expect(onEnd).toHaveBeenCalledTimes(1);
});

it('gives up waiting if an unverified engine never starts speaking', async () => {
  vi.useFakeTimers();
  const soundService = await loadService([]);
  const onEnd = vi.fn();
  soundService.speakJapanese('食べる', onEnd);
  vi.advanceTimersByTime(2999);
  expect(onEnd).not.toHaveBeenCalled();
  vi.advanceTimersByTime(1);
  expect(onEnd).toHaveBeenCalledTimes(1);
  lastUtterance().onend!();
  expect(onEnd).toHaveBeenCalledTimes(1);
});

it('keeps waiting once an unverified engine has started speaking', async () => {
  vi.useFakeTimers();
  const soundService = await loadService([]);
  const onEnd = vi.fn();
  soundService.speakJapanese('食べる', onEnd);
  lastUtterance().onstart!();
  vi.advanceTimersByTime(10_000);
  expect(onEnd).not.toHaveBeenCalled();
  lastUtterance().onend!();
  expect(onEnd).toHaveBeenCalledTimes(1);
});

it('skips speech when voices are listed but none is Japanese', async () => {
  const soundService = await loadService([{ lang: 'en-US', name: 'Default' }]);
  expect(soundService.japaneseVoiceAvailable.value).toBe(false);
  const onEnd = vi.fn();
  soundService.speakJapanese('食べる', onEnd);
  expect(onEnd).toHaveBeenCalledTimes(1);
  expect(speak).not.toHaveBeenCalled();
});

it('learns about voices loaded later and prefers a Japanese voice', async () => {
  vi.useFakeTimers();
  const soundService = await loadService([{ lang: 'en-US', name: 'Default' }]);
  expect(soundService.japaneseVoiceAvailable.value).toBe(false);

  const japanese = { lang: 'ja_JP', name: 'Kyoko' };
  voices = [...voices, { lang: 'ja-JP', name: 'Other' }, japanese];
  notifyVoicesChanged?.();
  expect(soundService.japaneseVoiceAvailable.value).toBe(true);

  const onEnd = vi.fn();
  soundService.speakJapanese('食べる', onEnd);
  expect(lastUtterance().voice).toBe(japanese);
  // A verified voice has no start guard.
  vi.advanceTimersByTime(10_000);
  expect(onEnd).not.toHaveBeenCalled();
  lastUtterance().onerror!();
  expect(onEnd).toHaveBeenCalledTimes(1);

  voices = [];
  notifyVoicesChanged?.();
  expect(soundService.japaneseVoiceAvailable.value).toBe(true);
  voices = [{ lang: 'en-US', name: 'Default' }];
  notifyVoicesChanged?.();
  expect(soundService.japaneseVoiceAvailable.value).toBe(false);
});
