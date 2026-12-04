# Preparação do banco para início de operação

Limpeza executada em produção por solicitação do responsável. Todos os anunciantes, empresas, anúncios, mídias cadastradas no banco, métricas, avaliações, cupons, resgates, vínculos financeiros, eventos, telefones, notificações, assinaturas push e histórico de e-mail beta foram removidos. Sessões anteriores foram invalidadas.

Restaram exatamente três usuários ativos:

- `admin`: superadministrador.
- `backoffice`: acesso operacional ao backoffice.
- `ti`: acesso operacional ao backoffice.

As três contas receberam a senha inicial indicada pelo responsável, sem registrá-la neste documento. Autenticação real por HTTPS validada para todas; consultas autenticadas de empresas, anunciantes e anúncios retornaram listas vazias.

Preservados PostgreSQL, configurações da aplicação, permissões internas do Django, 8 categorias e 23 tags. Nenhum plano comercial estava cadastrado. `DEBUG` não foi alterado nesta operação.

A operação já havia gerado uma cópia privada de segurança antes da mensagem posterior dispensando backup. Nenhum novo backup foi solicitado após essa orientação. A limpeza do banco não apaga arquivos de backups anteriores da hospedagem.
