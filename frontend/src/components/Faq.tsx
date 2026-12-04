import { useState } from "react";
import { normalizeSearch } from "../utils/search";

type Question = [string, string, string];
const publicQuestions: Question[] = [
  ["Empresas", "Como encontro uma empresa?", "Use a busca pelo nome, serviço ou produto e refine pelos filtros de categoria e bairro. Abra o card para consultar os detalhes e os canais de contato."],
  ["Empresas", "Preciso criar uma conta para consultar o Guia?", "Não. A consulta de empresas, ofertas, eventos e telefones é pública. A área do anunciante é destinada aos responsáveis pelos estabelecimentos."],
  ["Empresas", "Como falo com uma empresa?", "Abra a empresa e use os canais cadastrados, como WhatsApp, telefone, site ou Instagram. O atendimento e a negociação acontecem diretamente com o estabelecimento."],
  ["Empresas", "O card de convite é uma empresa?", "Não. Os espaços que convidam a anunciar são oportunidades de divulgação. Eles não representam estabelecimentos cadastrados."],
  ["Cupons", "Como consigo meu cupom?", "Em uma oferta disponível, escolha Garantir meu cupom, informe nome e WhatsApp com DDD e confira as condições. O sistema emite um código individual e um QR Code. Você pode imprimir, salvar em PDF ou guardar a tela."],
  ["Cupons", "O cupom chega por WhatsApp?", "Não há envio automático pelo WhatsApp. Salve o cupom após a emissão. O número informado é usado para identificar o benefício; não é validado por mensagem."],
  ["Cupons", "Como uso o cupom no estabelecimento?", "Apresente o código ou QR Code antes de concluir a compra. O atendente confere as condições e confirma o resgate. Ler o QR não consome o cupom automaticamente, e um cupom resgatado não pode ser usado novamente."],
  ["Cupons", "Por que não consigo emitir um cupom?", "Confira validade, disponibilidade e quantidade da oferta. Cada WhatsApp pode emitir um cupom por oferta. Ofertas esgotadas, inativas ou sem benefício vigente não permitem novas emissões."],
  ["Avaliações", "Minha avaliação aparece imediatamente?", "Não. As avaliações passam pela moderação da equipe. Somente as aprovadas aparecem publicamente e compõem a nota da empresa."],
  ["Divulgação", "Como divulgo minha empresa?", "Use Divulgar empresa para iniciar o cadastro ou Contato Comercial no rodapé para conversar sobre os planos. O envio do cadastro não significa publicação automática."],
  ["Guia", "A previsão do tempo é atualizada?", "O cabeçalho consulta o clima de Araraquara ao abrir a página e a cada 15 minutos enquanto a aba está visível. Confira o horário da consulta e a fonte. Se o serviço externo falhar, aparece uma mensagem de indisponibilidade."],
  ["Guia", "Como aviso sobre uma informação incorreta?", "Entre em contato com a equipe pelo canal comercial no rodapé e informe o nome da empresa ou o endereço da página, explicando o que precisa ser corrigido. Não envie senhas."],
];
const advertiserQuestions: Question[] = [
  ["Acesso", "Entrei, mas não aparece meu estabelecimento. O que faço?", "Solicite à equipe do Guia a conferência do vínculo entre sua conta, seu cadastro de anunciante e seus estabelecimentos. Não crie cadastros duplicados para resolver o acesso."],
  ["Acesso", "Esqueci minha senha. Como recupero?", "Na tela de login, use a recuperação de senha e informe o e-mail da sua conta de acesso. Confira a caixa de entrada e o spam. Se não receber, peça à equipe para conferir o e-mail e a situação da conta e do anunciante."],
  ["Cadastro", "Como altero os contatos da empresa?", "Em Estabelecimentos, abra a empresa, edite os campos de apresentação, contato, endereço ou presença digital e salve. Para dados do responsável e e-mail financeiro, use Cadastro. O e-mail da conta de login pode ser diferente: solicite sua atualização à equipe."],
  ["Publicação", "Salvar uma alteração publica minha empresa?", "Não necessariamente. A publicação depende da situação do estabelecimento, do anúncio principal e das datas. O preenchimento completo dos dados não substitui a aprovação da equipe."],
  ["Anúncios", "Como crio ou altero um anúncio?", "A equipe do Guia cadastra e vincula os anúncios. Na seção Anúncios, você pode editar o conteúdo dos registros disponíveis e enviar para revisão. A prévia ajuda a conferir o texto; o envio não é aprovação automática."],
  ["Plano", "Por que um benefício do plano não está disponível?", "Confira com a equipe a vigência da assinatura e a situação do plano e do anunciante. Cupons, página personalizada, destaque e limites de imagens dependem dos benefícios vigentes."],
  ["Cupons", "Como crio uma oferta?", "Abra Cupons → Novo cupom. Selecione o estabelecimento e preencha título, descrição, código da oferta, datas e quantidade. Revise as condições e salve. A empresa precisa estar habilitada para oferecer cupons."],
  ["Cupons", "A quantidade inclui os cupons já emitidos?", "Sim. Quantidade total inclui tudo que já foi emitido. Em branco significa sem limite. Não é possível reduzir o total abaixo das emissões existentes. O saldo esgotado impede novas emissões, mas sozinho não invalida os cupons já emitidos."],
  ["Cupons", "A prévia já é um cupom válido?", "Não. A prévia usa dados, código e QR de demonstração. O cupom individual válido é emitido pelo visitante a partir da oferta publicada."],
  ["Resgate", "Como faço o resgate no caixa?", "Abra Cupons → Resgate no caixa. Leia o QR com a câmera ou procure pelo código, nome ou WhatsApp. Confira cliente, oferta, validade e situação, e só então confirme o resgate. O sistema registra o responsável e impede novo uso."],
  ["Resgate", "A câmera não abre ou o cupom foi recusado. E agora?", "Use a busca manual se a câmera estiver indisponível. Confira se você está na empresa correta, se o cupom está dentro da validade, se a oferta continua disponível e se já houve resgate. Não confirme novamente um uso já registrado."],
  ["Financeiro", "Posso pagar a cobrança dentro do portal?", "O portal permite consultar cobranças e detalhes dos pagamentos registrados. Não há checkout on-line integrado. Combine o pagamento com a equipe do Guia e solicite a conferência do registro quando necessário."],
  ["Resultados", "Visitas e cliques significam vendas?", "Não. A Visão geral apresenta interações dos últimos 30 dias, como visualizações e cliques em contatos e WhatsApp. Esses números não identificam visitantes nem comprovam pessoas únicas, conversas concluídas ou vendas."],
];
const teamQuestions: Question[] = [
  ["Cadastros", "Qual é a diferença entre anunciante e estabelecimento?", "Estabelecimento é a empresa apresentada no Guia. Anunciante é o responsável comercial, com contatos e dados de cobrança. A conta de acesso deve estar vinculada ao anunciante correto, que por sua vez precisa estar vinculado à empresa."],
  ["Cadastros", "Qual é a ordem para cadastrar o primeiro cliente?", "Confirme o plano; cadastre estabelecimento e anunciante; vincule-os; prepare anúncio e assinatura; solicite ao admin a criação e o vínculo da conta; revise a publicação e confira a visão pública. O cadastro guiado ajuda nas etapas comerciais, mas não dispensa a conferência do acesso."],
  ["Publicação", "A empresa está ativa. Por que não aparece?", "Confira o anúncio principal e sua vigência. Quando existe um principal, ele precisa estar publicado ou ter uma versão aprovada ainda vigente durante a revisão. Pausar ou encerrar esse anúncio pode retirar a empresa do catálogo. Confira também os filtros da busca."],
  ["Anúncios", "Publicar o anúncio principal altera o perfil da empresa?", "Sim. Revise texto e mídias antes da publicação. Uma alteração enviada pelo anunciante entra em revisão; quando já há versão aprovada, ela pode continuar pública até a nova aprovação, respeitando sua vigência."],
  ["Organização", "Quando uso categoria e quando uso tags?", "Use categoria para a classificação principal da empresa e tags para serviços, produtos e especialidades que ajudam na busca. Evite variações duplicadas do mesmo termo e confira as empresas vinculadas antes de alterar classificações."],
  ["Avaliações", "Como aprovo ou retiro uma avaliação?", "Abra Avaliações e confira empresa, autor, nota e comentário. Marque Aprovada para publicação e salve. Para retirar a exposição, remova a aprovação. Só avaliações aprovadas aparecem e compõem a nota pública; não altere o sentido de uma opinião legítima."],
  ["Conteúdo", "Como retiro um evento ou telefone desatualizado?", "Em Eventos, remova a publicação do registro. Em Telefones úteis, desative o contato. Confirme a informação em fonte adequada antes de substituir; não faça ligações de teste para serviços de emergência."],
  ["Comercial", "Marcar a empresa como paga libera todos os benefícios?", "Não quando já existe histórico de assinatura. Revise assinatura vigente, anunciante ativo, plano ativo e datas. O plano do catálogo define o pacote; a assinatura registra a contratação; a situação da empresa e o anúncio principal controlam a publicação."],
  ["Financeiro", "Renovação automática também recebe o pagamento?", "Não. A rotina de renovação financeira não é débito automático nem conciliação bancária. Confira as cobranças e registre como Paga somente após confirmar o recebimento, incluindo data, forma e referência."],
  ["Histórico", "Por que não consigo excluir um registro?", "Vínculos financeiros e cupons emitidos podem proteger o histórico. Use inativação, suspensão ou cancelamento conforme o módulo. Acessos, assinaturas e cobranças são preservados; não tente recriar cadastros para contornar o bloqueio."],
  ["Cupons", "Desativar uma oferta afeta os cupons já emitidos?", "Pode impedir também o resgate, pois a disponibilidade atual é conferida no caixa. Alinhe a interrupção com a empresa. Já o simples esgotamento do saldo impede novas emissões sem invalidar, por si só, os cupons existentes."],
  ["Notificações", "Como ativo o push e testo o recebimento?", "Abra o sino, escolha Ativar notificações neste dispositivo e permita no navegador. Use Enviar teste. A inscrição é por conta e dispositivo; apenas permitir no navegador não garante o cadastro no servidor. Chrome e Edge de computador são as referências de uso."],
  ["Rotina", "A exportação CSV é um backup?", "Não. O CSV exporta os campos da listagem filtrada para consulta. Não inclui todo o banco nem substitui o processo de backup e recuperação. Proteja arquivos que contenham dados pessoais e comerciais."],
  ["Suporte", "O que envio à TI quando houver um erro?", "Informe página, usuário afetado sem senha, empresa ou registro, horário, ação e mensagem apresentada. Antes de repetir uma gravação, confira se o registro já foi salvo. Nunca envie arquivos de configuração, senhas ou tokens."],
];
const adminQuestions: Question[] = [
  ["Administração", "Como crio o acesso de um anunciante?", "Em Acessos, crie uma conta ativa sem Permitir acesso ao backoffice. Depois abra Anunciantes e associe a Conta de acesso ao responsável correto. Confira os estabelecimentos vinculados antes de entregar o login."],
  ["Administração", "Como redefino uma senha?", "Em Acessos, edite a conta comum e preencha Nova senha. Deixe o campo vazio para preservar a senha atual. A conta de superadministrador é protegida nessa tela e exige suporte técnico para sua própria alteração."],
  ["Administração", "As contas backoffice e ti podem gerenciar acessos?", "Elas operam cadastros, conteúdo e financeiro, mas a criação e a alteração de contas exigem superadministrador. Para revogar uma conta comum, desative-a e preserve seus vínculos."],
];

export function Faq({ profile, superuser = false }: { profile: "public" | "advertiser" | "team"; superuser?: boolean }) {
  const [query, setQuery] = useState("");
  const questions = profile === "public" ? publicQuestions : profile === "advertiser" ? advertiserQuestions : [...teamQuestions, ...(superuser ? adminQuestions : [])];
  const visible = questions.filter(item => normalizeSearch(item.join(" ")).includes(normalizeSearch(query)));
  return <section id="faq" className="rounded-2xl border border-stone-200 bg-white p-5 text-stone-800 sm:p-8" aria-label="Perguntas frequentes">
    <p className="text-xs font-semibold uppercase tracking-widest text-amber-700">Ajuda · {profile === "public" ? "Guia público" : profile === "advertiser" ? "Anunciante" : superuser ? "Administração" : "Equipe de gestão"}</p>
    <h2 className="mt-2 text-2xl font-bold">Perguntas frequentes</h2>
    <p className="mt-2 text-sm text-stone-600">{profile === "public" ? "Encontre respostas para aproveitar o Guia." : "Orientações para as tarefas do dia a dia."}</p>
    <label className="mt-5 block text-sm font-medium">Buscar no FAQ
      <input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Digite uma dúvida ou assunto" className="mt-2 block w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-base outline-none focus:border-amber-600 focus:ring-2 focus:ring-amber-100" />
    </label>
    <p role="status" className="my-3 text-xs text-stone-500">{visible.length} pergunta(s)</p>
    <div>{visible.map(([category, question, answer]) => <details key={question} className="group border-t border-stone-200 py-1">
      <summary className="cursor-pointer rounded px-1 py-4 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-amber-600"><span className="mr-2 text-xs font-normal text-amber-700">{category}</span>{question}</summary>
      <p className="pb-5 pl-1 pr-3 text-sm leading-relaxed text-stone-600">{answer}</p>
    </details>)}</div>
    {!visible.length && <div className="py-5 text-sm"><p>Nenhuma pergunta encontrada. Tente outro termo.</p><button onClick={() => setQuery("")} className="mt-3 font-semibold text-amber-800 underline">Limpar busca</button></div>}
  </section>;
}
