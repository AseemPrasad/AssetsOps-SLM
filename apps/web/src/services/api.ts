import { SystemHealth } from '../types';

const API_BASE = '/api/v1';

export const api = {
  async getHealth(): Promise<SystemHealth> {
    const res = await fetch(`${API_BASE}/health`);
    return res.json();
  }
};
