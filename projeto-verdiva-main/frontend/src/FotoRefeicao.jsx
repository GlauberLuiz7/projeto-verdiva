import { useRef, useState } from 'react';
import { analisarFotoRefeicao } from './api.js';

const LADO_MAXIMO = 1280; // px: suficiente para a IA reconhecer o prato e leve para enviar
const LIMITE_ARQUIVO_MB = 20;

/** Reduz a foto no navegador (JPEG) antes de enviar: mais rápido e dentro do limite da Vercel. */
function reduzirFoto(arquivo) {
  return new Promise((resolver, rejeitar) => {
    const url = URL.createObjectURL(arquivo);
    const img = new Image();
    img.onload = () => {
      const escala = Math.min(1, LADO_MAXIMO / Math.max(img.naturalWidth, img.naturalHeight));
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(img.naturalWidth * escala);
      canvas.height = Math.round(img.naturalHeight * escala);
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolver(canvas.toDataURL('image/jpeg', 0.82));
    };
    img.onerror = () => { URL.revokeObjectURL(url); rejeitar(new Error('Não foi possível abrir esta foto. Tente uma em JPG ou PNG.')); };
    img.src = url;
  });
}

/**
 * Botão "Registrar por foto": tira/escolhe a foto, reduz, manda para a IA (Gemini, pelo backend) e
 * entrega o resultado para o formulário de refeição, onde o cliente revisa antes de salvar.
 * onAnalisada({ itens, analise, aviso }, previa)
 */
export function BotaoFotoRefeicao({ onAnalisada, desativado }) {
  const entrada = useRef(null);
  const [analisando, setAnalisando] = useState(false);
  const [erro, setErro] = useState('');

  async function escolher(event) {
    const arquivo = event.target.files?.[0];
    event.target.value = ''; // permite escolher a mesma foto de novo
    setErro('');
    if (!arquivo) return;
    if (!arquivo.type.startsWith('image/')) { setErro('Escolha uma foto (JPG, PNG…).'); return; }
    if (arquivo.size > LIMITE_ARQUIVO_MB * 1024 * 1024) { setErro(`Escolha uma foto de até ${LIMITE_ARQUIVO_MB} MB.`); return; }
    setAnalisando(true);
    try {
      const previa = await reduzirFoto(arquivo);
      const resultado = await analisarFotoRefeicao(previa);
      await onAnalisada(resultado, previa);
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setAnalisando(false);
    }
  }

  return (
    <div className="foto-ia">
      <div className="foto-ia-acao">
        <button className="btn btn-outline btn-inline" type="button" disabled={analisando || desativado} onClick={() => entrada.current.click()}>
          <svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
            <path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
          </svg>
          {analisando ? 'Analisando a foto com IA…' : 'Registrar por foto'}
        </button>
        <span className="foto-ia-dica">A IA identifica os alimentos e estima as quantidades; você confere antes de salvar.</span>
        <input ref={entrada} className="file-input" type="file" accept="image/*" capture="environment" onChange={escolher} />
      </div>
      {analisando && <p className="notice" role="status">Analisando a foto… isso leva alguns segundos.</p>}
      {erro && <p className="form-message error" role="alert" style={{ marginTop: 10 }}>{erro}</p>}
    </div>
  );
}

/** Quadro de revisão: o que a IA viu, com a confiança, e a troca por outra opção da tabela. */
export function RevisaoFotoIA({ analise, previa, onTrocar, onDescartar }) {
  const naoEncontrados = analise.itens.filter((i) => !i.id_alimento && !i.removido);
  return (
    <div className="revisao-ia" role="status">
      <div className="revisao-ia-cabeca">
        {previa && <img src={previa} alt="Foto da refeição analisada" className="revisao-ia-foto" />}
        <div>
          <p className="revisao-ia-titulo"><span className="chip chip-ia">Estimativa por IA</span> {analise.aviso}</p>
          <button className="link-action" type="button" onClick={onDescartar}>Descartar análise</button>
        </div>
      </div>
      {analise.itens.length === 0 && <p className="revisao-ia-vazio">A IA não reconheceu alimentos nesta foto. Tente outra foto, com o prato bem visível, ou adicione os alimentos pela busca.</p>}
      <ul className="revisao-ia-lista">
        {analise.itens.map((item, indice) => item.id_alimento && (
          <li key={indice}>
            <span>A IA viu <strong>{item.nome_ia}</strong> (~{item.quantidade_g} g · {Math.round(item.confianca * 100)}% de confiança)</span>
            {item.sugestoes.length > 1 && (
              <select aria-label={`Alimento da tabela para ${item.nome_ia}`} value={item.id_alimento} onChange={(event) => onTrocar(indice, Number(event.target.value))}>
                {item.sugestoes.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
              </select>
            )}
          </li>
        ))}
      </ul>
      {naoEncontrados.length > 0 && (
        <p className="revisao-ia-vazio">
          Não encontramos na tabela: {naoEncontrados.map((i) => i.nome_ia).join(', ')}. Se quiser, adicione pela busca abaixo.
        </p>
      )}
    </div>
  );
}
