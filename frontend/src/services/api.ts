import axios from 'axios';
import type {
  ChatApiResponse,
  HealthResponse,
  HotelConfig,
  HotelSummary,
  SessionHistoryResponse,
  SupportedLanguage,
} from '../types/hotel';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

export async function fetchHotels(): Promise<HotelSummary[]> {
  const { data } = await apiClient.get<HotelSummary[]>('/api/hotels');
  return data;
}

export async function fetchHotelConfig(identifier: string): Promise<HotelConfig> {
  const { data } = await apiClient.get<HotelConfig>(
    `/api/hotels/${encodeURIComponent(identifier)}`
  );
  return data;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>('/api/health');
  return data;
}

export async function sendChatMessage(params: {
  hotelId: string;
  message: string;
  sessionId?: string | null;
  language: SupportedLanguage;
}): Promise<ChatApiResponse> {
  const { data } = await apiClient.post<ChatApiResponse>('/api/chat', {
    hotel_id: params.hotelId,
    message: params.message,
    session_id: params.sessionId ?? undefined,
    language: params.language,
  });
  return data;
}

export async function fetchSessionHistory(
  hotelId: string,
  sessionId: string
): Promise<SessionHistoryResponse> {
  const { data } = await apiClient.get<SessionHistoryResponse>(
    `/api/hotels/${encodeURIComponent(hotelId)}/sessions/${encodeURIComponent(sessionId)}`
  );
  return data;
}

export async function clearSessionHistory(
  hotelId: string,
  sessionId: string
): Promise<void> {
  await apiClient.delete(
    `/api/hotels/${encodeURIComponent(hotelId)}/sessions/${encodeURIComponent(sessionId)}`
  );
}
