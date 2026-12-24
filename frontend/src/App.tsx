import React, { useCallback, useEffect, useId, useRef, useState } from 'react';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import {
  AlertCircle,
  Car,
  Clock,
  Hotel,
  Info,
  Loader2,
  Map as MapIcon,
  Menu,
  Plus,
  Send,
  Sparkles,
  Utensils,
  Waves,
} from 'lucide-react';
import { AmbientParticles } from './components/AmbientParticles';
import { MarkdownMessage } from './components/MarkdownMessage';
import { Sidebar } from './components/Sidebar';
import { getTranslations, isRtlLanguage, LANGUAGE_DISPLAY_NAMES } from './i18n';
import {
  clearSessionHistory,
  fetchHealth,
  fetchHotelConfig,
  fetchHotels,
  fetchSessionHistory,
  sendChatMessage,
} from './services/api';
import type {
  ChatMessage,
  HotelConfig,
  HotelSummary,
  SuggestionIcon,
  SupportedLanguage,
} from './types/hotel';
import { applyDocumentLocale, applyHotelTheme } from './utils/theme';

const ICON_MAP: Record<SuggestionIcon, React.ElementType> = {
  hotel: Hotel,
  clock: Clock,
  waves: Waves,
  map: MapIcon,
  utensils: Utensils,
  car: Car,
  sparkles: Sparkles,
  info: Info,
};

function createClientId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `msg-${Math.random().toString(36).slice(2, 10)}`;
}

function getInitialHotelSlug(): string | null {
  const params = new URLSearchParams(window.location.search);
  return params.get('hotel');
}

function getStoredSessionId(hotelId: string): string | null {
  try {
    return window.localStorage.getItem(`hotel_chatbot_session_${hotelId}`);
  } catch {
    return null;
  }
}

function saveStoredSessionId(hotelId: string, sessionId: string | null): void {
  try {
    const key = `hotel_chatbot_session_${hotelId}`;
    if (sessionId) {
      window.localStorage.setItem(key, sessionId);
    } else {
      window.localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export default function App() {
  const sidebarId = useId();
  const chatInputId = useId();
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [hotels, setHotels] = useState<HotelSummary[]>([]);
  const [activeHotel, setActiveHotel] = useState<HotelConfig | null>(null);
  const [selectedLanguage, setSelectedLanguage] = useState<SupportedLanguage | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isInitializing, setIsInitializing] = useState(true);
  const [hotelError, setHotelError] = useState<string | null>(null);
  const [serviceStatus, setServiceStatus] = useState<'online' | 'degraded' | 'offline'>('online');

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const language: SupportedLanguage =
    selectedLanguage && activeHotel?.supported_languages.includes(selectedLanguage)
      ? selectedLanguage
      : activeHotel?.default_language ?? 'fr';

  const t = getTranslations(language);

  // Sync theme and HTML lang/dir whenever activeHotel or language changes
  useEffect(() => {
    if (activeHotel) {
      applyHotelTheme(activeHotel.branding.theme);
    }
    applyDocumentLocale(language, activeHotel?.name);
  }, [activeHotel, language]);

  // Auto-scroll when messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const loadHotel = useCallback(async (targetIdentifier?: string) => {
    try {
      const [summaries, health] = await Promise.all([
        fetchHotels(),
        fetchHealth().catch(() => null),
      ]);
      setHotels(summaries);

      if (!health) {
        setServiceStatus('offline');
      } else {
        setServiceStatus(health.status === 'ok' ? 'online' : 'degraded');
      }

      const requestedSlug = targetIdentifier ?? getInitialHotelSlug();
      const chosenIdentifier =
        requestedSlug || summaries[0]?.slug || 'renaissance-tlemcen';

      const config = await fetchHotelConfig(chosenIdentifier);
      setActiveHotel(config);

      // Update URL cleanly without reloading
      const url = new URL(window.location.href);
      url.searchParams.set('hotel', config.slug);
      window.history.replaceState({}, '', url.toString());

      // Restore persisted hotel-scoped conversation history if available
      const storedSession = getStoredSessionId(config.id);
      if (storedSession) {
        try {
          const hist = await fetchSessionHistory(config.id, storedSession);
          setSessionId(hist.session_id);
          setMessages(
            hist.messages.map((m, idx) => ({
              id: `${hist.session_id}-${idx}`,
              role: m.role,
              content: m.content,
              language: m.language ?? undefined,
              sources: m.sources,
            }))
          );
        } catch {
          saveStoredSessionId(config.id, null);
          setSessionId(null);
          setMessages([]);
        }
      } else {
        setSessionId(null);
        setMessages([]);
      }
    } catch (err) {
      console.error('Failed to initialize hotel configuration:', err);
      setActiveHotel(null);
      setMessages([]);
      setSessionId(null);
      setServiceStatus((prev) => (prev === 'offline' ? 'offline' : 'degraded'));
      setHotelError('load_error');
    } finally {
      setIsInitializing(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const init = async () => {
      if (active) {
        await loadHotel();
      }
    };
    void init();
    return () => {
      active = false;
    };
  }, [loadHotel]);

  const handleSelectHotel = useCallback(
    (slug: string) => {
      if (activeHotel?.slug === slug) return;
      setIsInitializing(true);
      setHotelError(null);
      void loadHotel(slug);
    },
    [activeHotel?.slug, loadHotel]
  );

  const handleRetryLoad = useCallback(() => {
    setIsInitializing(true);
    setHotelError(null);
    void loadHotel();
  }, [loadHotel]);

  const handleNewConversation = useCallback(async () => {
    if (!activeHotel) return;
    const prevSession = sessionId;
    setMessages([]);
    setSessionId(null);
    saveStoredSessionId(activeHotel.id, null);
    if (prevSession) {
      try {
        await clearSessionHistory(activeHotel.id, prevSession);
      } catch {
        // Non-critical cleanup failure
      }
    }
    inputRef.current?.focus();
  }, [activeHotel, sessionId]);

  const handleSend = useCallback(
    async (rawText: string) => {
      const text = rawText.trim();
      if (!text || !activeHotel || isLoading) return;

      const userMsg: ChatMessage = {
        id: createClientId(),
        role: 'user',
        content: text,
        language,
      };
      setMessages((prev) => [...prev, userMsg]);
      setInputValue('');
      setIsLoading(true);

      try {
        const res = await sendChatMessage({
          hotelId: activeHotel.id,
          message: text,
          sessionId,
          language,
        });
        setSessionId(res.session_id);
        saveStoredSessionId(activeHotel.id, res.session_id);

        const assistantMsg: ChatMessage = {
          id: createClientId(),
          role: 'assistant',
          content: res.response,
          language: res.language,
          sources: res.sources,
          usedFallback: res.used_fallback,
        };
        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        console.error('Chat request failed:', err);
        const errorMsg: ChatMessage = {
          id: createClientId(),
          role: 'assistant',
          content: t.connectionError,
          language,
          usedFallback: true,
        };
        setMessages((prev) => [...prev, errorMsg]);
      } finally {
        setIsLoading(false);
      }
    },
    [activeHotel, isLoading, language, sessionId, t.connectionError]
  );

  const handleInputKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      // IME safety: avoid premature submission while composing (including Safari keyCode 229)
      if (event.nativeEvent.isComposing || event.keyCode === 229) {
        event.preventDefault();
        return;
      }
    }
  };

  const supportedLanguages = activeHotel?.supported_languages ?? ['fr', 'en', 'ar'];
  const greeting =
    activeHotel?.welcome_greeting[language] ??
    activeHotel?.welcome_greeting[activeHotel.default_language] ??
    activeHotel?.name ??
    '';
  const welcomeMessage =
    activeHotel?.welcome_message[language] ??
    activeHotel?.welcome_message[activeHotel.default_language] ??
    '';
  const suggestions =
    activeHotel?.suggested_questions[language] ??
    activeHotel?.suggested_questions[activeHotel.default_language] ??
    [];

  return (
    <MotionConfig reducedMotion="user">
      <div className="relative flex h-[100dvh] w-full overflow-hidden bg-dark-900 font-sans text-ink-primary">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-gold-500 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-ink-contrast"
        >
          {t.skipToContent}
        </a>

        {/* Fullscreen Dynamic Backdrop & Cinematic Layer */}
        <div className="absolute inset-0 z-0" aria-hidden="true">
          {activeHotel ? (
            <div
              className="absolute inset-0 bg-cover bg-center bg-no-repeat opacity-75 transition-opacity duration-700"
              style={{ backgroundImage: `url("${activeHotel.branding.background_url}")` }}
            />
          ) : null}
          <div className="absolute inset-0 bg-gradient-to-b from-dark-900/55 via-dark-900/35 to-dark-900/85" />
          <AmbientParticles />
        </div>

        {/* Accessible Sidebar / Drawer */}
        <Sidebar
          id={sidebarId}
          isOpen={isSidebarOpen}
          onClose={() => setIsSidebarOpen(false)}
          hotels={hotels}
          activeHotel={activeHotel}
          onSelectHotel={handleSelectHotel}
          messages={messages}
          onSelectQuestion={(q) => {
            setInputValue(q);
            inputRef.current?.focus();
          }}
          onNewConversation={handleNewConversation}
          serviceStatus={serviceStatus}
          t={t}
        />

        {/* Main Workspace */}
        <div className="relative z-10 flex h-full min-w-0 flex-1 flex-col overflow-hidden">
          {/* Header */}
          <header className="flex items-center justify-between gap-3 px-4 py-4 sm:px-6">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsSidebarOpen((prev) => !prev)}
                aria-label={t.openMenuAria}
                aria-expanded={isSidebarOpen}
                aria-controls={sidebarId}
                className="glass-panel flex h-11 w-11 items-center justify-center rounded-full text-ink-primary transition-transform hover:scale-105 hover:bg-white/10"
              >
                <Menu className="h-5 w-5" />
              </button>

              {messages.length > 0 ? (
                <button
                  type="button"
                  onClick={handleNewConversation}
                  aria-label={t.newConversation}
                  className="glass-panel hidden sm:inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-medium text-ink-primary/90 transition-colors hover:bg-white/10"
                >
                  <Plus className="h-3.5 w-3.5 text-gold-400" />
                  <span>{t.newConversation}</span>
                </button>
              ) : null}
            </div>

            <div className="min-w-0 text-center">
              <p className="text-gradient-gold truncate text-xs sm:text-sm font-medium uppercase tracking-[0.18em]">
                {activeHotel ? activeHotel.name : t.conciergeHeaderLabel}
              </p>
              {activeHotel?.is_demo ? (
                <span className="inline-block text-[10px] uppercase tracking-widest text-gold-400/90">
                  {t.demoBadge}
                </span>
              ) : null}
            </div>

            {/* Language Switcher */}
            <div
              role="group"
              aria-label={t.languageLabel}
              className="glass-panel flex items-center rounded-full p-1"
            >
              {supportedLanguages.map((langCode) => {
                const isSelected = language === langCode;
                return (
                  <button
                    key={langCode}
                    type="button"
                    onClick={() => setSelectedLanguage(langCode)}
                    aria-pressed={isSelected}
                    className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
                      isSelected
                        ? 'bg-gradient-gold text-ink-contrast shadow-sm'
                        : 'text-ink-muted hover:text-ink-primary'
                    }`}
                  >
                    {LANGUAGE_DISPLAY_NAMES[langCode]}
                  </button>
                );
              })}
            </div>
          </header>

          {/* Main Chat / Welcome Container */}
          <main
            id="main-content"
            className="flex flex-1 flex-col items-center justify-center overflow-hidden px-4"
          >
            {isInitializing ? (
              <div className="flex flex-col items-center gap-4 text-center">
                <Loader2 className="h-10 w-10 animate-spin text-gold-400" />
                <p className="text-sm text-ink-muted">{t.loadingConcierge}</p>
              </div>
            ) : hotelError || !activeHotel ? (
              <div className="glass-panel max-w-md rounded-2xl p-6 text-center space-y-4">
                <AlertCircle className="mx-auto h-10 w-10 text-gold-400" />
                <h1 className="font-serif text-2xl text-ink-primary">{t.hotelLoadError}</h1>
                {hotels.length > 0 ? (
                  <div className="space-y-2">
                    <p className="text-xs uppercase tracking-wider text-ink-muted">
                      {t.selectAnotherHotel}
                    </p>
                    <div className="flex flex-wrap justify-center gap-2">
                      {hotels.map((h) => (
                        <button
                          key={h.id}
                          type="button"
                          onClick={() => handleSelectHotel(h.slug)}
                          className="rounded-full border border-gold-500/40 bg-gold-500/10 px-4 py-2 text-sm text-gold-400 hover:bg-gold-500/20"
                        >
                          {h.name}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={handleRetryLoad}
                    className="rounded-full bg-gradient-gold px-5 py-2.5 text-sm font-medium text-ink-contrast"
                  >
                    {t.retryLabel}
                  </button>
                )}
              </div>
            ) : messages.length === 0 ? (
              <motion.section
                initial={{ opacity: 0, y: 18 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5 }}
                className="flex w-full max-w-4xl flex-col items-center justify-center overflow-y-auto py-4 text-center"
              >
                <div className="relative mb-6 sm:mb-8">
                  <div
                    className="absolute -inset-6 rounded-full bg-gold-500/30 blur-3xl animate-pulse-slow"
                    aria-hidden="true"
                  />
                  <div className="relative flex h-32 w-32 sm:h-44 sm:w-44 items-center justify-center overflow-hidden rounded-full glass-panel-gold border-2 border-gold-400/50 shadow-[0_0_40px_rgb(var(--theme-primary-rgb)/0.35)]">
                    <img
                      src={activeHotel.branding.logo_url}
                      alt={activeHotel.name}
                      width={176}
                      height={176}
                      fetchPriority="high"
                      className="h-full w-full object-cover"
                    />
                  </div>
                </div>

                <h1 className="font-serif text-3xl sm:text-5xl font-normal tracking-tight text-ink-primary mb-3">
                  {greeting}
                </h1>
                <p className="max-w-2xl text-base sm:text-xl font-light text-ink-muted mb-8 sm:mb-10">
                  {welcomeMessage}
                </p>

                <div className="grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {suggestions.map((sugg, idx) => {
                    const IconComp = ICON_MAP[sugg.icon] ?? Hotel;
                    return (
                      <motion.button
                        key={`${sugg.title}-${idx}`}
                        type="button"
                        whileHover={{ scale: 1.02, y: -2 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => void handleSend(sugg.query)}
                        className="glass-panel group relative flex flex-col items-start overflow-hidden rounded-2xl border border-white/10 p-4 text-start transition-all hover:border-gold-500/40"
                      >
                        <div
                          className="absolute inset-0 bg-gradient-to-br from-gold-500/0 via-gold-500/0 to-gold-500/10 opacity-0 transition-opacity group-hover:opacity-100"
                          aria-hidden="true"
                        />
                        <IconComp className="mb-3 h-5 w-5 text-gold-400" aria-hidden="true" />
                        <span className="mb-1 text-sm font-medium text-ink-primary">
                          {sugg.title}
                        </span>
                        <span className="line-clamp-2 text-xs text-ink-muted">
                          {sugg.query}
                        </span>
                      </motion.button>
                    );
                  })}
                </div>
              </motion.section>
            ) : (
              <div
                role="log"
                aria-live="polite"
                aria-label={activeHotel.name}
                className="custom-scrollbar w-full max-w-4xl flex-1 overflow-y-auto px-1 sm:px-4 pb-4"
              >
                <h1 className="sr-only">{activeHotel.name}</h1>
                <div className="flex flex-col space-y-5">
                  <AnimatePresence initial={false}>
                    {messages.map((msg) => {
                      const msgRtl = msg.language ? isRtlLanguage(msg.language) : isRtlLanguage(language);
                      const isUser = msg.role === 'user';
                      return (
                        <motion.div
                          key={msg.id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                        >
                          <div
                            className={`flex max-w-[90%] sm:max-w-[80%] gap-3 ${
                              isUser ? 'flex-row-reverse' : 'flex-row'
                            }`}
                          >
                            {/* Avatar */}
                            <div className="mt-1 shrink-0" aria-hidden="true">
                              {isUser ? (
                                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/15 text-xs font-medium text-ink-primary shadow">
                                  {language.toUpperCase()}
                                </div>
                              ) : (
                                <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full border border-gold-500/50 bg-dark-800 shadow-[0_0_12px_rgb(var(--theme-primary-rgb)/0.3)]">
                                  <img
                                    src={activeHotel.branding.logo_url}
                                    alt=""
                                    width={36}
                                    height={36}
                                    className="h-full w-full object-cover"
                                  />
                                </div>
                              )}
                            </div>

                            {/* Bubble */}
                            <div
                              dir={msgRtl ? 'rtl' : 'ltr'}
                              className={`rounded-2xl p-4 shadow-xl ${
                                isUser
                                  ? 'rounded-se-sm bg-gradient-gold text-ink-contrast'
                                  : 'glass-panel rounded-ss-sm border-s-2 border-s-gold-500'
                              }`}
                            >
                              {isUser ? (
                                <p className="whitespace-pre-wrap text-sm sm:text-[15px] font-medium leading-relaxed">
                                  {msg.content}
                                </p>
                              ) : (
                                <>
                                  <MarkdownMessage content={msg.content} />
                                  {msg.sources && msg.sources.length > 0 ? (
                                    <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-white/10 pt-2">
                                      <span className="text-[11px] font-medium text-ink-muted">
                                        {t.sourcesLabel}:
                                      </span>
                                      {Array.from(
                                        new Set(msg.sources.map((s) => s.source))
                                      ).map((src) => (
                                        <span
                                          key={src}
                                          className="rounded-full border border-gold-500/25 bg-gold-500/10 px-2 py-0.5 text-[11px] text-gold-400"
                                        >
                                          {src}
                                        </span>
                                      ))}
                                    </div>
                                  ) : null}
                                </>
                              )}
                            </div>
                          </div>
                        </motion.div>
                      );
                    })}
                  </AnimatePresence>

                  {isLoading ? (
                    <div className="flex justify-start">
                      <div className="flex max-w-[85%] items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full border border-gold-500/50 bg-dark-800">
                          <img
                            src={activeHotel.branding.logo_url}
                            alt=""
                            width={36}
                            height={36}
                            className="h-full w-full object-cover"
                          />
                        </div>
                        <div
                          role="progressbar"
                          aria-valuetext={t.thinkingText}
                          className="glass-panel flex items-center gap-3 rounded-2xl rounded-ss-sm border-s-2 border-s-gold-500 px-4 py-3"
                        >
                          <Loader2 className="h-4 w-4 animate-spin text-gold-400" />
                          <span className="text-sm font-light italic text-ink-primary/85">
                            {t.thinkingText}
                          </span>
                        </div>
                      </div>
                    </div>
                  ) : null}

                  <div ref={messagesEndRef} />
                </div>
              </div>
            )}
          </main>

          {/* Input Composer & Footer */}
          <footer className="relative z-20 mx-auto w-full max-w-4xl px-4 pb-5 pt-2">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend(inputValue);
              }}
              className="glass-panel-gold relative flex items-center rounded-full p-2 transition-all focus-within:ring-2 focus-within:ring-gold-500/50"
            >
              <label htmlFor={chatInputId} className="sr-only">
                {t.inputLabel}
              </label>
              <input
                ref={inputRef}
                id={chatInputId}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={handleInputKeyDown}
                placeholder={t.inputPlaceholder}
                disabled={isLoading || !activeHotel}
                className="w-full bg-transparent px-4 sm:px-5 py-2.5 text-sm sm:text-base font-light text-ink-primary placeholder-ink-muted outline-none disabled:opacity-50"
              />
              <motion.button
                whileHover={{ scale: 1.04 }}
                whileTap={{ scale: 0.96 }}
                disabled={isLoading || !inputValue.trim() || !activeHotel}
                type="submit"
                aria-label={t.sendButtonAria}
                className="ms-2 flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gradient-gold text-ink-contrast shadow-[0_0_15px_rgb(var(--theme-primary-rgb)/0.35)] transition-opacity disabled:cursor-not-allowed disabled:opacity-45"
              >
                <Send className="h-5 w-5 rtl:rotate-180" />
              </motion.button>
            </form>

            <p className="mt-2.5 flex items-center justify-center gap-2 text-center text-xs text-ink-muted">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  serviceStatus === 'online'
                    ? 'bg-emerald-400'
                    : serviceStatus === 'degraded'
                      ? 'bg-amber-400'
                      : 'bg-rose-500'
                }`}
                aria-hidden="true"
              />
              <span>
                {activeHotel ? `${activeHotel.name} — ` : ''}
                {t.verifiedNotice}
              </span>
            </p>
          </footer>
        </div>
      </div>
    </MotionConfig>
  );
}
