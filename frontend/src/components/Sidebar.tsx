import { useEffect, useRef } from 'react';
import { Building2, Clock, Info, MapPin, Plus, X } from 'lucide-react';
import type { TranslationStrings } from '../i18n';
import type { ChatMessage, HotelConfig, HotelSummary } from '../types/hotel';

interface SidebarProps {
  id: string;
  isOpen: boolean;
  onClose: () => void;
  hotels: HotelSummary[];
  activeHotel: HotelConfig | null;
  onSelectHotel: (slug: string) => void;
  messages: ChatMessage[];
  onSelectQuestion: (query: string) => void;
  onNewConversation: () => void;
  serviceStatus: 'online' | 'degraded' | 'offline';
  t: TranslationStrings;
}

export function Sidebar({
  id,
  isOpen,
  onClose,
  hotels,
  activeHotel,
  onSelectHotel,
  messages,
  onSelectQuestion,
  onNewConversation,
  serviceStatus,
  t,
}: SidebarProps) {
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isOpen) return;

    closeButtonRef.current?.focus();

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const recentQuestions = messages.filter((m) => m.role === 'user').slice(-6);
  const statusDotClass =
    serviceStatus === 'online'
      ? 'bg-emerald-400'
      : serviceStatus === 'degraded'
        ? 'bg-amber-400'
        : 'bg-rose-500';
  const statusText =
    serviceStatus === 'online'
      ? t.statusOnline
      : serviceStatus === 'degraded'
        ? t.statusDegraded
        : t.statusOffline;

  return (
    <>
      {/* Mobile / tablet backdrop */}
      <div
        className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm md:hidden"
        onClick={onClose}
        aria-hidden="true"
      />

      <aside
        id={id}
        aria-label={t.hotelsSectionTitle}
        className="fixed inset-y-0 start-0 z-40 flex h-[100dvh] w-[min(20rem,85vw)] flex-col glass-panel border-e border-white/10 shadow-2xl md:static md:w-80 md:shrink-0"
      >
        {/* Hotel brand header */}
        <div className="flex items-center justify-between gap-3 border-b border-white/10 p-5">
          <div className="flex min-w-0 items-center gap-3">
            {activeHotel ? (
              <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-full border border-gold-500/40 bg-dark-800 shadow-[0_0_15px_rgb(var(--theme-primary-rgb)/0.3)]">
                <img
                  src={activeHotel.branding.logo_url}
                  alt={activeHotel.name}
                  width={48}
                  height={48}
                  className="h-full w-full object-cover"
                />
              </div>
            ) : null}
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h2 className="truncate font-serif text-base font-semibold tracking-wide text-ink-primary">
                  {activeHotel?.name ?? 'Hotel Chatbot'}
                </h2>
                {activeHotel?.is_demo ? (
                  <span className="shrink-0 rounded-full border border-gold-400/40 bg-gold-500/15 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-gold-400">
                    {t.demoBadge}
                  </span>
                ) : null}
              </div>
              <p className="truncate text-xs text-gold-400">{activeHotel?.subtitle ?? ''}</p>
            </div>
          </div>

          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label={t.closeMenuAria}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-muted transition-colors hover:bg-white/10 hover:text-ink-primary"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Scrollable sidebar body */}
        <div className="custom-scrollbar flex-1 space-y-6 overflow-y-auto p-4">
          {/* Hotel Switcher */}
          {hotels.length > 0 ? (
            <section aria-label={t.hotelsSectionTitle}>
              <h3 className="mb-2.5 flex items-center gap-2 px-2 text-xs font-medium uppercase tracking-wider text-ink-muted">
                <Building2 className="h-3.5 w-3.5 text-gold-400" />
                {t.hotelsSectionTitle}
              </h3>
              <ul className="space-y-1.5">
                {hotels.map((hotel) => {
                  const isActive = activeHotel?.id === hotel.id;
                  return (
                    <li key={hotel.id}>
                      <button
                        type="button"
                        onClick={() => {
                          onSelectHotel(hotel.slug);
                          if (window.innerWidth < 768) onClose();
                        }}
                        aria-current={isActive ? 'true' : undefined}
                        className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-start transition-all ${
                          isActive
                            ? 'border border-gold-500/40 bg-gold-500/10 text-ink-primary'
                            : 'border border-transparent text-ink-muted hover:bg-white/5 hover:text-ink-primary'
                        }`}
                      >
                        <img
                          src={hotel.logo_url}
                          alt=""
                          width={32}
                          height={32}
                          className="h-8 w-8 shrink-0 rounded-full border border-white/10 object-cover"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5">
                            <span className="truncate text-sm font-medium">{hotel.name}</span>
                          </div>
                          <span className="block truncate text-[11px] text-ink-muted">
                            {hotel.city}, {hotel.country}
                          </span>
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ) : null}

          {/* Quick Check-in / Location Info */}
          {activeHotel ? (
            <section className="rounded-xl border border-white/10 bg-white/5 p-3.5 text-xs space-y-2">
              <div className="flex items-start gap-2 text-ink-muted">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-400" />
                <span className="leading-snug text-ink-primary/90">
                  {activeHotel.location.address}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-white/10 pt-2 text-ink-muted">
                <span className="flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-gold-400" />
                  {t.checkInLabel}: <strong className="text-ink-primary">{activeHotel.check_in_out.check_in}</strong>
                </span>
                <span>
                  {t.checkOutLabel}: <strong className="text-ink-primary">{activeHotel.check_in_out.check_out}</strong>
                </span>
              </div>
            </section>
          ) : null}

          {/* New Conversation + Recent History */}
          <section>
            <div className="mb-2.5 flex items-center justify-between px-2">
              <h3 className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                {t.recentHistoryTitle}
              </h3>
              {messages.length > 0 ? (
                <button
                  type="button"
                  onClick={onNewConversation}
                  className="inline-flex items-center gap-1 rounded-full border border-gold-500/30 bg-gold-500/10 px-2.5 py-1 text-[11px] font-medium text-gold-400 transition-colors hover:bg-gold-500/20"
                >
                  <Plus className="h-3 w-3" />
                  {t.newConversation}
                </button>
              ) : null}
            </div>

            {recentQuestions.length > 0 ? (
              <ul className="space-y-1">
                {recentQuestions.map((msg) => (
                  <li key={msg.id}>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectQuestion(msg.content);
                        if (window.innerWidth < 768) onClose();
                      }}
                      className="group flex w-full items-center gap-2.5 rounded-lg p-2.5 text-start transition-colors hover:bg-white/5"
                    >
                      <Info className="h-4 w-4 shrink-0 text-ink-muted group-hover:text-gold-400" />
                      <span className="truncate text-sm text-ink-primary/85 group-hover:text-ink-primary">
                        {msg.content}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="px-2 text-sm italic text-ink-muted">{t.noHistory}</p>
            )}
          </section>
        </div>

        {/* Footer status */}
        <div className="border-t border-white/10 p-4">
          <div className="glass-panel flex items-center gap-3 rounded-xl px-4 py-3">
            <span className={`h-2.5 w-2.5 rounded-full ${statusDotClass}`} aria-hidden="true" />
            <span className="text-sm text-ink-primary/90">{statusText}</span>
          </div>
        </div>
      </aside>
    </>
  );
}
