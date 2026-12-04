# Logo publicada em produção — 23/09/2026

A logo fornecida pelo responsável foi aplicada no portal, rodapé, páginas de empresas, acessos e painéis de administração/anunciante e no ícone da aba. O JPEG original está incorporado aos arquivos SVG; o enquadramento elimina as margens na apresentação sem redesenhar a marca.

O build completo atual do frontend foi publicado nas contas `app33` e `gca-backend`, nesta última em `www/backoffice_frontend`. Foram verificados 22 arquivos por destino, com 13 substituições em cada um. Assets foram instalados antes do `index.html`, com substituição atômica por arquivo e reversão automática em caso de falha durante a instalação. Não houve mudança de banco, migrações ou configuração de servidor nesta publicação.

- Pacote: `output/logo/frontend-logo.zip`.
- SHA-256: `992cc12e921eff78be815f1552a4a334114b1dbcc736d16e79c5e0b284f4d60a`.
- Backup público: `/home/app33/frontend-992cc12e921e-odio7qt8`.
- Backup do frontend da API: `/home/gca-backend/frontend-992cc12e921e-pa7ycz2q`.
- Registros de instalação: `output/logo/deployment.json`; cada backup remoto também contém `installation.json` e `previous.json`.

TypeScript e build aprovados. O monitor de produção confirmou disponibilidade HTTPS do domínio principal, dos dois subdomínios de empresas e da API, além de 404 sem página de depuração nas rotas desconhecidas verificadas. As evidências visuais estão em `output/logo/production-1440.png` e `output/logo/production-390.png`.

A orientação de incluir publicação em produção nas próximas entregas está registrada em `AGENTS.md`. Este deploy cobre as alterações concluídas do frontend; as dependências e homologações ainda abertas no fechamento técnico continuam sendo acompanhadas separadamente.
