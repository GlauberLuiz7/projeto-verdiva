import { useEffect, useState } from 'react';
import {
  pedirCodigoCadastro,
  pedirCodigoRecuperacao,
  redefinirSenha,
  registerUser,
  signIn,
  verificarCodigoRecuperacao,
} from '../api.js';
import { Brand, BuscaCrn, CampoTelefone, formatarCpf } from '../components.jsx';
import { Link, useAuth, useNavigation } from '../context.jsx';
import { LinksLegais } from './Legal.jsx';

const IDADE_MINIMA = 18;
const ESPERA_REENVIO_SEGUNDOS = 60;

/** Idade completa em anos a partir de "AAAA-MM-DD" (sem passar por fuso horário). */
function idadeEmAnos(texto) {
  const [ano, mes, dia] = String(texto).split('-').map(Number);
  const hoje = new Date();
  return hoje.getFullYear() - ano - ((hoje.getMonth() + 1 < mes || (hoje.getMonth() + 1 === mes && hoje.getDate() < dia)) ? 1 : 0);
}

/** Maior data de nascimento aceita no cadastro (quem faz 18 anos hoje). */
function dataLimite18() {
  const hoje = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${hoje.getFullYear() - IDADE_MINIMA}-${pad(hoje.getMonth() + 1)}-${pad(hoje.getDate())}`;
}

export function Login() {
  const [role, setRole] = useState('profissional');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const { onAuthenticated } = useAuth();

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const user = await signIn({
        email,
        senha,
        tipoUsuario: role === 'profissional' ? 'nutricionista' : 'cliente',
        rememberMe,
      });
      onAuthenticated(user);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <svg className="leaf-bg" fill="none" viewBox="0 0 200 200" aria-hidden="true">
          <path d="M100 10C60 10 20 50 20 100c0 55 45 90 80 90s80-35 80-90C180 50 140 10 100 10Z" fill="#EEDDB2" />
          <path d="M100 30v140M60 70c20 10 30 30 40 60M140 70c-20 10-30 30-40 60" fill="none" stroke="#16382A" strokeWidth="3" />
        </svg>
        <Brand />
        <div>
          <h1 className="login-hero-title">O acompanhamento nutricional, organizado do jeito que ele acontece na prática.</h1>
          <p className="login-hero-sub">Anamnese, avaliação corporal, planos alimentares e registro de refeições em um só lugar.</p>
        </div>
        <p className="login-hero-foot">Base de alimentos TACO em implantação.</p>
      </section>
      <section className="login-form-wrap">
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="role-toggle" aria-label="Tipo de acesso">
            <button type="button" className={role === 'profissional' ? 'active' : ''} onClick={() => setRole('profissional')}>Sou profissional</button>
            <button type="button" className={role === 'cliente' ? 'active' : ''} onClick={() => setRole('cliente')}>Sou cliente</button>
          </div>
          <h2>Acessar a plataforma</h2>
          <p className="login-sub">Entre com suas credenciais {role === 'profissional' ? 'profissionais' : 'de cliente'}.</p>
          <div className="field">
            <label htmlFor="email">E-mail</label>
            <input id="email" autoComplete="username" placeholder="voce@exemplo.com" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="password">Senha</label>
            <input id="password" autoComplete="current-password" type="password" value={senha} onChange={(event) => setSenha(event.target.value)} required />
          </div>
          <div className="field-row">
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 400, color: 'var(--text-muted)' }}>
              <input style={{ width: 'auto' }} type="checkbox" checked={rememberMe} onChange={(event) => setRememberMe(event.target.checked)} /> Lembrar de mim
            </label>
            <Link to="/recuperar-senha">Esqueci minha senha</Link>
          </div>
          {error && <p className="form-message error" role="alert">{error}</p>}
          <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Entrando…' : 'Entrar'}</button>
          <p className="login-alt">Ainda não tem conta? <Link to="/cadastro">Cadastre-se</Link></p>
          <LinksLegais />
        </form>
      </section>
    </div>
  );
}

/** Tipos de cadastro por endereço: /cadastro/cliente e /cadastro/profissional. */
export const CADASTRO_POR_CAMINHO = { cliente: 'cliente', profissional: 'nutricionista' };

/** /cadastro pergunta primeiro o tipo de conta; /cadastro/<tipo> abre direto o formulário daquele tipo. */
export function Registration({ tipo }) {
  if (!tipo) return <EscolhaCadastro />;
  return <FormularioCadastro key={tipo} tipoInicial={tipo} />;
}

function EscolhaCadastro() {
  const navigate = useNavigation();
  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <Brand />
        <div>
          <h1 className="login-hero-title">Comece seu acompanhamento com a Verdiva.</h1>
          <p className="login-hero-sub">Crie sua conta para acessar a plataforma de nutrição.</p>
        </div>
        <p className="login-hero-foot">Seus dados são protegidos conforme a LGPD.</p>
      </section>
      <section className="login-form-wrap">
        <div className="login-form escolha-cadastro">
          <h2>Criar conta</h2>
          <p className="login-sub">Você é cliente ou nutricionista?</p>
          <button type="button" className="opcao-cadastro" onClick={() => navigate('/cadastro/cliente')}>
            <strong>Sou cliente</strong>
            <span>Quero acompanhar minha alimentação com um nutricionista.</span>
          </button>
          <button type="button" className="opcao-cadastro" onClick={() => navigate('/cadastro/profissional')}>
            <strong>Sou nutricionista</strong>
            <span>Nutricionista com CRN ou estudante de nutrição.</span>
          </button>
          <p className="login-alt"><button className="text-button" type="button" onClick={() => navigate('/')}>Voltar para o login</button></p>
        </div>
      </section>
    </div>
  );
}

function FormularioCadastro({ tipoInicial }) {
  const navigate = useNavigation();
  const { onAuthenticated } = useAuth();
  const [role, setRole] = useState(tipoInicial);
  const [perfil, setPerfil] = useState(''); // '', 'estudante' ou 'nutricionista' (só no cadastro de profissional)
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);
  const [crnNutri, setCrnNutri] = useState(''); // CRN do nutricionista encontrado (opcional; pode vincular depois no painel)
  // Confirmação do e-mail: os dados são enviados primeiro para validar e mandar o PIN; a conta só é
  // criada quando a pessoa digita o código. O formulário fica montado (escondido) para não perder o que
  // ela digitou se voltar para corrigir.
  const [etapa, setEtapa] = useState('dados'); // 'dados' | 'codigo'
  const [pendente, setPendente] = useState(null); // payload validado, aguardando o código
  const [codigo, setCodigo] = useState('');
  const [info, setInfo] = useState('');
  const [espera, setEspera] = useState(0);

  useEffect(() => {
    if (espera <= 0) return undefined;
    const id = setTimeout(() => setEspera((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [espera]);

  function trocarPapel(novoPapel) {
    setRole(novoPapel);
    setPerfil('');
  }

  async function enviarCodigo(payload) {
    setError('');
    setBusy(true);
    try {
      const resposta = await pedirCodigoCadastro(payload);
      setPendente(payload);
      setInfo(resposta.mensagem);
      setCodigo('');
      setEspera(ESPERA_REENVIO_SEGUNDOS);
      setEtapa('codigo');
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  function voltarParaDados() {
    setEtapa('dados');
    setError('');
    setInfo('');
  }

  async function confirmarCodigo(event) {
    event.preventDefault();
    const payload = pendente;
    setError('');
    setBusy(true);
    try {
      await registerUser({ ...payload, codigo });
      try {
        // Cadastro concluído: já entra na área da pessoa, sem pedir login de novo.
        const user = await signIn({ email: payload.email, senha: payload.senha, tipoUsuario: payload.tipo_usuario, rememberMe: false });
        onAuthenticated(user);
        return;
      } catch {
        // cadastro salvo, mas o login automático falhou: ela entra manualmente
        setPendente(null);
        setEtapa('dados');
        setPerfil('');
        setCrnNutri('');
        document.getElementById('form-cadastro')?.reset();
        setSuccess(true);
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    if (busy) return;
    setError('');
    setSuccess(false);

    if (role === 'nutricionista' && !perfil) {
      setError('Informe se você é estudante ou nutricionista.');
      return;
    }

    const form = new FormData(formElement);
    if (form.get('senha') !== form.get('confirmar_senha')) {
      setError('As senhas não conferem.');
      return;
    }

    if (idadeEmAnos(form.get('data_nascimento')) < IDADE_MINIMA) {
      setError(role === 'cliente'
        ? 'O cadastro pelo site é só para maiores de 18 anos. Menores de idade (a partir de 12 anos) são cadastrados pelo nutricionista que faz o acompanhamento.'
        : 'O cadastro de profissional exige 18 anos ou mais.');
      return;
    }

    const payload = {
      tipo_usuario: role,
      nome: form.get('nome'),
      cpf: form.get('cpf').replace(/\D/g, ''),
      data_nascimento: form.get('data_nascimento'),
      telefone: form.get('telefone'),
      email: form.get('email'),
      senha: form.get('senha'),
      // As duas caixas são obrigatórias; a API registra o aceite com a versão atual dos termos.
      aceite_termos: form.get('aceite_termos') === 'on' && form.get('aceite_dados') === 'on',
    };
    if (role === 'cliente') {
      payload.sexo = form.get('sexo');
      payload.atividade = form.get('atividade');
      payload.crn_nutricionista = crnNutri || null;
    } else {
      payload.tipo_profissional = perfil;
      if (perfil === 'nutricionista') payload.crn = form.get('crn');
    }

    await enviarCodigo(payload);
  }

  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <Brand />
        <div>
          <h1 className="login-hero-title">Comece seu acompanhamento com a Verdiva.</h1>
          <p className="login-hero-sub">Crie sua conta para acessar a plataforma de nutrição.</p>
        </div>
        <p className="login-hero-foot">Seus dados são protegidos conforme a LGPD.</p>
      </section>
      <section className="login-form-wrap registration-wrap">
        {etapa === 'codigo' && pendente && (
          <form className="login-form" onSubmit={confirmarCodigo}>
            <h2>Confirme seu e-mail</h2>
            <p className="login-sub">
              Enviamos um código de 6 dígitos para <strong>{pendente.email}</strong> (confira também o spam).
              Digite-o abaixo para concluir o cadastro.
            </p>
            {info && <p className="form-message success" role="status">{info}</p>}
            <div className="field">
              <label htmlFor="register-code">Código de 6 dígitos</label>
              <input
                id="register-code"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength="6"
                value={codigo}
                onChange={(event) => setCodigo(event.target.value.replace(/\D/g, ''))}
                autoFocus
                required
              />
            </div>
            {error && <p className="form-message error" role="alert">{error}</p>}
            <button className="btn btn-primary" type="submit" disabled={busy || codigo.length !== 6}>{busy ? 'Confirmando…' : 'Confirmar e criar conta'}</button>
            <p className="login-alt">
              {espera > 0
                ? `Reenviar código em ${espera}s`
                : <button className="text-button" type="button" onClick={() => enviarCodigo(pendente)} disabled={busy}>Reenviar código</button>}
              {' · '}
              <button className="text-button" type="button" onClick={voltarParaDados}>Corrigir dados</button>
            </p>
          </form>
        )}
        <form id="form-cadastro" className="login-form registration-form" onSubmit={handleSubmit} hidden={etapa !== 'dados'}>
          <div className="role-toggle" aria-label="Tipo de cadastro">
            <button type="button" className={role === 'cliente' ? 'active' : ''} onClick={() => trocarPapel('cliente')}>Sou cliente</button>
            <button type="button" className={role === 'nutricionista' ? 'active' : ''} onClick={() => trocarPapel('nutricionista')}>Sou profissional</button>
          </div>
          <h2>Criar conta</h2>
          <p className="login-sub">Preencha seus dados para se cadastrar como {role === 'cliente' ? 'cliente' : 'profissional de nutrição'}.</p>
          <p className="form-message aviso">
            <strong>Cadastro apenas para maiores de 18 anos.</strong>
            {role === 'cliente' && ' Menores de idade (a partir de 12 anos) são cadastrados pelo nutricionista que faz o acompanhamento.'}
          </p>
          {role === 'nutricionista' && (
            <fieldset className="choice-group">
              <legend>Você é:</legend>
              <label><input type="radio" name="perfil" value="estudante" checked={perfil === 'estudante'} onChange={() => setPerfil('estudante')} required /> Estudante de nutrição</label>
              <label><input type="radio" name="perfil" value="nutricionista" checked={perfil === 'nutricionista'} onChange={() => setPerfil('nutricionista')} required /> Nutricionista</label>
            </fieldset>
          )}
          <div className="field"><label htmlFor="register-name">Nome completo</label><input id="register-name" name="nome" autoComplete="name" maxLength="100" required /></div>
          <div className="field"><label htmlFor="register-cpf">CPF (11 dígitos, só números)</label><input id="register-cpf" name="cpf" inputMode="numeric" pattern="[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}" maxLength="14" required onInput={(e) => { e.target.value = formatarCpf(e.target.value); }} /></div>
          {role === 'nutricionista' && perfil === 'nutricionista' && <div className="field"><label htmlFor="register-crn">CRN</label><input id="register-crn" name="crn" maxLength="20" placeholder="CRN-3/12345" required /></div>}
          <div className="field"><label htmlFor="register-birth">Data de nascimento</label><input id="register-birth" name="data_nascimento" type="date" lang="pt-BR" max={dataLimite18()} required /><small className="field-hint">É preciso ter 18 anos ou mais. Menores de idade (a partir de 12 anos) são cadastrados pelo nutricionista.</small></div>
          <div className="field"><label htmlFor="register-phone">Telefone</label><CampoTelefone id="register-phone" name="telefone" /></div>
          <div className="field"><label htmlFor="register-email">E-mail</label><input id="register-email" name="email" type="email" maxLength="255" autoComplete="email" required /></div>
          {role === 'cliente' && (
            <>
              <div className="field">
                <label htmlFor="register-sex">Sexo</label>
                <select id="register-sex" name="sexo" defaultValue="" required>
                  <option value="" disabled>Selecione</option>
                  <option value="Feminino">Feminino</option>
                  <option value="Masculino">Masculino</option>
                  <option value="Outro">Outro</option>
                </select>
              </div>
              <div className="field"><label htmlFor="register-activity">Pratica atividade física?</label><select id="register-activity" name="atividade" defaultValue="Sim" required><option value="Sim">Sim</option><option value="Não">Não</option></select></div>
              <BuscaCrn
                id="register-crn-nutri"
                rotulo="CRN do seu nutricionista (opcional)"
                dica="Ainda não tem o CRN? Sem problema: crie a conta e informe depois, no seu painel."
                onEncontrar={(n) => setCrnNutri(n ? n.crn : '')}
              />
            </>
          )}
          <div className="field"><label htmlFor="register-password">Senha (mínimo 8 caracteres)</label><input id="register-password" name="senha" type="password" minLength="8" autoComplete="new-password" required /></div>
          <div className="field"><label htmlFor="register-password2">Confirmar senha</label><input id="register-password2" name="confirmar_senha" type="password" minLength="8" autoComplete="new-password" required /></div>
          <div className="checkbox-field">
            <input id="register-consent" name="aceite_termos" type="checkbox" required />
            <label htmlFor="register-consent">
              Li e aceito os <a href="/termos" target="_blank" rel="noreferrer">Termos de Uso</a> e a{' '}
              <a href="/privacidade" target="_blank" rel="noreferrer">Política de Privacidade</a>.
            </label>
          </div>
          <div className="checkbox-field">
            <input id="register-consent-data" name="aceite_dados" type="checkbox" required />
            <label htmlFor="register-consent-data">
              {role === 'cliente'
                ? 'Autorizo a Verdiva a tratar meus dados pessoais e de saúde (anamnese, medidas, refeições e fotos) para o meu acompanhamento nutricional, e a compartilhá-los com o profissional que eu escolher. Posso revogar quando quiser.'
                : 'Declaro que as informações profissionais são verdadeiras e que tratarei os dados dos meus clientes conforme a LGPD e o Código de Ética e de Conduta do Nutricionista.'}
            </label>
          </div>
          {error && <p className="form-message error" role="alert">{error}</p>}
          {success && (
            <p className="form-message success" role="status">
              Cadastro realizado. <button className="text-button" type="button" onClick={() => navigate('/')}>Entrar agora</button>
            </p>
          )}
          <p className="field-hint">Ao continuar, enviaremos um código de 6 dígitos para o seu e-mail para confirmar o cadastro.</p>
          <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Enviando código…' : 'Criar conta'}</button>
          <p className="login-alt"><button className="text-button" type="button" onClick={() => navigate('/')}>Voltar para o login</button></p>
        </form>
      </section>
    </div>
  );
}


/** Recuperação de senha em 3 passos: e-mail -> código recebido -> nova senha. */
export function PasswordRecovery() {
  const navigate = useNavigation();
  const { onAuthenticated } = useAuth();
  // Tela única para clientes e profissionais: só o e-mail. A API descobre a conta pelo e-mail e,
  // depois do código certo, informa o tipo (usado só no login automático ao final).
  const [tipoUsuario, setTipoUsuario] = useState(undefined);
  const [etapa, setEtapa] = useState('email'); // 'email' | 'codigo' | 'senha'
  const [email, setEmail] = useState('');
  const [codigo, setCodigo] = useState('');
  const [tokenRedefinicao, setTokenRedefinicao] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [busy, setBusy] = useState(false);
  const [espera, setEspera] = useState(0);

  useEffect(() => {
    if (espera <= 0) return undefined;
    const id = setTimeout(() => setEspera((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [espera]);

  async function executar(acao) {
    setError('');
    setBusy(true);
    try {
      await acao();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  function enviarCodigo(event) {
    event?.preventDefault();
    executar(async () => {
      const resposta = await pedirCodigoRecuperacao({ email, tipoUsuario });
      setInfo(resposta.mensagem);
      setCodigo('');
      setEspera(ESPERA_REENVIO_SEGUNDOS);
      setEtapa('codigo');
    });
  }

  function confirmarCodigo(event) {
    event.preventDefault();
    executar(async () => {
      const verificado = await verificarCodigoRecuperacao({ email, tipoUsuario, codigo });
      setTokenRedefinicao(verificado.token);
      if (verificado.tipoUsuario) setTipoUsuario(verificado.tipoUsuario);
      setInfo('');
      setEtapa('senha');
    });
  }

  function salvarSenha(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const novaSenha = form.get('nova_senha');
    if (novaSenha !== form.get('confirmar_senha')) {
      setError('As senhas não conferem.');
      return;
    }
    executar(async () => {
      try {
        await redefinirSenha(tokenRedefinicao, novaSenha);
      } catch (requestError) {
        if (requestError.status === 401) {
          // Token de redefinição expirou (10 min) ou já foi usado: recomeça pelo e-mail.
          setTokenRedefinicao('');
          setEtapa('email');
          throw new Error('O tempo para redefinir a senha acabou. Peça um novo código.');
        }
        throw requestError;
      }
      try {
        onAuthenticated(await signIn({ email, senha: novaSenha, tipoUsuario, rememberMe: false }));
      } catch {
        navigate('/'); // senha trocada; se o login automático falhar, a pessoa entra manualmente
      }
    });
  }

  function trocarEmail() {
    setEtapa('email');
    setInfo('');
    setError('');
  }

  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <Brand />
        <div>
          <h1 className="login-hero-title">Recupere o acesso à sua conta.</h1>
          <p className="login-hero-sub">Enviaremos um código de 6 dígitos para o e-mail cadastrado. Com ele, você cria uma senha nova.</p>
        </div>
        <p className="login-hero-foot">O código vale por 15 minutos e só pode ser usado uma vez.</p>
      </section>
      <section className="login-form-wrap">
        {etapa === 'email' && (
          <form className="login-form" onSubmit={enviarCodigo}>
            <h2>Esqueci minha senha</h2>
            <p className="login-sub">Vale para clientes e profissionais. Informe o e-mail da sua conta e enviaremos um código para ele.</p>
            <div className="field">
              <label htmlFor="recovery-email">E-mail</label>
              <input id="recovery-email" type="email" autoComplete="email" placeholder="voce@exemplo.com" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </div>
            {error && <p className="form-message error" role="alert">{error}</p>}
            <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Enviando…' : 'Enviar código'}</button>
            <p className="login-alt"><Link to="/">Voltar para o login</Link></p>
          </form>
        )}

        {etapa === 'codigo' && (
          <form className="login-form" onSubmit={confirmarCodigo}>
            <h2>Digite o código</h2>
            <p className="login-sub">Procure o e-mail da Verdiva enviado para <strong>{email}</strong> (confira também o spam).</p>
            {info && <p className="form-message success" role="status">{info}</p>}
            <div className="field">
              <label htmlFor="recovery-code">Código de 6 dígitos</label>
              <input
                id="recovery-code"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength="6"
                value={codigo}
                onChange={(event) => setCodigo(event.target.value.replace(/\D/g, ''))}
                required
              />
            </div>
            {error && <p className="form-message error" role="alert">{error}</p>}
            <button className="btn btn-primary" type="submit" disabled={busy || codigo.length !== 6}>{busy ? 'Conferindo…' : 'Confirmar código'}</button>
            <p className="login-alt">
              {espera > 0
                ? `Reenviar código em ${espera}s`
                : <button className="text-button" type="button" onClick={() => enviarCodigo()} disabled={busy}>Reenviar código</button>}
              {' · '}
              <button className="text-button" type="button" onClick={trocarEmail}>Trocar e-mail</button>
            </p>
          </form>
        )}

        {etapa === 'senha' && (
          <form className="login-form" onSubmit={salvarSenha}>
            <h2>Crie uma senha nova</h2>
            <p className="login-sub">Código confirmado. Escolha a nova senha da sua conta.</p>
            <div className="field"><label htmlFor="recovery-password">Nova senha (mínimo 8 caracteres)</label><input id="recovery-password" name="nova_senha" type="password" minLength="8" autoComplete="new-password" required /></div>
            <div className="field"><label htmlFor="recovery-password2">Confirmar nova senha</label><input id="recovery-password2" name="confirmar_senha" type="password" minLength="8" autoComplete="new-password" required /></div>
            {error && <p className="form-message error" role="alert">{error}</p>}
            <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Salvando…' : 'Salvar e entrar'}</button>
          </form>
        )}
      </section>
    </div>
  );
}
