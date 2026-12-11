# Produção (`prod`)

Arquivos ativos capturados diretamente das duas aplicações do Guia.

- `api/`: código Django e frontend compilado servido pelo backend.
- `public/`: frontend público compilado e seus assets ativos.
- `host-manifest.json`: SHA256 de cada arquivo capturado no host.

O banco, uploads de clientes, `.env`, configurações privadas, certificados e
`project/settings.py` pertencem à hospedagem e ficam fora desta branch.

O código editável fica em `dev`. Após publicação aprovada e verificada, o pipeline
captura o host novamente e registra o resultado nesta branch. O commit de origem
e os backups constam no registro de cada publicação.

Snapshots antigos continuam acessíveis pela tag `archive/2026-12-11/prod`.
