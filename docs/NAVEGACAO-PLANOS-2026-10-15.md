# Navegação por benefício do plano — 15/10/2026

Regra corrigida: anunciante gratuito é visualizado em modal na página inicial. Página individual é exclusiva de plano pago com benefício de página personalizada vigente. A alteração de SEO de 14/10 havia disponibilizado indevidamente páginas para gratuitos.

## Implementação

- Nome e botão Ver dos cartões gratuitos abrem o modal sem sair da inicial. Links compartilhados usam /?visualizar=<slug> e reabrem o modal após recarregar. O fechamento remove o parâmetro.
- URLs antigas /empresa/<slug>/ e /?empresa=<slug-ou-id> de gratuitos redirecionam à inicial com o modal, preservando parâmetros de campanha. O parâmetro visualizar evita o redirecionamento 301 antigo que pode estar armazenado no navegador. O novo redirecionamento é temporário porque a elegibilidade muda com o plano.
- Pagantes elegíveis mantêm a página própria, preferindo o subdomínio cadastrado. O frontend também impede renderizar uma página individual para gratuitos.
- O backend verifica o benefício vigente usando as mesmas condições de assinatura do módulo benefits: plano pago, assinatura e anunciante ativos, datas válidas e página incluída. Assinatura vencida não recupera o benefício pelo indicador manual antigo.
- O sitemap contém apenas a inicial e as páginas de empresas elegíveis. Gratuitos continuam presentes no HTML público do catálogo da inicial, com links ao modal. O canonical da inicial permanece sem parâmetros.
- Links públicos nos painéis de gestão e anunciante seguem a mesma regra.

## Validação e publicação

TypeScript e build Vite aprovados. Onze testes de backend aprovados: HTML, metadados, sitemap, redirecionamentos, gratuitos, downgrade, assinatura vigente/vencida, benefício desativado, 404, noindex, subdomínio e número constante de consultas. Navegador local validou modal pelo nome e botão Ver, link direto, recarga, fechamento, visualização móvel e página paga; nenhum erro JavaScript.

Publicação: python deployment/publish_plan_navigation.py. Usa os publicadores existentes, com backup, verificação de hashes, frontend com assets antes do index e preservação das configurações da hospedagem. Sem migrações ou alterações de cadastros. As visitas de teste passam pelas métricas normais do produto.

Reversão: python deployment/publish_plan_navigation.py --rollback. Os registros e backups ficam em docs/records/2026-10-15-plan-navigation. A reversão verifica alterações posteriores antes de restaurar arquivos.

A atualização dos resultados já indexados no Google depende de novo rastreamento; os endereços antigos de gratuitos passam a abrir a inicial com modal imediatamente no servidor.

Produção confirmada após publicação: seis grupos de verificações aprovados, sem erros JavaScript. Catálogo com 426 empresas ativas; sitemap com sete URLs (inicial e seis páginas com benefício pago). Amostras: 100% Rações Pet Shop abriu no modal da inicial; Carmelo consertos e reparos abriu a página própria. Evidências: production-verification.json e production-free-modal.png na pasta de registros desta entrega.
