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

/** Telefone salvo (só dígitos) para exibir; texto antigo fora do padrão aparece como está. */
export function mostrarTelefone(valor) {
  const d = String(valor ?? '').replace(/\D/g, '');
  return /^\d{10,11}$/.test(d) && d === String(valor) ? formatarTelefone(d) : (valor ?? '');
}

/** Atributos do campo de telefone com máscara (só aceita números). */
export const CAMPO_TELEFONE = {
  type: 'tel',
  inputMode: 'numeric',
  maxLength: 19,
  placeholder: '+55 (11) 91234-5678',
  pattern: '\\+55 \\([1-9]{2}\\) [0-9]{4,5}-[0-9]{4}',
  title: 'DDD + número, só com números. Ex.: +55 (11) 91234-5678',
};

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
