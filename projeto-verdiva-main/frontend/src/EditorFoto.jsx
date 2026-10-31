import { useEffect, useRef, useState } from 'react';

const SAIDA_PX = 320; // tamanho final da foto salva (quadrada)
const ZOOM_MAXIMO = 4;
const PREVIA_PX = 56;

/**
 * Recorte da foto do avatar: a pessoa arrasta a imagem e ajusta o zoom dentro do círculo,
 * vê a prévia e salva. Gera um JPEG quadrado pequeno no próprio navegador.
 * onSalvar(dataUrl) deve devolver uma Promise; se rejeitar, o erro aparece aqui.
 */
export function EditorFoto({ arquivoUrl, onCancelar, onSalvar }) {
  const dialogo = useRef(null);
  const arrasto = useRef(null);
  const [tamanho] = useState(() => Math.max(200, Math.min(280, window.innerWidth - 100)));
  const [imagem, setImagem] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [pos, setPos] = useState({ x: 0, y: 0 });
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    dialogo.current?.showModal();
  }, []);

  useEffect(() => {
    const img = new Image();
    img.onload = () => {
      setImagem(img);
      const s = escalaBase(img);
      setZoom(1);
      setPos({ x: (tamanho - img.naturalWidth * s) / 2, y: (tamanho - img.naturalHeight * s) / 2 });
    };
    img.onerror = () => setErro('Não foi possível abrir esta imagem. Tente uma foto em JPG ou PNG.');
    img.src = arquivoUrl;
  }, [arquivoUrl, tamanho]);

  // A imagem sempre cobre o quadro inteiro (sem bordas vazias), em qualquer zoom.
  function escalaBase(img) {
    return Math.max(tamanho / img.naturalWidth, tamanho / img.naturalHeight);
  }
  function limitar(x, y, escala) {
    const largura = imagem.naturalWidth * escala;
    const altura = imagem.naturalHeight * escala;
    return {
      x: Math.min(0, Math.max(tamanho - largura, x)),
      y: Math.min(0, Math.max(tamanho - altura, y)),
    };
  }

  const escala = imagem ? escalaBase(imagem) * zoom : 1;

  function mudarZoom(novoZoom) {
    if (!imagem) return;
    const novo = Math.min(ZOOM_MAXIMO, Math.max(1, novoZoom));
    const novaEscala = escalaBase(imagem) * novo;
    // Mantém fixo o ponto que está no centro do círculo.
    const cx = (tamanho / 2 - pos.x) / escala;
    const cy = (tamanho / 2 - pos.y) / escala;
    setZoom(novo);
    setPos(limitar(tamanho / 2 - cx * novaEscala, tamanho / 2 - cy * novaEscala, novaEscala));
  }

  function iniciarArrasto(event) {
    if (!imagem || salvando) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    arrasto.current = { px: event.clientX, py: event.clientY, x: pos.x, y: pos.y };
  }
  function arrastar(event) {
    const inicio = arrasto.current;
    if (!inicio) return;
    setPos(limitar(inicio.x + event.clientX - inicio.px, inicio.y + event.clientY - inicio.py, escala));
  }
  function terminarArrasto() {
    arrasto.current = null;
  }

  // Setas do teclado também movem a imagem (acessibilidade).
  function teclado(event) {
    const passos = { ArrowLeft: [8, 0], ArrowRight: [-8, 0], ArrowUp: [0, 8], ArrowDown: [0, -8] };
    if (!imagem || !passos[event.key]) return;
    event.preventDefault();
    const [dx, dy] = passos[event.key];
    setPos(limitar(pos.x + dx, pos.y + dy, escala));
  }

  function gerarJpeg() {
    const canvas = document.createElement('canvas');
    canvas.width = SAIDA_PX;
    canvas.height = SAIDA_PX;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff'; // PNG com transparência não fica com fundo preto
    ctx.fillRect(0, 0, SAIDA_PX, SAIDA_PX);
    const k = SAIDA_PX / tamanho;
    ctx.drawImage(imagem, pos.x * k, pos.y * k, imagem.naturalWidth * escala * k, imagem.naturalHeight * escala * k);
    let dataUrl = canvas.toDataURL('image/jpeg', 0.85);
    if (dataUrl.length > 350000) dataUrl = canvas.toDataURL('image/jpeg', 0.6);
    return dataUrl;
  }

  async function salvar() {
    if (!imagem) return;
    setErro('');
    setSalvando(true);
    try {
      await onSalvar(gerarJpeg());
    } catch (requestError) {
      setErro(requestError.message || 'Não foi possível salvar a foto.');
      setSalvando(false);
    }
  }

  const estiloImagem = imagem && {
    left: pos.x,
    top: pos.y,
    width: imagem.naturalWidth * escala,
    height: imagem.naturalHeight * escala,
  };
  const p = PREVIA_PX / tamanho;

  return (
    <dialog
      ref={dialogo}
      className="confirm-dialog"
      aria-labelledby="editor-foto-titulo"
      onCancel={(event) => { event.preventDefault(); if (!salvando) onCancelar(); }}
    >
      <div className="confirm-box photo-box">
        <h3 id="editor-foto-titulo">Ajustar foto</h3>
        <p>Arraste a imagem para posicionar e use o zoom. O que estiver dentro do círculo vai aparecer no seu perfil.</p>

        <div
          className="photo-crop"
          style={{ width: tamanho, height: tamanho }}
          onPointerDown={iniciarArrasto}
          onPointerMove={arrastar}
          onPointerUp={terminarArrasto}
          onPointerCancel={terminarArrasto}
          onKeyDown={teclado}
          tabIndex={0}
          role="application"
          aria-label="Área de recorte: arraste ou use as setas para posicionar a foto"
        >
          {imagem && <img src={arquivoUrl} alt="" draggable="false" style={estiloImagem} />}
          <div className="photo-crop-mask" aria-hidden="true" />
          {!imagem && !erro && <span className="photo-crop-loading">Abrindo imagem…</span>}
        </div>

        <div className="photo-zoom">
          <button type="button" className="btn btn-ghost" onClick={() => mudarZoom(zoom - 0.2)} disabled={!imagem || zoom <= 1} aria-label="Diminuir zoom">−</button>
          <input
            type="range"
            min="1"
            max={ZOOM_MAXIMO}
            step="0.01"
            value={zoom}
            onChange={(event) => mudarZoom(Number(event.target.value))}
            disabled={!imagem}
            aria-label="Zoom"
          />
          <button type="button" className="btn btn-ghost" onClick={() => mudarZoom(zoom + 0.2)} disabled={!imagem || zoom >= ZOOM_MAXIMO} aria-label="Aumentar zoom">+</button>
        </div>

        <div className="photo-preview">
          <span className="avatar avatar-foto" style={{ width: PREVIA_PX, height: PREVIA_PX, position: 'relative' }} aria-hidden="true">
            {imagem && (
              <img
                src={arquivoUrl}
                alt=""
                style={{ position: 'absolute', maxWidth: 'none', left: pos.x * p, top: pos.y * p, width: estiloImagem.width * p, height: estiloImagem.height * p }}
              />
            )}
          </span>
          <span>Prévia de como vai ficar</span>
        </div>

        {erro && <p className="form-message error" role="alert" style={{ marginTop: 14, marginBottom: 0 }}>{erro}</p>}
        <div className="confirm-actions">
          <button className="btn btn-outline" type="button" onClick={onCancelar} disabled={salvando}>Cancelar</button>
          <button className="btn btn-primary btn-inline" type="button" onClick={salvar} disabled={!imagem || salvando}>{salvando ? 'Salvando…' : 'Salvar foto'}</button>
        </div>
      </div>
    </dialog>
  );
}
