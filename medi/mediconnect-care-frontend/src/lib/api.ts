/**
 * API Service for MediConnect
 * Connects React frontend to FastAPI backend at localhost:8000
 */

const API_BASE_URL = 'http://localhost:8000';

const getAuthToken = (): string | null => {
  return localStorage.getItem('access_token');
};

export const setAuthToken = (token: string) => {
  localStorage.setItem('access_token', token);
};

export const removeAuthToken = () => {
  localStorage.removeItem('access_token');
};

export const handleApiError = (error: unknown): string => {
  if (error instanceof Error) return error.message;
  if (typeof error === 'string') return error;
  return 'An unexpected error occurred';
};

const apiRequest = async (endpoint: string, options: RequestInit = {}) => {
  const token = getAuthToken();
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const response = await fetch(`${API_BASE_URL}${endpoint}`, { ...options, headers });
  if (!response.ok) {
    let errorMessage: string;
    try {
      const errorBody = await response.json();
      // Extract a string message — be defensive about every path
      const candidates = [
        errorBody.message,
        errorBody.detail?.message,
        typeof errorBody.detail === 'string' ? errorBody.detail : null,
        errorBody.error?.message,
      ];
      const found = candidates.find((c) => typeof c === 'string' && c.length > 0);
      errorMessage = found || `HTTP ${response.status}: ${response.statusText}`;
    } catch {
      errorMessage = `HTTP ${response.status}: ${response.statusText}`;
    }
    
    // Global 401 handler
    if (response.status === 401) {
      removeAuthToken();
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new Event('auth:unauthorized'));
      }
    }
    
    throw new Error(errorMessage);
  }
  return response.json();
};

export const authAPI = {
  register: async (data: { email: string; password: string; full_name: string; role: string; phone?: string }) => {
    return apiRequest('/api/auth/register', { method: 'POST', body: JSON.stringify(data) });
  },
  login: async (email: string, password: string) => {
    const response = await apiRequest('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
    if (response.access_token) setAuthToken(response.access_token);
    return response;
  },
  logout: () => { removeAuthToken(); },
  getCurrentUser: async () => {
    const res = await apiRequest('/api/auth/me');
    return res.user ? res.user : res;
  },
};

export const doctorsAPI = {
  list: async (limit: number = 100, offset: number = 0) => apiRequest(`/api/doctors/list?limit=${limit}&offset=${offset}`),
  getById: async (id: string) => apiRequest(`/api/doctors/${id}`),
  // Backend route: GET /api/doctors/{id}/slots  (NOT /availability)
  getAvailability: async (doctorId: string, date?: string) => {
    const params = date ? `?date=${date}` : '';
    return apiRequest(`/api/doctors/${doctorId}/slots${params}`);
  },
  getMySlots: async (doctorId: string) => {
    return apiRequest(`/api/doctors/${doctorId}/slots?include_unavailable=true`);
  },
  addSlot: async (doctorId: string, data: { available_date: string; time_slot: string; max_appointments?: number }) => {
    return apiRequest(`/api/doctors/${doctorId}/slots`, { method: 'POST', body: JSON.stringify(data) });
  },
  updateAvailability: async (doctorId: string, slots: Array<{ id: string; is_available: boolean; max_appointments?: number }>) => {
    return apiRequest(`/api/doctors/${doctorId}/availability`, { method: 'PUT', body: JSON.stringify({ slots }) });
  },
};

export const appointmentsAPI = {
  // Backend route: POST /api/appointments  (no /book suffix)
  book: async (data: { doctor_id: string; availability_slot_id: string; consultation_type: string; reason: string }) => {
    return apiRequest('/api/appointments', { method: 'POST', body: JSON.stringify(data) });
  },
  // Returns { appointments: [], total_count, has_more } — use .appointments to get the array
  myAppointments: async () => apiRequest('/api/appointments/upcoming'),
  getById: async (id: string) => apiRequest(`/api/appointments/${id}`),
  // Backend route: PUT /{id}/cancel  (NOT POST)
  cancel: async (id: string, cancellation_reason: string = 'Cancelled by user') => {
    return apiRequest(`/api/appointments/${id}/cancel`, { method: 'PUT', body: JSON.stringify({ cancellation_reason }) });
  },
  // Backend route: PUT /{id}/complete
  complete: async (id: string, data: { consultation_notes?: string; diagnosis?: string; follow_up_required?: boolean; follow_up_date?: string; follow_up_notes?: string }) => {
    return apiRequest(`/api/appointments/${id}/complete`, { method: 'PUT', body: JSON.stringify(data) });
  },
  updateMeeting: async (id: string, data: { time_slot?: string; meeting_url?: string }) => {
    return apiRequest(`/api/appointments/${id}/meeting`, { method: 'PUT', body: JSON.stringify(data) });
  },
};

export const pharmacyAPI = {
  listMedicines: async (params?: { search?: string; category?: string; requires_prescription?: boolean; in_stock_only?: boolean; limit?: number; offset?: number }) => {
    const qs = params ? '?' + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)])).toString() : '';
    return apiRequest(`/api/medicines${qs}`);
  },
  // Actual orders table: patient_id, total_amount, status, delivery_address, delivery_phone, delivery_date, notes
  placeOrder: async (data: { items: Array<{ medicine_id: string; quantity: number }>; delivery_address: string; delivery_phone?: string; notes?: string }) => {
    return apiRequest('/api/orders', { method: 'POST', body: JSON.stringify(data) });
  },
  myOrders: async () => apiRequest('/api/orders'),
  checkout: async (data: any) => {
    return apiRequest('/api/pharmacy/checkout', { method: 'POST', body: JSON.stringify(data) });
  },
};

export const aiAPI = {
  /**
   * Backend SymptomCheckRequest requires:
   *   symptoms: string[]  — array (NOT a single joined string)
   *   duration: string    — e.g. "2 days"
   *   severity: number    — 1-10
   */
  symptomCheck: async (data: { symptoms: string[]; duration: string; severity: number; session_id?: string; patient_context?: string; language?: string }) => {
    return apiRequest('/api/ai/symptom-check', { method: 'POST', body: JSON.stringify(data) });
  },
  riskPredict: async (healthData: { age: number; systolic_bp: number; diastolic_bp: number; blood_sugar: number; bmi: number; smoker: boolean; family_history: boolean }) => {
    return apiRequest('/api/ai/risk-predict', { method: 'POST', body: JSON.stringify(healthData) });
  },
};

export const consultAPI = {
  createPrescription: async (appointmentId: string, data: { medications: any[]; instructions: string; diagnosis: string; notes: string; valid_until?: string }) => {
    return apiRequest(`/api/consult/${appointmentId}/prescription`, {
      method: 'POST',
      body: JSON.stringify(data)
    });
  },
  getPatientPrescriptions: async (patientId: string) => {
    return apiRequest(`/api/consult/patient/${patientId}/prescriptions`);
  }
};

export const emergencyAPI = {
  trigger: async () => apiRequest('/api/emergency/trigger', { method: 'POST' }),
  getStatus: async (incidentId: string) => apiRequest(`/api/emergency/${incidentId}/status`),
  nearbyAmbulances: async (latitude: number, longitude: number) => apiRequest(`/api/nearby/ambulances?latitude=${latitude}&longitude=${longitude}`),
  nearbyHospitals: async (latitude: number, longitude: number) => apiRequest(`/api/nearby/hospitals?latitude=${latitude}&longitude=${longitude}`),
  resolve: async (incidentId: string) => apiRequest(`/api/emergency/${incidentId}/resolve`, { method: 'POST' }),
};

export const recordsAPI = {
  // Backend route: GET /api/records/{patientId}  (no /patient/ prefix)
  list: async (patientId: string) => apiRequest(`/api/records/${patientId}`),
  create: async (patientId: string, data: { record_type: string; title: string; summary: string; findings?: string; recommendations?: string }) => {
    return apiRequest(`/api/records/${patientId}/create`, { method: 'POST', body: JSON.stringify(data) });
  },
  getById: async (patientId: string, recordId: string) => apiRequest(`/api/records/${patientId}/${recordId}`),
};

export const cartAPI = {
  get: async () => apiRequest('/api/cart'),
  updateItem: async (medicine_id: string, quantity: number) => apiRequest('/api/cart/items', { method: 'POST', body: JSON.stringify({ medicine_id, quantity }) }),
  removeItem: async (medicine_id: string) => apiRequest(`/api/cart/items/${medicine_id}`, { method: 'DELETE' }),
  checkout: async (data: { delivery_address: string; delivery_phone?: string; notes?: string }) => apiRequest('/api/cart/checkout', { method: 'POST', body: JSON.stringify(data) })
};

export const addressesAPI = {
  list: async (userId: string) => apiRequest(`/api/patients/${userId}/addresses`),
  add: async (userId: string, data: any) => apiRequest(`/api/patients/${userId}/addresses`, { method: 'POST', body: JSON.stringify(data) }),
  update: async (userId: string, addressId: string, data: any) => apiRequest(`/api/patients/${userId}/addresses/${addressId}`, { method: 'PUT', body: JSON.stringify(data) }),
  delete: async (userId: string, addressId: string) => apiRequest(`/api/patients/${userId}/addresses/${addressId}`, { method: 'DELETE' })
};

export const notificationsAPI = {
  list: async () => apiRequest('/api/notifications'),
  markAsRead: async (id: string) => apiRequest(`/api/notifications/${id}/read`, { method: 'PUT' }),
  markAllAsRead: async () => apiRequest('/api/notifications/read-all', { method: 'PUT' }),
};

export const adminAPI = {
  getDashboard: async () => apiRequest('/api/admin/dashboard'),
  getUsers: async (limit: number = 50, offset: number = 0) => apiRequest(`/api/admin/users?limit=${limit}&offset=${offset}`),
  addDoctor: async (data: any) => apiRequest('/api/admin/doctors', { method: 'POST', body: JSON.stringify(data) })
};

export default { auth: authAPI, doctors: doctorsAPI, appointments: appointmentsAPI, pharmacy: pharmacyAPI, ai: aiAPI, emergency: emergencyAPI, records: recordsAPI, cart: cartAPI, addresses: addressesAPI, notifications: notificationsAPI, consult: consultAPI, admin: adminAPI };
