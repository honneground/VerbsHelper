import { computed, shallowRef } from 'vue';

type View = 'menu' | 'custom' | 'quiz' | 'dashboard' | 'settings';

interface Entry {
  session: string;
  view: View;
  depth: number;
}

export function useNavigation(onLeaveQuiz: () => void) {
  const session = Math.random().toString(36).slice(2);
  const home: Entry = { session, view: 'menu', depth: 0 };
  const entry = shallowRef(home);
  let backPending = false;
  const currentView = computed(() => entry.value.view);

  function apply(next: Entry) {
    if (entry.value.view === 'quiz' && next.view !== 'quiz') onLeaveQuiz();
    entry.value = next;
  }

  function onPopState(event: PopStateEvent) {
    backPending = false;
    const next = event.state as Entry | null;
    apply(next?.session === session ? next : home);
  }

  function navigateTo(view: View) {
    if (backPending || entry.value.view === view) return;
    const next = { session, view, depth: entry.value.depth + 1 };
    window.history.pushState(next, '');
    apply(next);
  }

  function navigateBack() {
    if (backPending || entry.value.depth === 0) return;
    backPending = true;
    window.history.back();
  }

  function init() {
    window.history.replaceState(home, '');
    window.addEventListener('popstate', onPopState);
  }

  function dispose() {
    window.removeEventListener('popstate', onPopState);
  }

  return { currentView, navigateTo, navigateBack, init, dispose };
}
