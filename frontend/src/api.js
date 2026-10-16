const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
const TOKEN_KEY = 'verdiva_access_token';

export function getAccessToken() {
  return window.localStorage.getItem(TOKEN_KEY) || window.sessionStorage.getItem(TOKEN_KEY);
}

function saveAccessToken(token, rememberMe) {
  clearAccessToken();
  const storage = rememberMe ? window.localStorage : window.sessionStorage;
  storage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.sessionStorage.removeItem(TOKEN_KEY);
}

async function request(path, { method = 'GET', body, authenticated = false } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  if (authenticated) {
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new Error('Não foi possível conectar à API. Confira se o Flask está em execução.');
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.erro || data.message || `A API respondeu com erro (${response.status}).`);
  }
  return data;
}

export async function signIn({ email, senha, tipoUsuario, rememberMe }) {
  const result = await request('/auth/login', {
    method: 'POST',
    body: { email, senha, tipo_usuario: tipoUsuario },
  });

  saveAccessToken(result.access_token, rememberMe);
  try {
    return await getCurrentUser();
  } catch (error) {
    clearAccessToken();
    throw error;
  }
}

export function registerUser(payload) {
  const route = payload.tipo_usuario === 'cliente' ? 'cliente' : 'nutricionista';
  const { tipo_usuario: _tipoUsuario, ...userData } = payload;
  return request(`/auth/cadastro/${route}`, { method: 'POST', body: userData });
}

export function getCurrentUser() {
  return request('/auth/me', { authenticated: true });
}

export async function signOut() {
  try {
    if (getAccessToken()) {
      await request('/auth/logout', { method: 'POST', authenticated: true });
    }
  } finally {
    // O endpoint atual não mantém blocklist; remover aqui encerra a sessão no navegador.
    clearAccessToken();
  }
}
