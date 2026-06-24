import axios from 'axios';
import type { ScanResponse } from './types';

export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const api = {
  async scanCode(code: string, language: string): Promise<ScanResponse> {
    const { data } = await axios.post<ScanResponse>(`${API_BASE}/scan`, {
      code,
      language,
    });
    return data;
  },

  async scanGithub(url: string, language: string): Promise<ScanResponse> {
    const { data } = await axios.post<ScanResponse>(`${API_BASE}/scan/github`, {
      url,
      language,
    });
    return data;
  },

  async getReport(reportId: string): Promise<ScanResponse> {
    const { data } = await axios.get<ScanResponse>(`${API_BASE}/reports/${reportId}`);
    return data;
  },

  async scanFile(file: File): Promise<ScanResponse> {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await axios.post<ScanResponse>(`${API_BASE}/scan/file`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },

  async health(): Promise<boolean> {
    try {
      await axios.get(`${API_BASE}/health`);
      return true;
    } catch {
      return false;
    }
  },
};
