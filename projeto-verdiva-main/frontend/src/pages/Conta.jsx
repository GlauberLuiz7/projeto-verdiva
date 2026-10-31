import { useEffect, useRef, useState } from 'react';
import { obterMinhaConta, removerMinhaFoto, salvarMinhaConta, salvarMinhaFoto } from '../api.js';
import { Avatar, ErrorMessage, formatarCpf, Loading } from '../components.jsx';
import { useAuth } from '../context.jsx';
import { EditorFoto } from '../EditorFoto.jsx';
import { useCarregar } from '../hooks.js';
import { ClientLayout } from './Client.jsx';
import { ProfessionalLayout } from './Professional.jsx';

const OPCOES_SEXO = ['Feminino', 'Masculino', 'Outro'];
const OPCOES_ATIVIDADE = ['Sim', 'Não'];
const LIMITE_ARQUIVO_MB = 20;

/** Avatar grande com "Escolher foto" / "Remover foto". O recorte acontece no EditorFoto. */
function FotoPerfilControles() {
  const { foto, setFoto } = useAuth();
  const entrada = useRef(null);
  const [arquivoUrl, setArquivoUrl] = useState(null);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [removendo, setRemovendo] = useState(false);

  // Libera a imagem escolhida da memória quando o editor fecha.
  useEffect(() => () => { if (arquivoUrl) URL.revokeObjectURL(arquivoUrl); }, [arquivoUrl]);

  function escolher(event) {
    const arquivo = event.target.files?.[0];
    event.target.value = ''; // permite escolher o mesmo arquivo de novo
    setErro('');
    setAviso('');
    if (!arquivo) return;
    if (!arquivo.type.startsWith('image/')) {
      setErro('Escolha um arquivo de imagem (JPG, PNG…).');
      return;
    }
    if (arquivo.size > LIMITE_ARQUIVO_MB * 1024 * 1024) {
      setErro(`Escolha uma imagem de até ${LIMITE_ARQUIVO_MB} MB.`);
      return;
    }
    setArquivoUrl(URL.createObjectURL(arquivo));
  }

  async function salvar(dataUrl) {
    const salva = await salvarMinhaFoto(dataUrl);
    setFoto(salva);
    setArquivoUrl(null);
    setAviso('Foto atualizada.');
  }

  async function remover() {
    if (!window.confirm('Remover sua foto de perfil?')) return;
    setErro('');
    setAviso('');
    setRemovendo(true);
    try {
      await removerMinhaFoto();
      setFoto(null);
      setAviso('Foto removida.');
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setRemovendo(false);
    }
  }

  return (
    <div className="photo-controls">
      <Avatar className="avatar-lg" foto={foto} />
      <div className="photo-actions">
        <button className="link-action" type="button" onClick={() => entrada.current.click()}>{foto ? 'Trocar foto' : 'Escolher foto'}</button>
        {foto && <button className="link-action photo-remove" type="button" onClick={remover} disabled={removendo}>{removendo ? 'Removendo…' : 'Remover'}</button>}
        <input ref={entrada} className="file-input" type="file" accept="image/*" onChange={escolher} />
      </div>
      {erro && <p className="form-message error photo-msg" role="alert">{erro}</p>}
      {aviso && <p className="form-message success photo-msg" role="status">{aviso}</p>}
      {arquivoUrl && <EditorFoto arquivoUrl={arquivoUrl} onCancelar={() => setArquivoUrl(null)} onSalvar={salvar} />}
    </div>
  );
}

function formularioDe(conta) {
  return {
    nome: conta.nome ?? '',
    email: conta.email ?? '',
    telefone: conta.telefone ?? '',
    data_nascimento: conta.data_nascimento ?? '',
    sexo: conta.sexo ?? '',
    atividade: conta.atividade ?? '',
    senha_atual: '',
  };
}

/** Formulário "Meus dados": o usuário logado edita os próprios dados (CPF e CRN só aparecem). */
function MeusDados() {
  const { refreshUser } = useAuth();
  const { carregando, erro: erroCarga, dados: conta } = useCarregar(obterMinhaConta);
  const [form, setForm] = useState(null);
  const [salvo, setSalvo] = useState(null);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');

  useEffect(() => {
    if (conta) {
      setSalvo(conta);
      setForm(formularioDe(conta));
    }
  }, [conta]);

  if (carregando && !form) return <Loading />;
  if (erroCarga) return <ErrorMessage>{erroCarga}</ErrorMessage>;
  if (!form || !salvo) return null;

  const ehCliente = salvo.tipo_usuario === 'cliente';
  const trocandoEmail = form.email.trim().toLowerCase() !== (salvo.email || '').toLowerCase();
  const alterar = (campo) => (event) => {
    setSucesso('');
    setForm((atual) => ({ ...atual, [campo]: event.target.value }));
  };
  // Valor antigo fora da lista (cadastro anterior) continua aparecendo para não ser trocado sem querer.
  const opcoesSexo = salvo.sexo && !OPCOES_SEXO.includes(salvo.sexo) ? [...OPCOES_SEXO, salvo.sexo] : OPCOES_SEXO;
  const opcoesAtividade = salvo.atividade && !OPCOES_ATIVIDADE.includes(salvo.atividade) ? [...OPCOES_ATIVIDADE, salvo.atividade] : OPCOES_ATIVIDADE;

  async function enviar(event) {
    event.preventDefault();
    setErro('');
    setSucesso('');
    setSalvando(true);
    const dados = {
      nome: form.nome,
      email: form.email,
      telefone: form.telefone,
      data_nascimento: form.data_nascimento,
    };
    if (ehCliente) Object.assign(dados, { sexo: form.sexo, atividade: form.atividade });
    if (trocandoEmail) dados.senha_atual = form.senha_atual;
    try {
      const atualizada = await salvarMinhaConta(dados);
      setSalvo(atualizada);
      setForm(formularioDe(atualizada));
      setSucesso('Dados atualizados.');
      // Atualiza o nome mostrado no topo/menu; se falhar, os dados já foram salvos.
      refreshUser().catch(() => {});
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  return (
    <form onSubmit={enviar}>
      <section className="panel">
        <div className="account-head">
          <FotoPerfilControles />
          <div>
            <h3>{salvo.nome}</h3>
            <p className="date">
              {ehCliente ? 'Cliente' : salvo.tipo_profissional === 'estudante' ? 'Estudante de nutrição' : 'Nutricionista'}
              {!ehCliente && salvo.crn ? ` · ${salvo.crn}` : ''}
            </p>
          </div>
        </div>
        <ErrorMessage>{erro}</ErrorMessage>
        {sucesso && <p className="form-message success" role="status">{sucesso}</p>}
        <div className="form-grid">
          <div className="field full"><label htmlFor="conta-nome">Nome completo</label><input id="conta-nome" maxLength="100" autoComplete="name" required value={form.nome} onChange={alterar('nome')} /></div>
          <div className="field"><label htmlFor="conta-email">E-mail (usado para entrar)</label><input id="conta-email" type="email" maxLength="255" autoComplete="email" required value={form.email} onChange={alterar('email')} /></div>
          <div className="field"><label htmlFor="conta-telefone">Telefone</label><input id="conta-telefone" type="tel" maxLength="14" autoComplete="tel" required value={form.telefone} onChange={alterar('telefone')} /></div>
          <div className="field"><label htmlFor="conta-nascimento">Data de nascimento</label><input id="conta-nascimento" type="date" lang="pt-BR" required value={form.data_nascimento} onChange={alterar('data_nascimento')} /></div>
          <div className="field"><label htmlFor="conta-cpf">CPF</label><input id="conta-cpf" value={formatarCpf(salvo.cpf || '')} disabled /></div>
          {ehCliente && (
            <>
              <div className="field">
                <label htmlFor="conta-sexo">Sexo</label>
                <select id="conta-sexo" required value={form.sexo} onChange={alterar('sexo')}>
                  <option value="" disabled>Selecione</option>
                  {opcoesSexo.map((opcao) => <option key={opcao} value={opcao}>{opcao}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="conta-atividade">Pratica atividade física?</label>
                <select id="conta-atividade" required value={form.atividade} onChange={alterar('atividade')}>
                  <option value="" disabled>Selecione</option>
                  {opcoesAtividade.map((opcao) => <option key={opcao} value={opcao}>{opcao}</option>)}
                </select>
              </div>
            </>
          )}
          {!ehCliente && salvo.crn && (
            <div className="field"><label htmlFor="conta-crn">CRN</label><input id="conta-crn" value={salvo.crn} disabled /></div>
          )}
          {trocandoEmail && (
            <div className="field full">
              <label htmlFor="conta-senha">Senha atual (necessária para trocar o e-mail)</label>
              <input id="conta-senha" type="password" autoComplete="current-password" required value={form.senha_atual} onChange={alterar('senha_atual')} />
            </div>
          )}
        </div>
        <p className="notice">
          {ehCliente
            ? 'O CPF não pode ser alterado por aqui. As mudanças também aparecem para o profissional que acompanha você.'
            : 'O CPF e o CRN não podem ser alterados por aqui.'}
        </p>
        <div className="form-actions">
          <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Salvar alterações'}</button>
          <button className="btn btn-outline btn-inline" type="button" disabled={salvando} onClick={() => { setErro(''); setSucesso(''); setForm(formularioDe(salvo)); }}>Desfazer</button>
        </div>
      </section>
    </form>
  );
}

export function ClientAccount({ current }) {
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Meus dados</h1>
      <p className="date" style={{ marginTop: 6 }}>Confira e atualize suas informações pessoais</p>
      <MeusDados />
    </ClientLayout>
  );
}

export function ProfessionalAccount({ current }) {
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head"><div><h1>Meus dados</h1><p className="date">Confira e atualize suas informações pessoais</p></div></div>
      <MeusDados />
    </ProfessionalLayout>
  );
}
