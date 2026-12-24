import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from '../App';
import * as api from '../services/api';
import type { HotelConfig, HotelSummary } from '../types/hotel';

vi.mock('../services/api', () => ({
  fetchHotels: vi.fn(),
  fetchHotelConfig: vi.fn(),
  fetchHealth: vi.fn(),
  sendChatMessage: vi.fn(),
  fetchSessionHistory: vi.fn(),
  clearSessionHistory: vi.fn(),
}));

const HOTEL_A: HotelConfig = {
  id: 'renaissance-tlemcen',
  slug: 'renaissance-tlemcen',
  name: 'Renaissance Tlemcen Hotel',
  subtitle: 'Tlemcen • Plateau de Lalla Setti',
  is_demo: false,
  description: {
    fr: 'Établissement 5 étoiles.',
    en: '5-star luxury hotel.',
    ar: 'فندق فاخر 5 نجوم.',
  },
  location: {
    city: 'Tlemcen',
    country: 'Algérie',
    address: 'Plateau de Lalla Setti, Tlemcen',
    landmarks: ['Palais El Mechouar'],
  },
  contact: {},
  branding: {
    logo_url: '/hotels/renaissance-tlemcen/logo.webp',
    background_url: '/hotels/renaissance-tlemcen/backdrop.svg',
    theme: {
      mode: 'dark',
      primary: '#D4AF37',
      primary_light: '#E8CA58',
      primary_dark: '#AA8529',
      background: '#050505',
      surface: '#0B0B0B',
      surface_elevated: '#161616',
      text: '#FFFFFF',
      muted: '#A3A3A3',
      user_bubble_text: '#050505',
      overlay_tint: '#050505',
      font_heading: 'Playfair Display',
      font_body: 'Inter',
    },
  },
  supported_languages: ['fr', 'en', 'ar'],
  default_language: 'fr',
  welcome_greeting: {
    fr: 'Bienvenue au Renaissance Tlemcen',
    en: 'Welcome to Renaissance Tlemcen',
    ar: 'مرحباً بكم في فندق رينيسانس تلمسان',
  },
  welcome_message: {
    fr: 'Comment puis-je vous aider ?',
    en: 'How may I assist you?',
    ar: 'كيف يمكنني مساعدتكم؟',
  },
  suggested_questions: {
    fr: [{ icon: 'hotel', title: 'Services', query: 'Quels services ?' }],
    en: [{ icon: 'hotel', title: 'Services', query: 'What services?' }],
    ar: [{ icon: 'hotel', title: 'الخدمات', query: 'ما هي الخدمات؟' }],
  },
  check_in_out: {
    check_in: '15:00',
    check_out: '12:00',
    notes: {},
  },
  fallback_contact: {
    message: { fr: 'Contactez la réception.', en: 'Contact front desk.', ar: 'اتصل بالاستقبال.' },
  },
};

const HOTEL_B: HotelConfig = {
  ...HOTEL_A,
  id: 'azure-bay-demo',
  slug: 'azure-bay-demo',
  name: 'Azure Bay Cliffside Hotel (Demo)',
  subtitle: 'Fictional Demo • Cap Turquoise',
  is_demo: true,
  branding: {
    logo_url: '/hotels/azure-bay-demo/logo.svg',
    background_url: '/hotels/azure-bay-demo/backdrop.svg',
    theme: {
      ...HOTEL_A.branding.theme,
      primary: '#2DD4BF',
      primary_light: '#5EEAD4',
      primary_dark: '#0D9488',
      background: '#041017',
    },
  },
  default_language: 'en',
  welcome_greeting: {
    fr: 'Bienvenue à Azure Bay (Démo)',
    en: 'Welcome to Azure Bay (Demo)',
    ar: 'مرحباً بكم في أزور باي',
  },
};

const SUMMARIES: HotelSummary[] = [
  {
    id: HOTEL_A.id,
    slug: HOTEL_A.slug,
    name: HOTEL_A.name,
    subtitle: HOTEL_A.subtitle,
    is_demo: false,
    city: 'Tlemcen',
    country: 'Algérie',
    logo_url: HOTEL_A.branding.logo_url,
    supported_languages: ['fr', 'en', 'ar'],
    default_language: 'fr',
    theme: HOTEL_A.branding.theme,
  },
  {
    id: HOTEL_B.id,
    slug: HOTEL_B.slug,
    name: HOTEL_B.name,
    subtitle: HOTEL_B.subtitle,
    is_demo: true,
    city: 'Cap Turquoise',
    country: 'Demo Territory',
    logo_url: HOTEL_B.branding.logo_url,
    supported_languages: ['fr', 'en', 'ar'],
    default_language: 'en',
    theme: HOTEL_B.branding.theme,
  },
];

describe('App Multi-Hotel Concierge', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    window.history.replaceState({}, '', '/');

    vi.mocked(api.fetchHotels).mockResolvedValue(SUMMARIES);
    vi.mocked(api.fetchHealth).mockResolvedValue({
      status: 'ok',
      hotels_loaded: 2,
      embedding_model: 'paraphrase-multilingual-MiniLM-L12-v2',
      llm_provider: 'ollama',
      ollama_reachable: true,
      ollama_model: 'gemma3:1b',
      ollama_model_available: true,
      vector_store_ready: true,
    });
    vi.mocked(api.fetchHotelConfig).mockImplementation(async (slug) =>
      slug === 'azure-bay-demo' ? HOTEL_B : HOTEL_A
    );
  });

  it('loads hotel configuration, applies dynamic theme, and switches languages with RTL for Arabic', async () => {
    render(<App />);

    expect(
      await screen.findByRole('heading', { name: 'Bienvenue au Renaissance Tlemcen' })
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('fr');
    expect(document.documentElement.dir).toBe('ltr');
    expect(document.documentElement.style.getPropertyValue('--theme-primary-rgb')).toBe(
      '212 175 55'
    );

    // Switch to Arabic
    fireEvent.click(screen.getByRole('button', { name: 'AR' }));
    await waitFor(() => {
      expect(document.documentElement.lang).toBe('ar');
      expect(document.documentElement.dir).toBe('rtl');
    });
    expect(
      screen.getByRole('heading', { name: 'مرحباً بكم في فندق رينيسانس تلمسان' })
    ).toBeInTheDocument();
  });

  it('submits chat messages and renders Markdown response with verified sources', async () => {
    vi.mocked(api.sendChatMessage).mockResolvedValue({
      hotel_id: 'renaissance-tlemcen',
      hotel_name: 'Renaissance Tlemcen Hotel',
      session_id: 'sess-abc',
      language: 'fr',
      response: 'Le **Spa Renaissance** est ouvert de **9h00 à 21h00**.',
      sources: [
        {
          id: 'renaissance-tlemcen:Brochure_Renaissance_Tlemcen.pdf:0:1',
          source: 'Brochure_Renaissance_Tlemcen.pdf',
          page: 0,
          score: 0.62,
        },
      ],
      used_fallback: false,
      processing_time: 0.25,
    });

    render(<App />);
    await screen.findByRole('heading', { name: 'Bienvenue au Renaissance Tlemcen' });

    const input = screen.getByLabelText('Votre question au concierge');
    fireEvent.change(input, { target: { value: 'Horaires du Spa ?' } });
    fireEvent.submit(input.closest('form')!);

    await waitFor(() => {
      expect(api.sendChatMessage).toHaveBeenCalledWith({
        hotelId: 'renaissance-tlemcen',
        message: 'Horaires du Spa ?',
        sessionId: null,
        language: 'fr',
      });
    });

    expect(await screen.findByText('Spa Renaissance')).toBeInTheDocument();
    expect(screen.getByText('Brochure_Renaissance_Tlemcen.pdf')).toBeInTheDocument();
  });

  it('opens sidebar drawer, switches to Hotel B, and updates branding theme', async () => {
    render(<App />);
    await screen.findByRole('heading', { name: 'Bienvenue au Renaissance Tlemcen' });

    const menuButton = screen.getByRole('button', { name: 'Ouvrir le menu de navigation' });
    fireEvent.click(menuButton);
    expect(menuButton).toHaveAttribute('aria-expanded', 'true');

    const hotelBBtn = await screen.findByRole('button', {
      name: /Azure Bay Cliffside Hotel \(Demo\)/i,
    });
    fireEvent.click(hotelBBtn);

    expect(
      await screen.findByRole('heading', { name: 'Welcome to Azure Bay (Demo)' })
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(document.documentElement.style.getPropertyValue('--theme-primary-rgb')).toBe(
        '45 212 191'
      );
    });

    // Pressing Escape closes the drawer cleanly
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(menuButton).toHaveAttribute('aria-expanded', 'false');
    });
  });

  it('loads specific hotel directly from ?hotel= URL parameter with its default language', async () => {
    window.history.replaceState({}, '', '/?hotel=azure-bay-demo');
    render(<App />);

    expect(
      await screen.findByRole('heading', { name: 'Welcome to Azure Bay (Demo)' })
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(document.documentElement.lang).toBe('en');
      expect(document.documentElement.style.getPropertyValue('--theme-primary-rgb')).toBe(
        '45 212 191'
      );
    });
  });
});
