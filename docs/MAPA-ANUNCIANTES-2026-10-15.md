# Mapa de anunciantes — 15/10/2026

## Reativação e publicação — 27/11/2026

Em 27/11/2026, o responsável autorizou explicitamente incluir o mapa em produção, substituindo a restrição local anterior. O frontend foi publicado nos dois destinos e validado no domínio público. A API de mapa, a chave e as configurações já estavam ativas e correspondiam ao código local; a publicação não alterou backend, banco de dados nem credenciais.

O carregamento dos marcadores agora é progressivo: numa simulação local com 320 anunciantes, os primeiros 300 marcadores apareceram enquanto o lote final ainda carregava. O componente do mapa continua sendo carregado sob demanda e gera um chunk de 19,26 kB (7,63 kB gzip).

Validação local: TypeScript, build Vite e cinco verificações de navegador para mapa, proximidade, links, localização negada, busca e layout mobile. Validação de produção: seis verificações passaram, incluindo Google Maps real, ordenação por proximidade, busca, mobile, SEO, robots e sitemap. A conferência adicional confirmou o ícone dourado com estrela para anunciantes pagos e ausência de overflow horizontal em desktop e mobile. No teste de proximidade, 468 anunciantes ficaram no raio de 3 km e 17 sem posição confirmada continuaram disponíveis na lista.

Registro desta publicação: `docs/records/2026-11-27-business-map/`. Reversão: `python deployment/publish_business_map.py --rollback`.

## Situação em 15/10/2026: somente desenvolvimento

Publicação revertida em 15/10/2026 a pedido explícito do responsável. Frontends e backend de produção restaurados pelos backups desta entrega, sem alterar cadastros. A implementação permanece local para testes e apresentação. Para esta funcionalidade, não publicar novamente sem aprovação explícita do responsável. O registro de publicação abaixo é histórico e foi sucedido pela reversão em `records/2026-10-15-business-map/rollback.json`.

Alternância Lista/Mapa na seção de anunciantes, preservando pesquisa, categoria e bairro. O Google Maps é carregado somente quando o visitante abre a visualização de mapa. Todos os anunciantes publicados com endereço confirmado participam; marcadores dourados identificam planos pagos.

O botão Perto de mim solicita localização pelo navegador e ordena a lista do mapa por distância aproximada em linha reta (Haversine). Exibe a precisão informada pelo dispositivo e permite remover a localização. Permissão negada, indisponibilidade e timeout têm mensagens próprias. A localização do visitante não é enviada à API do Guia nem gravada em banco ou armazenamento do navegador. O mapa utiliza o serviço externo Google Maps. Como chegar abre uma rota pelo endereço cadastrado; empresas gratuitas abrem o modal existente e empresas pagas mantêm suas páginas.

## Coordenadas e configuração

Não há migração nem alteração dos cadastros. `/api/map/locations/` aceita até oito IDs por consulta e só consulta endereços de empresas publicadas. O navegador carrega os lotes progressivamente, cancelando a sequência quando filtros ou visualização mudam. Endereços sem número e resultados sem confirmação da cidade/precisão de endereço não recebem marcadores ou distâncias. A lista normal continua disponível.

Geocoding API do Google com cache em arquivo compartilhado entre workers e trava para evitar consultas simultâneas duplicadas. Coordenadas expiram em 29 dias; endereço alterado gera outra chave. Falta de resultado tem cache de uma hora; erros do provedor não são tratados como coordenadas inexistentes. A atualização ocorre sob demanda ao abrir o mapa, inclusive para novos cadastros. Cache: diretório `business-map-cache` ao lado do diretório Django, fora da raiz pública.

Credencial autorizada do projeto irmão `alytha_crop_sense`, transportada por SSH para `www/.env.maps` no backend. O arquivo é ignorado pelo Git; a chave não integra o código-fonte nem o bundle. `/api/map/config/` entrega a credencial pública de navegador necessária ao SDK JavaScript. Outras credenciais do projeto irmão não são copiadas.

## Validação e publicação

TypeScript e build Vite aprovados. Dezoito testes Django de mapa/SEO aprovados, incluindo cache, alteração de endereço, rejeição de cidade incorreta/posição genérica, ausência de número, limitação de lote e proteção de rascunhos. Fórmula de distância conferida com distância zero, um grau no equador e pontos antípodas.

Teste local de navegador usa SDK Google Maps real e posições controladas para testar ordenação, recusa de permissão, pesquisa, links e tela móvel. A verificação de produção utiliza API e geocodificação reais. Evidências em `records/2026-10-15-business-map/`, script `deployment/verify_business_map.cjs`.

Publicador: `python deployment/publish_business_map.py`. Usa o procedimento existente, com backups de backend e de ambos os destinos de frontend, instalação de assets antes do HTML, checks e reversão automática se a validação falhar. Reversão manual: `python deployment/publish_business_map.py --rollback`, protegida contra sobrescrever alterações posteriores. Banco e configurações existentes da hospedagem são preservados.

Publicação concluída e validada: 416 dos 428 anunciantes ativos com posição confirmada; 12 sem posição confirmada permanecem na lista normal. Os seis grupos de verificações de produção passaram, sem erros JavaScript capturados. Screenshot móvel real em `records/2026-10-15-business-map/production-mobile.png`. Página inicial, backoffice e subdomínio Carmelo responderam 200; SSR/canonical da página inicial e noindex administrativo preservados.
