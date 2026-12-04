const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
const TOKEN_KEY = 'verdiva_access_token';

let unauthorizedHandler = null;

/** Chamado quando uma requisição autenticada recebe 401 (token expirado/inválido). */
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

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

async function request(path, { method = 'GET', body, authenticated = false, token } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  // `token` explícito (redefinição de senha) não passa pelo tratamento de sessão expirada.
  const bearer = token || (authenticated ? getAccessToken() : null);
  if (bearer) headers.Authorization = `Bearer ${bearer}`;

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
    if (authenticated && response.status === 401 && unauthorizedHandler) unauthorizedHandler();
    const error = new Error(data.erro || data.message || `A API respondeu com erro (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return data;
}

/* ---------- autenticação ---------- */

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

/** Valida os dados do cadastro e envia o código (PIN) de 6 dígitos para o e-mail informado. */
export function pedirCodigoCadastro(payload) {
  const route = payload.tipo_usuario === 'cliente' ? 'cliente' : 'nutricionista';
  const { tipo_usuario: _tipoUsuario, ...userData } = payload;
  return request(`/auth/cadastro/${route}/codigo`, { method: 'POST', body: userData });
}

/** Cria a conta; o payload leva `codigo`, o PIN recebido por e-mail. */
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

/* ---------- dados da própria conta (cliente ou profissional) ---------- */

export function obterMinhaConta() {
  return request('/conta', { authenticated: true });
}

/** Envia só os campos editáveis; para trocar o e-mail, inclua senha_atual. */
export function salvarMinhaConta(dados) {
  return request('/conta', { method: 'PATCH', body: dados, authenticated: true });
}

/** Foto do avatar como data URL ("data:image/jpeg;base64,...") ou null. */
export async function obterMinhaFoto() {
  return (await request('/conta/foto', { authenticated: true })).foto;
}

export async function salvarMinhaFoto(dataUrl) {
  return (await request('/conta/foto', { method: 'PUT', body: { imagem: dataUrl }, authenticated: true })).foto;
}

export function removerMinhaFoto() {
  return request('/conta/foto', { method: 'DELETE', authenticated: true });
}

/** Exclui a conta logada e os dados dela (pede a senha e a palavra EXCLUIR). */
export function excluirMinhaConta(senha, confirmacao) {
  return request('/conta/excluir', { method: 'POST', body: { senha, confirmacao }, authenticated: true });
}

/* ---------- recuperação de senha ---------- */

export function pedirCodigoRecuperacao({ email, tipoUsuario }) {
  return request('/auth/senha/esqueci', { method: 'POST', body: { email, tipo_usuario: tipoUsuario } });
}

/** Troca o código do e-mail por um token de redefinição (fica só em memória, nunca no storage). */
export async function verificarCodigoRecuperacao({ email, tipoUsuario, codigo }) {
  const result = await request('/auth/senha/verificar', {
    method: 'POST',
    body: { email, tipo_usuario: tipoUsuario, codigo },
  });
  return { token: result.token_redefinicao, tipoUsuario: result.tipo_usuario };
}

export function redefinirSenha(tokenRedefinicao, novaSenha) {
  return request('/auth/senha/redefinir', {
    method: 'POST',
    body: { nova_senha: novaSenha },
    token: tokenRedefinicao,
  });
}

/* ---------- vínculo cliente e nutricionista ---------- */

/** Nutricionista com esse CRN (aceita "crn3 12345", "CRN-3/12345"...) ou null se não houver. */
export async function buscarNutricionistaPorCrn(crn) {
  const { nutricionistas } = await request(`/nutricionistas?crn=${encodeURIComponent(crn)}`);
  return nutricionistas[0] ?? null;
}

/** Vincula pelo CRN (nunca pelo ID); null remove o vínculo. */
export function vincularNutricionista(crn) {
  return request('/cliente/nutricionista', {
    method: 'PATCH',
    body: { crn },
    authenticated: true,
  });
}

/* ---------- área do profissional ---------- */

export function obterResumo() {
  return request('/profissional/resumo', { authenticated: true });
}

export async function listarClientes(busca = '') {
  const consulta = busca ? `?q=${encodeURIComponent(busca)}` : '';
  return (await request(`/profissional/clientes${consulta}`, { authenticated: true })).clientes;
}

/** Fotos de avatar dos clientes do profissional: { "<id>": dataUrl }. Cliente sem foto não vem. */
export async function obterFotosClientes(ids) {
  if (!ids.length) return {};
  return (await request(`/profissional/clientes/fotos?ids=${ids.join(',')}`, { authenticated: true })).fotos;
}

/* Meta diária de água: o profissional define; o cliente vê na tela inicial. */
/** { meta: { litros, atualizado_em } | null, limites: { minimo, maximo } } */
export function obterMetaAguaCliente(idCliente) {
  return request(`/profissional/clientes/${idCliente}/meta-agua`, { authenticated: true });
}

/** litros: número (ex.: 2.5) ou null para remover a meta. */
export function salvarMetaAguaCliente(idCliente, litros) {
  return request(`/profissional/clientes/${idCliente}/meta-agua`, { method: 'PUT', body: { litros }, authenticated: true });
}

export async function obterMinhaMetaAgua() {
  return (await request('/cliente/meta-agua', { authenticated: true })).meta;
}

export function obterCliente(id) {
  return request(`/profissional/clientes/${id}`, { authenticated: true });
}

export async function listarAnamneses(idCliente) {
  return (await request(`/profissional/clientes/${idCliente}/anamnese`, { authenticated: true })).anamneses;
}

/** Cadastra um cliente já vinculado ao profissional: { ...dados pessoais, avaliacao: {...}, anamnese: {...} }. */
export function cadastrarClienteProfissional(dados) {
  return request('/profissional/clientes', { method: 'POST', body: dados, authenticated: true });
}

/* Vínculo com cliente que já tem conta: o cliente recebe um código por e-mail e o repassa ao profissional. */
export function solicitarVinculoCliente(email) {
  return request('/profissional/clientes/vincular/solicitar', { method: 'POST', body: { email }, authenticated: true });
}

export function confirmarVinculoCliente(email, codigo) {
  return request('/profissional/clientes/vincular/confirmar', {
    method: 'POST',
    body: { email, codigo },
    authenticated: true,
  });
}

export async function listarAvaliacoes(idCliente) {
  return (await request(`/profissional/clientes/${idCliente}/avaliacoes`, { authenticated: true })).avaliacoes;
}

export function salvarAvaliacao(idCliente, dados) {
  return request(`/profissional/clientes/${idCliente}/avaliacoes`, {
    method: 'POST',
    body: dados,
    authenticated: true,
  });
}

/* ---------- base de alimentos (TACO e alimentos próprios) ---------- */

export function buscarAlimentos({ q = '', categoria = '', pagina = 1 } = {}) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (categoria) params.set('categoria', categoria);
  if (pagina > 1) params.set('pagina', String(pagina));
  return request(`/alimentos?${params}`, { authenticated: true });
}

export function obterAlimento(id) {
  return request(`/alimentos/${id}`, { authenticated: true });
}

export async function listarCategoriasAlimentos() {
  return (await request('/alimentos/categorias', { authenticated: true })).categorias;
}

export async function listarNutrientesCadastro() {
  return (await request('/alimentos/nutrientes', { authenticated: true })).nutrientes;
}

export function cadastrarAlimento(dados) {
  return request('/alimentos', { method: 'POST', body: dados, authenticated: true });
}

export function cadastrarMedidaCaseira(idAlimento, dados) {
  return request(`/alimentos/${idAlimento}/medidas`, { method: 'POST', body: dados, authenticated: true });
}

/* ---------- plano alimentar ---------- */

export async function listarMeusPlanos() {
  return (await request('/profissional/planos', { authenticated: true })).planos;
}

export async function listarPlanosDoCliente(idCliente) {
  return (await request(`/profissional/clientes/${idCliente}/planos`, { authenticated: true })).planos;
}

export function obterPlano(idPlano) {
  return request(`/profissional/planos/${idPlano}`, { authenticated: true });
}

export function criarPlano(idCliente, dados) {
  return request(`/profissional/clientes/${idCliente}/planos`, { method: 'POST', body: dados, authenticated: true });
}

export function editarPlano(idPlano, dados) {
  return request(`/profissional/planos/${idPlano}`, { method: 'PUT', body: dados, authenticated: true });
}

export function mudarStatusPlano(idPlano, status) {
  return request(`/profissional/planos/${idPlano}/status`, { method: 'POST', body: { status }, authenticated: true });
}

/** Histórico de avaliações corporais do cliente logado, da mais recente para a mais antiga. */
export async function listarMinhasAvaliacoes() {
  return (await request('/cliente/avaliacoes', { authenticated: true })).avaliacoes;
}

/** Anamnese mais recente do cliente logado (sem as observações do profissional) e o total de registros. */
export function obterMinhaAnamnese() {
  return request('/cliente/anamnese', { authenticated: true });
}

export async function obterMeuPlano() {
  return (await request('/cliente/plano', { authenticated: true })).plano;
}

/* ---------- refeições registradas pelo cliente ---------- */

export function obterMeuDiario(data) {
  return request(`/cliente/refeicoes${data ? `?data=${data}` : ''}`, { authenticated: true });
}

/** Envia a foto (data URL já reduzida) para a IA. Devolve { itens, analise, aviso }; nada é salvo. */
export function analisarFotoRefeicao(imagem) {
  return request('/cliente/refeicoes/analisar-foto', { method: 'POST', body: { imagem }, authenticated: true });
}

export function registrarRefeicao(dados) {
  return request('/cliente/refeicoes', { method: 'POST', body: dados, authenticated: true });
}

export function apagarRefeicao(idRefeicao) {
  return request(`/cliente/refeicoes/${idRefeicao}`, { method: 'DELETE', authenticated: true });
}

/** Foto (data URL) que o cliente enviou junto com uma refeição feita por IA. */
export async function obterFotoMinhaRefeicao(idRefeicao) {
  return (await request(`/cliente/refeicoes/${idRefeicao}/foto`, { authenticated: true })).foto;
}

export async function obterFotoRefeicaoDoCliente(idCliente, idRefeicao) {
  return (await request(`/profissional/clientes/${idCliente}/refeicoes/${idRefeicao}/foto`, { authenticated: true })).foto;
}

export function obterDiarioDoCliente(idCliente, data) {
  return request(`/profissional/clientes/${idCliente}/refeicoes${data ? `?data=${data}` : ''}`, { authenticated: true });
}

export function salvarAnamnese(idCliente, dados) {
  return request(`/profissional/clientes/${idCliente}/anamnese`, {
    method: 'POST',
    body: dados,
    authenticated: true,
  });
}
