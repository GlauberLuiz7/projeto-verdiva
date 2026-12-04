import { Brand } from '../components.jsx';
import { Link } from '../context.jsx';

/*
 * Termos de Uso e Política de Privacidade.
 * A Verdiva é hoje um projeto acadêmico (TCC), sem empresa constituída: os textos servem de modelo
 * do que uma empresa real publicaria. Se o projeto virar empresa, inclua razão social, CNPJ,
 * endereço, foro e encarregado (DPO) e peça revisão de um advogado.
 * Ao mudar o texto, atualize VERSAO_TERMOS aqui E em backend/routes/autenticacao.py (ficam iguais).
 */
export const VERSAO_TERMOS = '2026-12-v3';
const ATUALIZADO_EM = '4 de dezembro de 2026';

export const DADOS_EMPRESA = {
  marca: 'Verdiva',
  responsavel: 'equipe responsável pelo projeto Verdiva',
  contato: 'pelos canais de contato da equipe do projeto',
};

const E = DADOS_EMPRESA;

function LegalLayout({ titulo, resumo, secoes, outro }) {
  return (
    <div className="screen active legal-screen">
      <header className="legal-topbar">
        <Link to="/" aria-label="Voltar ao início"><Brand /></Link>
        <nav className="legal-topnav" aria-label="Documentos legais">
          <Link to="/termos">Termos de Uso</Link>
          <Link to="/privacidade">Política de Privacidade</Link>
        </nav>
      </header>
      <main className="legal-main">
        <p className="legal-eyebrow">Documentos legais</p>
        <h1>{titulo}</h1>
        <p className="legal-meta">Versão {VERSAO_TERMOS} · Última atualização: {ATUALIZADO_EM}</p>
        <p className="legal-academic" role="note">
          <strong>Projeto acadêmico.</strong> A {E.marca} é um protótipo desenvolvido como Trabalho de Conclusão de Curso e
          ainda não é uma empresa constituída. Este documento foi escrito como modelo do que a plataforma adotaria em operação real.
        </p>

        <section className="legal-summary" aria-labelledby="resumo-titulo">
          <h2 id="resumo-titulo">Resumo</h2>
          <ul>{resumo.map((item) => <li key={item}>{item}</li>)}</ul>
          <p className="legal-summary-note">Este resumo ajuda a leitura, mas não substitui o texto completo abaixo.</p>
        </section>

        <nav className="legal-toc" aria-label="Sumário">
          <h2>Sumário</h2>
          <ol>{secoes.map(([id, nome]) => <li key={id}><a href={`#${id}`}>{nome}</a></li>)}</ol>
        </nav>

        {secoes.map(([id, nome, conteudo], indice) => (
          <section key={id} id={id} className="legal-section">
            <h2>{indice + 1}. {nome}</h2>
            {conteudo}
          </section>
        ))}

        <footer className="legal-footer">
          <p>{E.marca} · Projeto acadêmico (Trabalho de Conclusão de Curso)</p>
          <p>{outro}</p>
        </footer>
      </main>
    </div>
  );
}

/* ------------------------------------------------------------------ Termos de Uso */

const SECOES_TERMOS = [
  ['aceitacao', 'Aceitação destes Termos', <>
    <p>Estes Termos de Uso regulam o acesso e o uso da plataforma {E.marca}, mantida pela {E.responsavel} (“{E.marca}”, “nós”).</p>
    <p>Ao criar uma conta ou usar a plataforma, você declara que leu, entendeu e concorda com estes Termos e com a <Link to="/privacidade">Política de Privacidade</Link>. Se não concordar, não utilize a plataforma.</p>
  </>],
  ['servico', 'O que a Verdiva oferece', <>
    <p>A {E.marca} é uma plataforma web de apoio ao acompanhamento nutricional. Ela reúne ferramentas para profissionais e estudantes de Nutrição (cadastro de clientes, anamnese, avaliação corporal, calculadoras, base de alimentos e planos alimentares) e uma área para clientes (plano alimentar, registro de refeições e evolução).</p>
    <p><strong>A {E.marca} não presta serviços de nutrição, não faz diagnósticos e não substitui a consulta com um profissional habilitado.</strong> As orientações, avaliações e planos alimentares são de responsabilidade exclusiva do profissional que acompanha o cliente.</p>
    <p>Recursos de estimativa (como cálculos automáticos e, quando disponível, a análise de fotos de refeições por inteligência artificial) geram apenas <strong>estimativas</strong>, que podem conter erros e devem ser revisadas pelo profissional.</p>
  </>],
  ['conta', 'Cadastro e conta', <>
    <ul>
      <li>Você deve informar dados verdadeiros, completos e atualizados, e mantê-los assim (é possível corrigi-los em “Meus dados”).</li>
      <li>A plataforma é destinada a maiores de 18 anos. Menores de idade só podem usá-la com o consentimento e o acompanhamento de um dos pais ou responsável legal.</li>
      <li>Cada CPF pode ter apenas uma conta: a mesma pessoa não pode ter, com o mesmo CPF, uma conta de cliente e outra de profissional.</li>
      <li>Você é responsável por manter sua senha em sigilo e por todas as atividades feitas na sua conta. Avise-nos imediatamente em caso de uso não autorizado.</li>
    </ul>
  </>],
  ['profissionais', 'Regras para profissionais e estudantes', <>
    <ul>
      <li>Nutricionistas devem possuir registro ativo no Conselho Regional de Nutricionistas (CRN) e informar um número verdadeiro. Estudantes devem atuar dentro dos limites da sua formação e sob supervisão quando exigido.</li>
      <li>O profissional é o único responsável técnico e ético pelo atendimento, pelas informações que registra e pelas orientações que fornece, observando o Código de Ética e de Conduta do Nutricionista e as normas do Conselho Federal de Nutricionistas.</li>
      <li>Ao cadastrar um cliente, o profissional declara ter obtido dele a autorização para o tratamento dos dados pessoais e de saúde, nos termos da <Link to="/privacidade">Política de Privacidade</Link>.</li>
      <li>As informações profissionais poderão passar por verificação, e a {E.marca} poderá suspender contas com dados falsos ou irregulares.</li>
    </ul>
  </>],
  ['clientes', 'Regras para clientes', <>
    <ul>
      <li>Ao se vincular a um profissional, você autoriza que ele veja e registre informações do seu acompanhamento (dados cadastrais, anamnese, avaliações, plano alimentar, refeições registradas, as fotos de refeição que você escolher enviar e foto de perfil).</li>
      <li>Você pode trocar ou remover o profissional vinculado a qualquer momento no seu painel.</li>
      <li>Somente o profissional responsável pode alterar o seu plano alimentar e as orientações nutricionais.</li>
      <li>Em caso de sintomas, mal-estar ou dúvidas de saúde, procure um profissional de saúde. A plataforma não é um serviço de emergência.</li>
    </ul>
  </>],
  ['uso', 'Uso permitido e condutas proibidas', <>
    <p>Você se compromete a usar a plataforma de forma lícita e de boa-fé. É proibido:</p>
    <ul>
      <li>usar dados de terceiros sem autorização ou se passar por outra pessoa ou profissional;</li>
      <li>tentar acessar contas, dados ou áreas sem permissão, ou burlar mecanismos de segurança;</li>
      <li>enviar conteúdo ilegal, ofensivo, discriminatório ou que viole direitos de terceiros (inclusive em fotos);</li>
      <li>copiar, extrair em massa, revender ou explorar comercialmente a plataforma ou suas bases de dados sem autorização;</li>
      <li>prejudicar o funcionamento da plataforma, por exemplo com programas maliciosos ou excesso automatizado de requisições.</li>
    </ul>
  </>],
  ['conteudo', 'Seus dados e conteúdos', <>
    <p>Os dados e conteúdos que você insere (como textos, medidas e fotos) continuam sendo seus. Você nos concede apenas a autorização necessária para armazená-los, exibi-los a quem você permitiu e operar a plataforma, conforme a <Link to="/privacidade">Política de Privacidade</Link>.</p>
    <p>Você declara ter o direito de enviar esses conteúdos, inclusive as fotos.</p>
  </>],
  ['propriedade', 'Propriedade intelectual e fontes de dados', <>
    <p>A marca, o software, o design e os textos da {E.marca} pertencem à {E.responsavel} ou a seus licenciantes e são protegidos por lei. Estes Termos não transferem nenhum desses direitos a você.</p>
    <p>A base de alimentos utiliza a Tabela Brasileira de Composição de Alimentos (TACO), elaborada pelo NEPA/UNICAMP. A Tabela Brasileira de Composição de Alimentos (TBCA, USP/FoRC) é oferecida apenas como link para o site oficial, de acordo com as regras de uso de cada fonte.</p>
  </>],
  ['precos', 'Preços e contratação', <>
    <p>No momento, o uso da plataforma é gratuito. Caso passem a existir planos pagos ou contratos de acompanhamento, as condições (preço, período, renovação e cancelamento) serão apresentadas de forma clara antes da contratação, e você poderá decidir se deseja aderir.</p>
  </>],
  ['disponibilidade', 'Disponibilidade e mudanças na plataforma', <>
    <p>Trabalhamos para manter a plataforma disponível e segura, mas ela pode passar por interrupções para manutenção, atualizações ou por fatores fora do nosso controle. Podemos alterar, incluir ou remover funcionalidades, buscando avisar com antecedência quando a mudança for relevante.</p>
  </>],
  ['responsabilidade', 'Limitação de responsabilidade', <>
    <p>Na máxima extensão permitida pela lei, a {E.marca} não se responsabiliza por: (a) decisões, orientações e condutas dos profissionais cadastrados; (b) informações falsas ou incorretas inseridas pelos usuários; (c) uso das estimativas da plataforma sem a devida revisão profissional; (d) danos causados por uso indevido da conta, inclusive por falta de sigilo da senha. Nada nestes Termos afasta direitos garantidos pelo Código de Defesa do Consumidor.</p>
  </>],
  ['encerramento', 'Suspensão e encerramento da conta', <>
    <p>Você pode pedir o encerramento da sua conta a qualquer momento {E.contato}. Podemos suspender ou encerrar contas que violem estes Termos ou a lei, mediante aviso quando possível. Após o encerramento, os dados serão tratados conforme a seção de retenção da <Link to="/privacidade">Política de Privacidade</Link>.</p>
  </>],
  ['alteracoes', 'Alterações destes Termos', <>
    <p>Podemos atualizar estes Termos. A versão e a data de atualização ficam no topo desta página. Mudanças relevantes serão comunicadas na plataforma ou por e-mail e, quando a lei exigir, pediremos um novo aceite.</p>
  </>],
  ['lei', 'Lei aplicável e foro', <>
    <p>Estes Termos são regidos pelas leis brasileiras. Eventuais conflitos poderão ser levados ao foro do domicílio do usuário, conforme o Código de Defesa do Consumidor.</p>
  </>],
  ['contato', 'Fale com a gente', <>
    <p>Dúvidas sobre estes Termos ou sobre seus dados pessoais podem ser enviadas {E.contato}.</p>
  </>],
];

export function TermosDeUso() {
  return (
    <LegalLayout
      titulo="Termos de Uso"
      resumo={[
        'A Verdiva é uma ferramenta de apoio: quem orienta e é responsável pelo atendimento é o profissional de Nutrição.',
        'Você deve informar dados verdadeiros, e cada CPF pode ter só uma conta (cliente ou profissional).',
        'Profissionais respondem pelo que registram e orientam, conforme as normas do Conselho de Nutricionistas.',
        'Os dados que você insere continuam sendo seus; usamos apenas para fazer a plataforma funcionar.',
        'Estimativas automáticas (como a futura análise de fotos por IA) podem ter erros e são revisadas pelo profissional.',
      ]}
      secoes={SECOES_TERMOS}
      outro={<>Veja também a <Link to="/privacidade">Política de Privacidade</Link>.</>}
    />
  );
}

/* ------------------------------------------------------------------ Política de Privacidade */

const SECOES_PRIVACIDADE = [
  ['quem-somos', 'Quem somos e a quem esta política se aplica', <>
    <p>Esta Política explica como a {E.marca} trata dados pessoais, de acordo com a Lei Geral de Proteção de Dados (Lei nº 13.709/2018 – LGPD).</p>
    <p>Ela se aplica a profissionais e estudantes de Nutrição e a clientes que usam a plataforma. Para os dados da própria conta e do funcionamento da plataforma, a {E.marca} atua como <strong>controladora</strong>. Para os dados que o profissional registra sobre os seus clientes durante o atendimento, o profissional também é controlador desses dados, e a {E.marca} trata essas informações para viabilizar o serviço.</p>
  </>],
  ['dados', 'Quais dados coletamos', <>
    <div className="table-scroll">
      <table className="legal-table">
        <thead><tr><th>Categoria</th><th>Exemplos</th><th>De quem</th></tr></thead>
        <tbody>
          <tr><td>Cadastro e conta</td><td>Nome, CPF, data de nascimento, telefone, e-mail, senha (guardada de forma criptografada) e foto de perfil</td><td>Clientes e profissionais</td></tr>
          <tr><td>Dados profissionais</td><td>Tipo de perfil (estudante ou nutricionista) e número do CRN</td><td>Profissionais</td></tr>
          <tr><td>Dados de saúde (sensíveis)</td><td>Sexo, prática de atividade física, anamnese (histórico de saúde, medicamentos, hábitos, sono, intestino), peso, altura, medidas e composição corporal</td><td>Clientes</td></tr>
          <tr><td>Alimentação</td><td>Plano alimentar, metas (como a de água), refeições registradas (inclusive por foto; a imagem só é guardada se você a enviar ao seu nutricionista) e valores nutricionais calculados</td><td>Clientes</td></tr>
          <tr><td>Consentimento</td><td>Data, hora e versão dos termos aceitos</td><td>Clientes e profissionais</td></tr>
          <tr><td>Dados técnicos</td><td>Registros de acesso (como endereço IP, data e hora), exigidos pelo Marco Civil da Internet, e dados necessários para manter sua sessão</td><td>Todos</td></tr>
        </tbody>
      </table>
    </div>
  </>],
  ['finalidades', 'Para que usamos os dados e com qual base legal', <>
    <ul>
      <li><strong>Criar e manter sua conta e prestar o serviço</strong> (login, painel, vínculo com o profissional, plano e refeições) – execução de contrato (art. 7º, V, da LGPD).</li>
      <li><strong>Tratar dados de saúde para o acompanhamento nutricional</strong> – seu consentimento específico e destacado (art. 11, I) e a tutela da saúde, em procedimento realizado por profissional de saúde (art. 11, II, “f”).</li>
      <li><strong>Segurança, prevenção a fraudes e recuperação de senha</strong> – legítimo interesse e proteção do titular (arts. 7º, IX, e 11, II, “g”).</li>
      <li><strong>Cumprir obrigações legais</strong>, como guardar registros de acesso e responder a autoridades – cumprimento de obrigação legal (art. 7º, II).</li>
      <li><strong>Comunicações sobre a conta</strong> (como códigos de verificação e avisos importantes) – execução de contrato.</li>
    </ul>
    <p><strong>Não vendemos seus dados</strong> e não os usamos para publicidade de terceiros.</p>
  </>],
  ['saude', 'Dados de saúde', <>
    <p>Dados de saúde são dados pessoais sensíveis e recebem cuidado redobrado: ficam acessíveis apenas a você e ao profissional vinculado ao seu acompanhamento, e são usados somente para esse acompanhamento.</p>
    <p>Quando um profissional cadastra você na plataforma, ele declara ter obtido sua autorização. Você pode revogar o consentimento a qualquer momento (veja “Seus direitos”), ciente de que, sem esses dados, o acompanhamento pela plataforma pode ficar limitado.</p>
  </>],
  ['compartilhamento', 'Com quem compartilhamos', <>
    <ul>
      <li><strong>Profissional vinculado:</strong> vê os dados do seu acompanhamento enquanto o vínculo existir. Você escolhe, troca ou remove esse vínculo.</li>
      <li><strong>Fornecedores que nos ajudam a operar</strong> (hospedagem da aplicação, banco de dados em nuvem, envio de e-mails e a IA Gemini, do Google, usada só nas fotos de refeição que você enviar), contratados com obrigações de segurança e confidencialidade e que só tratam dados conforme nossas instruções.</li>
      <li><strong>Autoridades</strong>, quando houver obrigação legal ou ordem judicial.</li>
    </ul>
  </>],
  ['internacional', 'Transferência internacional', <>
    <p>Alguns fornecedores de infraestrutura podem armazenar ou processar dados fora do Brasil. Nesses casos, adotamos as garantias previstas no art. 33 da LGPD, como cláusulas contratuais de proteção de dados.</p>
  </>],
  ['seguranca', 'Como protegemos os dados', <>
    <ul>
      <li>Conexão criptografada (HTTPS) entre o seu navegador e a plataforma, e conexão protegida com o banco de dados.</li>
      <li>Senhas guardadas com algoritmo de hash, nunca em texto aberto.</li>
      <li>Controle de acesso por tipo de conta: cada profissional só acessa os próprios clientes, e cada cliente só acessa a própria conta.</li>
      <li>Códigos de recuperação de senha e de vínculo com validade curta e guardados apenas em forma de hash.</li>
    </ul>
    <p>Nenhum sistema é totalmente imune a incidentes. Se ocorrer um incidente que possa causar risco ou dano relevante, comunicaremos os titulares afetados e a Autoridade Nacional de Proteção de Dados (ANPD), como determina a lei.</p>
  </>],
  ['retencao', 'Por quanto tempo guardamos', <>
    <p>Mantemos os dados enquanto sua conta estiver ativa. Após o encerramento, eliminamos ou anonimizamos os dados, exceto quando a guarda for necessária para cumprir obrigação legal ou regulatória (por exemplo, registros de acesso por no mínimo 6 meses, conforme o Marco Civil da Internet, e registros de atendimento pelo prazo exigido pelas normas profissionais) ou para o exercício de direitos em processos.</p>
  </>],
  ['direitos', 'Seus direitos', <>
    <p>Pela LGPD (art. 18), você pode pedir, a qualquer momento:</p>
    <ul>
      <li>confirmação de que tratamos seus dados e acesso a eles;</li>
      <li>correção de dados incompletos, inexatos ou desatualizados (grande parte pode ser feita direto em “Meus dados”);</li>
      <li>anonimização, bloqueio ou eliminação de dados desnecessários ou tratados em desconformidade;</li>
      <li>portabilidade dos dados a outro fornecedor;</li>
      <li>eliminação dos dados tratados com base no consentimento e informação sobre as consequências de não consentir;</li>
      <li>informação sobre com quem compartilhamos seus dados;</li>
      <li>revogação do consentimento.</li>
    </ul>
    <p>Para exercer esses direitos, fale com a {E.responsavel} {E.contato}. Podemos pedir informações para confirmar sua identidade. Responderemos em até 15 dias. Você também pode apresentar reclamação à ANPD (www.gov.br/anpd).</p>
  </>],
  ['cookies', 'Cookies e armazenamento no navegador', <>
    <p>Não usamos cookies de publicidade nem ferramentas de rastreamento de terceiros. Guardamos no seu navegador apenas o necessário para manter você conectado (o token de sessão). Se marcar “Lembrar de mim”, ele fica salvo até você sair; caso contrário, é apagado ao fechar o navegador.</p>
  </>],
  ['menores', 'Crianças e adolescentes', <>
    <p>A plataforma é destinada a maiores de 18 anos. Dados de crianças e adolescentes só podem ser tratados com o consentimento específico de um dos pais ou responsável legal e no melhor interesse do menor (art. 14 da LGPD).</p>
  </>],
  ['ia', 'Inteligência artificial', <>
    <p>Ao usar <strong>“Registrar por foto”</strong>, a foto da refeição é reduzida no seu aparelho e enviada ao serviço de inteligência artificial <strong>Gemini, do Google</strong>, só para identificar os alimentos e estimar as quantidades. A {E.marca} guarda a lista de alimentos reconhecidos, a confiança da estimativa e o que você confirmou ou removeu.</p>
    <p><strong>Envio da foto ao nutricionista:</strong> na revisão aparece a opção “Enviar esta foto ao meu nutricionista”, que vem marcada e você pode desmarcar a cada refeição. Marcada, uma versão reduzida da foto fica guardada junto com a refeição e só você e o nutricionista vinculado a você podem vê-la, para ele avaliar o que você comeu. Desmarcada, a foto não é guardada. Ao apagar a refeição, a foto é apagada junto.</p>
    <p>Os nutrientes não vêm da IA: cada alimento é ligado à Tabela TACO (ou aos alimentos do seu nutricionista) e calculado pela nossa base. Os resultados são <strong>estimativas</strong>, que você revisa antes de salvar e que ficam marcadas para o seu nutricionista. Não há decisões automatizadas sobre você.</p>
    <p>O Google pode processar a foto fora do Brasil (veja “Transferência internacional”). Evite fotografar pessoas, documentos ou outras informações além da refeição.</p>
  </>],
  ['encarregado', 'Encarregado pelo tratamento de dados (DPO)', <>
    <p>Por ser um projeto acadêmico, a função de encarregado é exercida pela {E.responsavel}, que pode ser contatada {E.contato}. Em operação comercial, será indicado um encarregado com contato próprio, divulgado nesta página.</p>
  </>],
  ['alteracoes', 'Alterações desta Política', <>
    <p>Podemos atualizar esta Política. A versão e a data ficam no topo da página. Mudanças relevantes serão comunicadas na plataforma ou por e-mail e, quando necessário, pediremos um novo consentimento.</p>
  </>],
];

export function PoliticaPrivacidade() {
  return (
    <LegalLayout
      titulo="Política de Privacidade"
      resumo={[
        'Coletamos dados de cadastro e, dos clientes, dados de saúde necessários ao acompanhamento nutricional.',
        'Dados de saúde só são vistos por você e pelo profissional que você escolheu.',
        'Não vendemos seus dados e não usamos cookies de publicidade.',
        'Você pode acessar, corrigir, levar ou pedir a exclusão dos seus dados, e revogar o consentimento.',
        'Dúvidas ou pedidos sobre seus dados podem ser feitos à equipe do projeto.',
      ]}
      secoes={SECOES_PRIVACIDADE}
      outro={<>Veja também os <Link to="/termos">Termos de Uso</Link>.</>}
    />
  );
}

/** Links curtos para rodapés (login, cadastro, "Meus dados"). Abrem em nova aba para não perder formulários. */
export function LinksLegais({ className = 'legal-links' }) {
  return (
    <p className={className}>
      <a href="/termos" target="_blank" rel="noreferrer">Termos de Uso</a>
      <span aria-hidden="true"> · </span>
      <a href="/privacidade" target="_blank" rel="noreferrer">Política de Privacidade</a>
    </p>
  );
}
