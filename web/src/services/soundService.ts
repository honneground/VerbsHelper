import { ref, readonly } from 'vue';

/**
 * Sound and Text-to-Speech (TTS) Service
 * Provides synthesized Web Audio sound effects and native Japanese Web Speech Synthesis.
 */

class SoundService {
  static readonly START_GUARD_MS = 3000;
  private audioCtx: AudioContext | null = null;
  private isMuted: boolean = false;
  private ttsMuted: boolean = false;
  private speechRate: number = 0.95;
  private preferredVoice: SpeechSynthesisVoice | null = null;
  // Some browsers (several Android Chrome builds, iOS before voices load) report an
  // empty voice list yet still speak Japanese when the utterance's lang is ja-JP.
  // Only a non-empty list without any Japanese voice counts as "unavailable".
  private voiceListEmpty = true;
  private voiceAvailable = ref(true);
  public readonly japaneseVoiceAvailable = readonly(this.voiceAvailable);

  constructor() {
    if (typeof window !== 'undefined') {
      this.initVoices();
      if ('speechSynthesis' in window) {
        window.speechSynthesis.addEventListener('voiceschanged', () => this.initVoices());
      }
    }
  }

  private getAudioContext(): AudioContext | null {
    if (typeof window === 'undefined') return null;
    if (!this.audioCtx) {
      const AudioCtxClass = window.AudioContext || (window as any).webkitAudioContext;
      if (AudioCtxClass) {
        this.audioCtx = new AudioCtxClass();
      }
    }
    if (this.audioCtx && this.audioCtx.state === 'suspended') {
      this.audioCtx.resume().catch(() => {});
    }
    return this.audioCtx;
  }

  private initVoices() {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const voices = window.speechSynthesis.getVoices() ?? [];
    // Prioritize natural high quality Japanese voices
    const jaVoices = voices.filter((voice) => /^ja(?:[-_]|$)/i.test(voice.lang));
    this.preferredVoice =
      jaVoices.find((voice) => /Google|Kyoko|Otoya|Nanami/.test(voice.name)) ?? jaVoices[0] ?? null;
    this.voiceListEmpty = voices.length === 0;
    this.voiceAvailable.value = this.voiceListEmpty || this.preferredVoice !== null;
  }

  public setMuted(muted: boolean) {
    this.isMuted = muted;
  }

  public setTtsMuted(muted: boolean) {
    this.ttsMuted = muted;
  }

  public setSpeechRate(rate: number) {
    this.speechRate = Math.max(0.5, Math.min(2.0, rate));
  }

  public get isSoundMuted(): boolean {
    return this.isMuted;
  }

  public get isTtsDisabled(): boolean {
    return this.ttsMuted;
  }

  /**
   * Synthesize a gentle, warm tone for incorrect answers.
   * Softened gain to avoid jarring the user, balancing comfortably with TTS.
   */
  public playErrorSound(): Promise<void> {
    if (this.isMuted) return Promise.resolve();
    const ctx = this.getAudioContext();
    if (!ctx) return Promise.resolve();

    return new Promise((resolve) => {
      try {
        const now = ctx.currentTime;
        const osc1 = ctx.createOscillator();
        const osc2 = ctx.createOscillator();
        const gain = ctx.createGain();

        osc1.type = 'triangle';
        osc2.type = 'sine';

        // Downward warm prompt: 260Hz -> 175Hz
        osc1.frequency.setValueAtTime(260, now);
        osc1.frequency.exponentialRampToValueAtTime(174.61, now + 0.16);

        // Sub harmonic for presence: 130Hz -> 87Hz
        osc2.frequency.setValueAtTime(130, now);
        osc2.frequency.exponentialRampToValueAtTime(87.3, now + 0.16);

        // Soft, gentle envelope (peak 0.38)
        gain.gain.setValueAtTime(0.005, now);
        gain.gain.linearRampToValueAtTime(0.38, now + 0.02);
        gain.gain.linearRampToValueAtTime(0.24, now + 0.16);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.32);

        osc1.connect(gain);
        osc2.connect(gain);
        gain.connect(ctx.destination);

        osc1.start(now);
        osc2.start(now);
        osc1.stop(now + 0.32);
        osc2.stop(now + 0.32);
        setTimeout(resolve, 320);
      } catch {
        resolve();
      }
    });
  }

  /**
   * Synthesize a discreet, soft click for skipping.
   */
  public playSkipSound(): void {
    if (this.isMuted) return;
    const ctx = this.getAudioContext();
    if (!ctx) return;

    try {
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(500, now);
      osc.frequency.exponentialRampToValueAtTime(340, now + 0.06);

      gain.gain.setValueAtTime(0.005, now);
      gain.gain.linearRampToValueAtTime(0.18, now + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now);
      osc.stop(now + 0.1);
    } catch {}
  }

  /**
   * Speak Japanese text using native speech synthesis.
   * Cancels any pending speech to ensure responsiveness.
   */
  public speakJapanese(text: string, onEnd?: () => void): void {
    if (this.ttsMuted || !text) {
      onEnd?.();
      return;
    }
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      onEnd?.();
      return;
    }

    try {
      this.initVoices();
      if (!this.voiceAvailable.value) {
        onEnd?.();
        return;
      }
      window.speechSynthesis.cancel();

      // Clean text: replace fill-in-the-blank underscores (____) with a natural speech pause comma (、)
      // Strictly prevent reading out "underbar" / "アンダーバー"
      const cleanText = text
        .replace(/_+/g, '、')
        .replace(/[〜~～]/g, '')
        .trim();

      if (!cleanText) {
        onEnd?.();
        return;
      }

      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.lang = 'ja-JP';
      utterance.rate = this.speechRate;
      utterance.pitch = 1.0;
      utterance.volume = 0.85; // Clean, natural presence for Japanese speech

      // With no listed voices, rely on lang = ja-JP and let the browser pick its engine.
      if (this.preferredVoice) utterance.voice = this.preferredVoice;

      if (onEnd) {
        let finished = false;
        let startGuard: ReturnType<typeof setTimeout> | undefined;
        const finish = () => {
          if (finished) return;
          finished = true;
          clearTimeout(startGuard);
          onEnd();
        };
        utterance.onend = finish;
        utterance.onerror = finish;
        if (!this.preferredVoice) {
          // Unverified engine: if speech never starts, don't leave callers (auto-advance) waiting.
          utterance.onstart = () => clearTimeout(startGuard);
          startGuard = setTimeout(finish, SoundService.START_GUARD_MS);
        }
      }

      window.speechSynthesis.speak(utterance);
    } catch {
      onEnd?.();
    }
  }

  public stopAll(): void {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  }
}

export const soundService = new SoundService();
