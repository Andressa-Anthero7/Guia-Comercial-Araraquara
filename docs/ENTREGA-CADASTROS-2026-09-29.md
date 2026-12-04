# Entrega de cadastros e edições — 29/09/2026

> **Ampliação posterior do escopo:** Avaliações foram testadas em produção, push foi concluído e recebido no Chrome de teste, e Visão Geral foi conferida/corrigida na [entrega 2.3.3](ENTREGA-AVALIACOES-PUSH-2026-09-29.md). As limitações abaixo registram a primeira rodada.

Escopo definido pelo responsável: validar as rotinas de cadastro e edição do backoffice. PostgreSQL, tags/marketing e push ficam para etapas posteriores; DEBUG fica por último. Este aceite funcional não substitui a correção operacional de DEBUG nem a homologação das integrações externas.

**Resultado: aprovados os cenários de cadastro e edição deste escopo.** Os 12 módulos passaram com API real em banco temporário; 11 foram repetidos em produção. Não foi encontrada falha funcional que exigisse alteração da aplicação publicada. Os testes não representam todas as combinações possíveis de campos, dispositivos e volume.

## Rotinas exercitadas

| Módulo | Cadastro e edição com API e banco reais | Repetição na produção |
| --- | --- | --- |
| Categorias | Nome, descrição, ícone, ordem e situação | Aprovada, categoria inativa |
| Estabelecimentos | Dados, categoria, endereço, contatos, plano e persistência | Aprovada, empresa inativa |
| Acessos | Criar conta, editar nome/senha e desativar | Aprovada, conta temporária |
| Anunciantes | Responsável, telefone, observações e vínculos com empresa/conta | Aprovada |
| Planos | Preço, periodicidade, limites e descrição | Aprovada, plano inativo |
| Anúncios | Conteúdo, chamada, período e situação | Aprovada, sem publicação |
| Cupons | Empresa, código, descrição, período e situação | Aprovada, cupom inativo |
| Eventos | Descrição, local, data/hora e situação | Aprovada, evento não publicado |
| Telefones úteis | Número, descrição, tipo, ordem e situação | Aprovada, contato inativo |
| Avaliações | Cadastro e edição de autor, comentário e nota; aprovação na suíte de API/interface | Banco temporário; criação pública dispararia push |
| Assinaturas | Vínculos, preço, datas, renovação e cancelamento | Aprovada, sem renovação automática |
| Cobranças | Valores, desconto, juros, datas, pagamento e reabertura | Aprovada, sem transação bancária |

A validação pelo navegador cria os registros, abre novamente cada formulário, recarrega a página, edita, salva e confere tanto a interface quanto a API. Não usa respostas simuladas nesses cenários. O cadastro guiado gratuito/pago e as operações de capa/galeria são exercitados adicionalmente no banco temporário, incluindo criação do contrato no plano pago e edição posterior do anúncio.

## Preservação da produção

- Conta administrativa temporária, prefixo aleatório e backup íntegro antes das escritas.
- Nenhum destinatário de e-mail preenchido; nenhum conteúdo de teste publicado.
- Após a execução, registros e sessões de teste removidos. Comparação dos registros existentes antes/depois: nenhuma alteração. Nenhum registro adicional restante nas tabelas comparadas.
- Backup de segurança: `/home/gca-backend/deploy-backups/qa-bc6ec7d0013a.sqlite3`. Não restaurar esse banco sobre gravações posteriores.
- Evidências locais: `output/backoffice-v2/crud-20260929/browser.log` e `cleanup.json`.
- [Resultado consolidado da execução de produção](records/2026-09-29-crud/production.json).

## Verificação automatizada

- 77 testes Django aprovados, com banco de teste descartável.
- 12 cenários de interface administrativa aprovados: 11 na primeira execução e o cenário de pagamento/moderação após corrigir o seletor ambíguo do teste. Esses cenários utilizam API simulada e complementam, sem substituir, os testes com API real.
- TypeScript aprovado (`npm run lint`).
- O cadastro guiado gratuito/pago, fotos do portal e a edição pela área do anunciante passaram com API real. A execução conjunta registrou uma falha de tempo de espera ao recarregar a cobrança; o teste passou a aguardar explicitamente o formulário antes de conferir seus campos. O [registro dessa rodada](records/2026-09-29-crud/integration-first-run.json) foi preservado.
- A [rodada final dos 12 módulos](records/2026-09-29-crud/integration-final.json) passou sem falhas, incluindo baixa/reabertura da cobrança, cancelamento da assinatura e desativação da conta. Uma repetição intermediária foi interrompida por navegação abortada durante atualização de arquivo; a rodada final foi executada sem alterações nos arquivos durante os testes.
- Resultado consolidado das integrações: seis cenários aprovados (um percorre os 12 módulos, dois percorrem o cadastro guiado e três cobrem portal/área do anunciante). Os cinco últimos passaram na execução conjunta; o cenário dos 12 módulos passou na repetição final.

## Recuperação de senha

A recuperação por e-mail já está implementada para anunciantes ativos e o SMTP está configurado. Permanece pendente a homologação em produção a partir da mensagem realmente recebida: abrir o link, trocar a senha, rejeitar o reuso e entrar com a senha nova. Os testes automatizados da API cobrem essas regras, mas não comprovam recebimento na caixa postal.

Esse fluxo não atende contas administrativas. A tela Acessos permite ao superadministrador redefinir senhas de contas comuns; o superadministrador é protegido contra edição por essa tela.

## Alterações desta entrega

Adicionados testes de integração para os 12 módulos e o cadastro guiado, além de ferramentas para executar a auditoria de produção com backup, conta isolada e limpeza. O usuário administrativo do banco temporário passou a superadministrador para permitir testar Acessos. Corrigido um seletor de teste que confundia o filtro de avaliações com a caixa de aprovação.

Nenhuma correção no código funcional publicado foi necessária nos cenários concluídos. As alterações são ferramentas de validação e documentação; não exigem substituir a aplicação de produção nem alterar sua configuração.
