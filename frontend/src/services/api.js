const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

let authToken = localStorage.getItem('twiggy_genie_token') || '';

export const setAuthToken = (token) => {
  authToken = token;
  localStorage.setItem('twiggy_genie_token', token);
};

export const getAuthToken = () => authToken;

export const apiFetch = async (endpoint, options = {}) => {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {})
  };

  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers
  });

  if (!response.ok) {
    const errData = await response.json().catch(() => ({ detail: 'API Request failed' }));
    throw new Error(errData.detail || `Request failed with status ${response.status}`);
  }

  return response.json();
};

export const evalAuth = async (profileData = {}) => {
  const data = await apiFetch('/api/eval/token', {
    method: 'POST',
    body: JSON.stringify({
      diet: profileData.diet || 'veg',
      allergens: profileData.allergens || [],
      city: profileData.city || 'Bengaluru',
      budget: profileData.budget || 500
    })
  });
  setAuthToken(data.token);
  return data.token;
};

export const sendChatMessage = async (message, conversationId = null) => {
  if (!authToken) {
    await evalAuth();
  }
  return apiFetch('/api/chat/message', {
    method: 'POST',
    body: JSON.stringify({ message, conversation_id: conversationId })
  });
};

export const sendChatMessageStream = async (message, conversationId = null, onEvent = () => {}) => {
  if (!authToken) await evalAuth();

  const response = await fetch(`${API_BASE}/api/chat/message/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${authToken}`
    },
    body: JSON.stringify({ message, conversation_id: conversationId })
  });

  if (!response.ok) {
    const errorText = await response.text();
    let errorMessage = errorText;
    try {
      errorMessage = JSON.parse(errorText).detail || errorText;
    } catch {
      // Keep the response text when the server did not return JSON.
    }
    throw new Error(errorMessage || `Request failed with status ${response.status}`);
  }

  if (!response.body) throw new Error('Streaming response is unavailable in this browser.');

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let completion = null;

  const consumeFrame = (frame) => {
    const dataLine = frame.split(/\r?\n/).find(line => line.startsWith('data:'));
    if (!dataLine) return;
    const event = JSON.parse(dataLine.slice(5).trim());
    if (event.type === 'error') throw new Error(event.message || 'Chat request failed.');
    if (event.type === 'complete') completion = event;
    onEvent(event);
  };

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop() || '';
    frames.forEach(consumeFrame);
    if (done) break;
  }
  if (buffer.trim()) consumeFrame(buffer);
  if (!completion) throw new Error('Chat stream ended without a completion event.');
  return completion;
};

export const fetchCart = async () => {
  if (!authToken) await evalAuth();
  return apiFetch('/api/cart');
};

export const updateCartItem = async (action, dishId, quantity = 1) => {
  return apiFetch('/api/cart/items', {
    method: 'POST',
    body: JSON.stringify({ action, dish_id: dishId, quantity })
  });
};

export const previewOrderApi = async () => {
  return apiFetch('/api/orders/preview', { method: 'POST' });
};

export const placeOrderApi = async (confirmationId, highValueConfirm = false) => {
  return apiFetch('/api/orders', {
    method: 'POST',
    body: JSON.stringify({ confirmation_id: confirmationId, high_value_confirm: highValueConfirm })
  });
};

export const searchRestaurantsApi = async (query = '') => {
  return apiFetch(`/api/restaurants/search?query=${encodeURIComponent(query)}`);
};

export const getSecurityEventsApi = async () => {
  if (!authToken) await evalAuth();
  return apiFetch('/api/safety/events');
};

export const getSafetyScanApi = async () => {
  if (!authToken) await evalAuth();
  return apiFetch('/api/safety/scan');
};

export const getMcpToolsApi = async () => {
  if (!authToken) await evalAuth();
  return apiFetch('/api/safety/mcp-tools');
};
