import { useRef, useState } from 'react';
import { buscarNutricionistaPorCrn } from './api.js';
import { useAuth } from './context.jsx';

/**
 * Campo "CRN do seu nutricionista": é a ÚNICA forma de o cliente achar um profissional (não há lista
 * pública). Fica dentro de outros formulários, por isso Enter e o botão buscam em vez de enviar o
 * formulário. Chama onEncontrar(nutricionista) ao achar e onEncontrar(null) quando a escolha deixa
 * de valer (CRN não encontrado ou alterado depois da busca).
 */
export function BuscaCrn({ onEncontrar, id = 'busca-crn', rotulo = 'CRN do seu nutricionista', dica = '' }) {
  const [crn, setCrn] = useState('');
  const [estado, setEstado] = useState({ buscando: false, erro: '', achado: null });

  async function buscar() {
    if (!crn.trim()) return;
    setEstado({ buscando: true, erro: '', achado: null });
    try {
      const nutricionista = await buscarNutricionistaPorCrn(crn.trim());
      if (!nutricionista) {
        setEstado({ buscando: false, erro: 'Nenhum nutricionista com esse CRN está cadastrado na Verdiva.', achado: null });
        onEncontrar(null);
        return;
      }
      setEstado({ buscando: false, erro: '', achado: nutricionista });
      onEncontrar(nutricionista);
    } catch (requestError) {
      setEstado({ buscando: false, erro: requestError.message, achado: null });
      onEncontrar(null);
    }
  }

  return (
    <div className="field">
      <label htmlFor={id}>{rotulo}</label>
      <div style={{ display: 'flex', gap: 8 }}>
        <input
          id={id}
          placeholder="CRN-3/12345"
          maxLength="20"
          value={crn}
          onChange={(event) => {
            setCrn(event.target.value);
            if (estado.achado) { // mudou o CRN depois de achar: a escolha anterior não vale mais
              setEstado({ buscando: false, erro: '', achado: null });
              onEncontrar(null);
            }
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              buscar();
            }
          }}
        />
        <button className="btn btn-outline btn-inline" type="button" onClick={buscar} disabled={estado.buscando || !crn.trim()}>
          {estado.buscando ? 'Buscando…' : 'Buscar'}
        </button>
      </div>
      {estado.erro && <p className="form-message error" role="alert" style={{ marginTop: 8 }}>{estado.erro}</p>}
      {estado.achado && (
        <p className="form-message success" role="status" style={{ marginTop: 8 }}>
          Encontrado: <strong>{estado.achado.nome}</strong> · {estado.achado.crn}. Ele já ficou selecionado.
        </p>
      )}
      {dica && !estado.achado && <p className="field-hint">{dica}</p>}
    </div>
  );
}

export function Brand() {
  return (
    <div className="brand">
      <svg className="brand-mark" fill="none" viewBox="0 0 40 40" aria-hidden="true">
        <path d="M20 3C11 3 4 12 4 22c0 10 8 15 16 15s16-5 16-15C36 12 29 3 20 3Z" fill="#C99A3E" />
        <path d="M20 9v26M11 15c5 3 8 8 9 14M29 15c-5 3-8 8-9 14" stroke="#0E2A20" strokeWidth="1.8" />
      </svg>
      <span className="brand-name">Verdiva</span>
    </div>
  );
}

/** Avatar: a foto do usuário, ou o ícone (silhueta) enquanto não houver foto. */
export function Avatar({ className = '', foto = null }) {
  if (foto) {
    return (
      <span className={`avatar avatar-foto ${className}`.trim()} aria-hidden="true">
        <img src={foto} alt="" />
      </span>
    );
  }
  return (
    <span className={`avatar avatar-icon ${className}`.trim()} aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="currentColor">
        <circle cx="12" cy="8.5" r="4" />
        <path d="M4 20.5c0-4.1 3.6-6.5 8-6.5s8 2.4 8 6.5c0 .3-.2.5-.5.5h-15a.5.5 0 0 1-.5-.5Z" />
      </svg>
    </span>
  );
}

/** Botão ☰ que abre/fecha o menu em telas pequenas (no computador ele fica escondido pelo CSS). */
export function BotaoMenu({ aberto, onClick, controla }) {
  return (
    <button className="menu-toggle" type="button" aria-expanded={aberto} aria-controls={controla} aria-label={aberto ? 'Fechar menu' : 'Abrir menu'} onClick={onClick}>
      <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        {aberto ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
      </svg>
    </button>
  );
}

/** Botão "Sair" que pede confirmação antes de encerrar a sessão. */
export function BotaoSair({ className = 'logout' }) {
  const { onLogout } = useAuth();
  const dialogo = useRef(null);
  const fechar = () => dialogo.current.close();

  return (
    <>
      <button className={className} type="button" onClick={() => dialogo.current.showModal()}>Sair</button>
      {/* Clique fora da caixa (no fundo escurecido) também cancela. */}
      <dialog ref={dialogo} className="confirm-dialog" aria-labelledby="confirmar-sair" onClick={(event) => { if (event.target === event.currentTarget) fechar(); }}>
        <div className="confirm-box">
          <h3 id="confirmar-sair">Deseja sair?</h3>
          <p>Você precisará entrar novamente para acessar sua conta.</p>
          <div className="confirm-actions">
            <button className="btn btn-outline" type="button" onClick={fechar} autoFocus>Cancelar</button>
            <button className="btn btn-primary btn-inline" type="button" onClick={() => { fechar(); onLogout(); }}>Sair</button>
          </div>
        </div>
      </dialog>
    </>
  );
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="empty-state">
      <div className="empty-icon" aria-hidden="true">•</div>
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  );
}

export function Loading({ children = 'Carregando…' }) {
  return <p className="notice" role="status">{children}</p>;
}

export function ErrorMessage({ children }) {
  return children ? <p className="form-message error" role="alert">{children}</p> : null;
}

export function formatarDataHora(iso) {
  if (!iso) return '';
  // A API manda data/hora em UTC (+00:00); mostra no horário de Brasília, como formatarData.
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo' });
}

export function formatarData(iso) {
  if (!iso) return '';
  // "AAAA-MM-DD" sozinho seria lido como meia-noite UTC (o dia anterior no Brasil).
  const soData = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (soData) return `${soData[3]}/${soData[2]}/${soData[1]}`;
  // Data/hora com fuso (ex.: "2026-11-11T01:30:00+00:00"): mostra o dia no horário de Brasília,
  // não no fuso do navegador nem em UTC (01:30 UTC ainda é dia 10 em Brasília).
  return new Date(iso).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo' });
}

// Mantém só os dígitos do CPF e formata como 000.000.000-00 enquanto digita.
/** Só os dígitos do telefone (DDD + número, até 11), sem o +55 da máscara. */
export function digitosTelefone(valor) {
  let texto = String(valor ?? '').trim();
  if (texto.startsWith('+55')) texto = texto.slice(3);
  let digitos = texto.replace(/\D/g, '');
  if (digitos.length > 11 && digitos.startsWith('55')) digitos = digitos.slice(2); // 55 colado, sem o "+"
  return digitos.slice(0, 11);
}

/** Máscara do telefone enquanto digita: +55 (11) 91234-5678 (celular) ou +55 (11) 3123-4567 (fixo). */
export function formatarTelefone(valor) {
  const d = digitosTelefone(valor);
  if (!d) return '';
  let texto = `+55 (${d.slice(0, 2)}`;
  if (d.length > 2) {
    const corte = d.length === 11 ? 7 : 6; // celular: 5 dígitos antes do hífen; fixo: 4
    texto += `) ${d.slice(2, corte)}`;
    if (d.length > corte) texto += `-${d.slice(corte)}`;
  }
  return texto;
}

/* ---------- telefone com país (bandeira + código) ----------
 * Valor enviado à API e guardado: Brasil = só DDD + número ("11912345678", como sempre);
 * outro país = "+" + código + número ("+351912345678"). A API valida (validators.normalizar_telefone).
 * As bandeiras são emojis; no Windows aparecem pela fonte "Twemoji Country Flags" (css/style.css).
 */
export const PAISES_TELEFONE = [
  ['BR', 'Brasil', '55'], ['PT', 'Portugal', '351'], ['US', 'Estados Unidos', '1'], ['CA', 'Canadá', '1'],
  ['AR', 'Argentina', '54'], ['UY', 'Uruguai', '598'], ['PY', 'Paraguai', '595'], ['CL', 'Chile', '56'],
  ['BO', 'Bolívia', '591'], ['PE', 'Peru', '51'], ['CO', 'Colômbia', '57'], ['VE', 'Venezuela', '58'],
  ['EC', 'Equador', '593'], ['GY', 'Guiana', '592'], ['SR', 'Suriname', '597'], ['MX', 'México', '52'],
  ['CR', 'Costa Rica', '506'], ['PA', 'Panamá', '507'], ['CU', 'Cuba', '53'], ['GT', 'Guatemala', '502'],
  ['HN', 'Honduras', '504'], ['SV', 'El Salvador', '503'], ['NI', 'Nicarágua', '505'],
  ['ES', 'Espanha', '34'], ['FR', 'França', '33'], ['IT', 'Itália', '39'], ['DE', 'Alemanha', '49'],
  ['GB', 'Reino Unido', '44'], ['IE', 'Irlanda', '353'], ['NL', 'Países Baixos', '31'], ['BE', 'Bélgica', '32'],
  ['CH', 'Suíça', '41'], ['AT', 'Áustria', '43'], ['PL', 'Polônia', '48'], ['SE', 'Suécia', '46'],
  ['NO', 'Noruega', '47'], ['DK', 'Dinamarca', '45'], ['FI', 'Finlândia', '358'], ['RU', 'Rússia', '7'],
  ['AO', 'Angola', '244'], ['MZ', 'Moçambique', '258'], ['CV', 'Cabo Verde', '238'], ['ZA', 'África do Sul', '27'],
  ['IL', 'Israel', '972'], ['AE', 'Emirados Árabes', '971'], ['IN', 'Índia', '91'], ['CN', 'China', '86'],
  ['JP', 'Japão', '81'], ['KR', 'Coreia do Sul', '82'], ['AU', 'Austrália', '61'], ['NZ', 'Nova Zelândia', '64'],
].map(([sigla, nome, codigo]) => ({ sigla, nome, codigo }));

const BRASIL = PAISES_TELEFONE[0];
const MAX_DIGITOS_E164 = 15;

/** Bandeira em emoji a partir da sigla do país (BR -> 🇧🇷). */
export function bandeira(sigla) {
  return String.fromCodePoint(...[...sigla].map((letra) => 0x1f1e6 + letra.charCodeAt(0) - 65));
}

/** Separa um telefone salvo (ou digitado com "+") em { pais, numero (só dígitos, sem o código) }. */
export function separarTelefone(valor) {
  const texto = String(valor ?? '').trim();
  if (texto.startsWith('+') && !texto.startsWith('+55')) {
    const digitos = texto.replace(/\D/g, '');
    // Código mais longo primeiro: "+351…" é Portugal, não "+35…".
    const pais = [...PAISES_TELEFONE].sort((a, b) => b.codigo.length - a.codigo.length)
      .find((p) => digitos.startsWith(p.codigo));
    if (pais) return { pais, numero: digitos.slice(pais.codigo.length) };
  }
  return { pais: BRASIL, numero: digitosTelefone(texto) };
}

/** Valor para a API a partir do país e dos dígitos digitados. */
export function juntarTelefone(pais, numero) {
  const digitos = String(numero ?? '').replace(/\D/g, '');
  if (!digitos) return '';
  return pais.codigo === '55' ? digitos.slice(0, 11) : `+${pais.codigo}${digitos}`;
}

/** Telefone salvo para exibir: Brasil com máscara; exterior com bandeira e código; texto antigo como está. */
export function mostrarTelefone(valor) {
  const texto = String(valor ?? '');
  if (texto.startsWith('+')) {
    const { pais, numero } = separarTelefone(texto);
    return pais.codigo !== '55' ? `${bandeira(pais.sigla)} +${pais.codigo} ${numero}` : texto;
  }
  const d = texto.replace(/\D/g, '');
  return /^\d{10,11}$/.test(d) && d === texto ? formatarTelefone(d) : (valor ?? '');
}

/** Máscara do número do Brasil sem o +55 (o país fica no seletor): (11) 91234-5678. */
function mascaraBrasil(digitos) {
  return formatarTelefone(digitos).replace(/^\+55 /, '');
}

/**
 * Campo de telefone com seletor de país (bandeira + código). Começa no Brasil.
 * Controlado: value/onChange com o valor da API. Em formulário com FormData: passe `name`, e um campo
 * escondido com esse nome leva o valor da API.
 */
export function CampoTelefone({ id, name, value, defaultValue, onChange, required = true, autoComplete = 'tel' }) {
  const [interno, setInterno] = useState(() => separarTelefone(value ?? defaultValue));
  const atual = value !== undefined && juntarTelefone(interno.pais, interno.numero) !== value ? separarTelefone(value) : interno;
  const { pais, numero } = atual;
  const ehBrasil = pais.codigo === '55';
  const maximo = ehBrasil ? 11 : MAX_DIGITOS_E164 - pais.codigo.length;

  function atualizar(novoPais, novoNumero) {
    const proximo = { pais: novoPais, numero: novoNumero };
    setInterno(proximo);
    onChange?.(juntarTelefone(novoPais, novoNumero));
  }

  function digitar(event) {
    const texto = event.target.value;
    // Colou um número com "+código": troca o país sozinho.
    if (texto.trim().startsWith('+')) {
      const separado = separarTelefone(texto);
      atualizar(separado.pais, separado.numero.slice(0, separado.pais.codigo === '55' ? 11 : MAX_DIGITOS_E164 - separado.pais.codigo.length));
      return;
    }
    atualizar(pais, texto.replace(/\D/g, '').slice(0, maximo));
  }

  return (
    <div className="campo-telefone">
      <div className="telefone-pais">
        <span className="telefone-pais-rotulo" aria-hidden="true">
          <span className="bandeira">{bandeira(pais.sigla)}</span> +{pais.codigo}
        </span>
        <select
          aria-label="País do telefone"
          value={pais.sigla}
          onChange={(event) => atualizar(PAISES_TELEFONE.find((p) => p.sigla === event.target.value), numero)}
        >
          {PAISES_TELEFONE.map((p) => (
            <option key={p.sigla} value={p.sigla}>{bandeira(p.sigla)} {p.nome} (+{p.codigo})</option>
          ))}
        </select>
      </div>
      <input
        id={id}
        type="tel"
        inputMode="numeric"
        autoComplete={autoComplete}
        required={required}
        placeholder={ehBrasil ? '(11) 91234-5678' : 'Número com código de área'}
        pattern={ehBrasil ? '\\([1-9]{2}\\) [0-9]{4,5}-[0-9]{4}' : `[0-9 ]{${Math.max(1, 8 - pais.codigo.length)},${maximo}}`}
        title={ehBrasil ? 'DDD + número, só com números. Ex.: (11) 91234-5678' : 'Só números, sem o código do país.'}
        value={ehBrasil ? mascaraBrasil(numero) : numero}
        onChange={digitar}
      />
      {name && <input type="hidden" name={name} value={juntarTelefone(pais, numero)} />}
    </div>
  );
}

export function formatarCpf(valor) {
  const digitos = valor.replace(/\D/g, '').slice(0, 11);
  let cpf = digitos.slice(0, 3);
  if (digitos.length > 3) cpf += '.' + digitos.slice(3, 6);
  if (digitos.length > 6) cpf += '.' + digitos.slice(6, 9);
  if (digitos.length > 9) cpf += '-' + digitos.slice(9, 11);
  return cpf;
}

export function iniciais(nome = '') {
  return nome.split(' ').filter(Boolean).slice(0, 2).map((parte) => parte[0].toUpperCase()).join('') || '•';
}
