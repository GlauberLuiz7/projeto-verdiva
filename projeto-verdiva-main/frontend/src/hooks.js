import { useEffect, useState } from 'react';

/** Executa `carregar()` quando `deps` mudam e devolve { carregando, erro, dados, recarregar }. */
export function useCarregar(carregar, deps = []) {
  const [estado, setEstado] = useState({ carregando: true, erro: '', dados: null, status: null });
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let ativo = true;
    setEstado((anterior) => ({ ...anterior, carregando: true, erro: '', status: null }));
    carregar()
      .then((dados) => {
        if (ativo) setEstado({ carregando: false, erro: '', dados, status: null });
      })
      .catch((erro) => {
        if (ativo) setEstado({ carregando: false, erro: erro.message, dados: null, status: erro.status ?? null });
      });
    return () => {
      ativo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, versao]);

  return { ...estado, recarregar: () => setVersao((v) => v + 1) };
}

/** Devolve `valor` só depois de `atrasoMs` sem mudanças (evita uma requisição por tecla). */
export function useAtraso(valor, atrasoMs = 300) {
  const [atrasado, setAtrasado] = useState(valor);
  useEffect(() => {
    const id = setTimeout(() => setAtrasado(valor), atrasoMs);
    return () => clearTimeout(id);
  }, [valor, atrasoMs]);
  return atrasado;
}
