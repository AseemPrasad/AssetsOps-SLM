import {
  TelemetryPoint,
  AnomalyRecord,
  SEOObject,
  InvestigationResult,
  AuditLogRecord,
  SystemHealth,
  FleetDevice,
  UserRole
} from '../types';

const API_BASE = '/api/v1';

let authToken: string | null = null;

export const setAuthToken = (token: string) => {
  authToken = token;
};

const getHeaders = () => {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }
  return headers;
};

export const api = {
  async login(username: string, role: UserRole = "OPERATOR"): Promise<string> {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password: 'password123', role })
    });
    if (!res.ok) {
      // try token endpoint
      const form = new URLSearchParams();
      form.append('username', username);
      form.append('password', 'password123');
      const tokenRes = await fetch(`${API_BASE}/auth/token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: form.toString()
      });
      const data = await tokenRes.json();
      setAuthToken(data.access_token);
      return data.access_token;
    }
    const data = await res.json();
    setAuthToken(data.access_token);
    return data.access_token;
  },

  async getLatestTelemetry(equipmentId: string = "PUMP-101"): Promise<TelemetryPoint[]> {
    const res = await fetch(`${API_BASE}/telemetry/latest?equipment_id=${equipmentId}`, { headers: getHeaders() });
    if (!res.ok) return [];
    return res.json();
  },

  async stepSimulator(equipmentId: string = "PUMP-101"): Promise<any> {
    const res = await fetch(`${API_BASE}/telemetry/simulator/step?equipment_id=${equipmentId}`, {
      method: 'POST',
      headers: getHeaders()
    });
    return res.json();
  },

  async setSimulatorAnomaly(equipmentId: string, anomalyType: string | null): Promise<any> {
    const res = await fetch(`${API_BASE}/telemetry/simulator/anomaly`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ equipment_id: equipmentId, anomaly_type: anomalyType })
    });
    return res.json();
  },

  async getAnomalies(equipmentId?: string): Promise<AnomalyRecord[]> {
    const url = equipmentId ? `${API_BASE}/anomalies/list?equipment_id=${equipmentId}` : `${API_BASE}/anomalies/list`;
    const res = await fetch(url, { headers: getHeaders() });
    if (!res.ok) return [];
    return res.json();
  },

  async buildSEO(anomalyId: string): Promise<SEOObject> {
    const res = await fetch(`${API_BASE}/evidence/build?anomaly_id=${anomalyId}`, {
      method: 'POST',
      headers: getHeaders()
    });
    return res.json();
  },

  async runInvestigation(userQuery: string, equipmentId: string, evidenceId?: string): Promise<InvestigationResult> {
    const res = await fetch(`${API_BASE}/investigate`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ user_query: userQuery, equipment_id: equipmentId, evidence_id: evidenceId })
    });
    return res.json();
  },

  async getAuditLogs(): Promise<AuditLogRecord[]> {
    const res = await fetch(`${API_BASE}/audit/logs`, { headers: getHeaders() });
    if (!res.ok) return [];
    return res.json();
  },

  async verifyAuditChain(): Promise<any> {
    const res = await fetch(`${API_BASE}/audit/verify`, { headers: getHeaders() });
    return res.json();
  },

  async submitFeedback(investigationId: string, evidenceId: string, rating: number, thumbsUp: boolean, commentary?: string): Promise<any> {
    const res = await fetch(`${API_BASE}/feedback/submit`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ investigation_id: investigationId, evidence_id: evidenceId, rating, thumbs_up: thumbsUp, commentary })
    });
    return res.json();
  },

  async getFleetDevices(): Promise<FleetDevice[]> {
    const res = await fetch(`${API_BASE}/fleet/devices`, { headers: getHeaders() });
    if (!res.ok) return [];
    return res.json();
  },

  async getHealth(): Promise<SystemHealth> {
    const res = await fetch(`${API_BASE}/health`, { headers: getHeaders() });
    return res.json();
  }
};
