import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useNavigation } from '../src/composables/useNavigation';

function browserHistory() {
  const entries: unknown[] = [{ outsideApp: true }, null];
  let position = 1;
  let target = 1;
  let onPopState: ((event: Pick<PopStateEvent, 'state'>) => void) | undefined;
  const back = vi.fn(() => {
    target = Math.max(position - 1, 0);
  });
  vi.stubGlobal('window', {
    history: {
      replaceState: (state: unknown) => {
        entries[position] = state;
      },
      pushState: (state: unknown) => {
        entries.splice(position + 1, entries.length, state);
        target = ++position;
      },
      back
    },
    addEventListener: (_type: string, handler: typeof onPopState) => {
      onPopState = handler;
    },
    removeEventListener: (_type: string, handler: typeof onPopState) => {
      if (handler === onPopState) onPopState = undefined;
    }
  });
  function pop(index = target) {
    position = target = index;
    onPopState?.({ state: entries[position] });
  }
  return { back, pop, forward: () => pop(position + 1) };
}

let history: ReturnType<typeof browserHistory>;
beforeEach(() => {
  history = browserHistory();
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('useNavigation', () => {
  it('does not implement an in-app Back at the root and only queues one Back at a time', () => {
    const nav = useNavigation(vi.fn());
    nav.init();
    nav.navigateBack();
    expect(history.back).not.toHaveBeenCalled();
    nav.navigateTo('dashboard');
    nav.navigateBack();
    nav.navigateBack();
    expect(history.back).toHaveBeenCalledTimes(1);
    history.pop();
    expect(nav.currentView.value).toBe('menu');
  });

  it('restores the exact screen when traversing browser history', () => {
    const onLeaveQuiz = vi.fn();
    const nav = useNavigation(onLeaveQuiz);
    nav.init();
    nav.navigateTo('quiz');
    nav.navigateTo('settings');
    expect(onLeaveQuiz).toHaveBeenCalledTimes(1);
    nav.navigateBack();
    history.pop();
    expect(nav.currentView.value).toBe('quiz');
    nav.navigateBack();
    history.pop();
    expect(nav.currentView.value).toBe('menu');
    expect(onLeaveQuiz).toHaveBeenCalledTimes(2);
    history.forward();
    expect(nav.currentView.value).toBe('quiz');
    history.forward();
    expect(nav.currentView.value).toBe('settings');
    nav.dispose();
    history.pop(1);
    expect(nav.currentView.value).toBe('settings');
  });
});
