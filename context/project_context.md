# Contexto do Projeto - Doçura de Esperança

## Propósito

Doçura de Esperança é um aplicativo de catálogo e reservas derivado do projeto Maphi_Vendas. O objetivo é permitir que clientes visualizem os produtos disponíveis, escolham sabores ou itens, quantidades e pontos de retirada, enquanto o dono administra estoque, locais e reservas.

O projeto atual é uma PWA construída em Python com Flet. Não é um backend Python executado no navegador diretamente: o build gera uma aplicação WebAssembly estática publicada pelo Firebase Hosting.

## Perfis

### Cliente

- Pode consultar catálogo e locais públicos.
- Precisa autenticar para criar reservas e acessar seu perfil.
- Pode visualizar e cancelar suas reservas.
- Usa e-mail/senha; Google Sign-In está temporariamente oculto até a validação do provedor e dos domínios no Firebase.

### Dono

- Precisa de perfil autenticado com `role = 'DONO'` no Supabase.
- Pode administrar tipos de produto, produção/estoque, locais e reservas.
- Pode visualizar reservas e atualizar estados administrativos.
- Envia imagens dos produtos ao Firebase Storage.

## Tecnologias

- Python 3.10+
- Flet
- Firebase Authentication
- Firebase Storage
- Firebase Cloud Functions
- Firebase Hosting
- PostgreSQL/Supabase
- Psycopg

## Estrutura

- `src/main.py`: ponto de entrada Flet.
- `src/application.py`: classe principal e coordenação das telas.
- `src/app_config.py`: título, tema e configuração pública.
- `src/docura_api.py`: chamadas à Cloud Function.
- `src/firebase_rest.py`: autenticação e integrações REST.
- `src/features/auth/`: autenticação, sessão e conta.
- `src/features/catalog/`: catálogo público e administrativo.
- `src/features/inventory/`: entrada e remoção de estoque.
- `src/features/pickup_spots/`: locais e janelas de retirada.
- `src/features/reservations/`: criação, listagem e cancelamento de reservas.
- `functions/api.py`: regras HTTP, banco e autorização.
- `context/schema_supabase.sql`: banco novo.
- `context/migration_supabase_app_alignment.sql`: alinhamento de banco existente.
- `tests/`: testes por aplicação, feature e infraestrutura.

## Modelo de dados

Entidades principais:

- `users`: identidade Firebase, dados de contato e papel.
- `item_types`: tipos/sabores disponíveis no catálogo.
- `items`: unidades físicas individuais de estoque.
- `pickup_spots`: locais e períodos de retirada.
- `reservations`: reserva agrupada de um cliente.
- `reservation_items`: unidades reservadas e snapshots de preço e descrição.

Estados relevantes:

- Papel: `DONO`, `CLIENTE`.
- Unidade: `DISPONIVEL`, `RESERVADO`, `VENDIDO`, `VENDIDO_PRESENCIAL`, `EM_OFERTA_PRESENCIAL`, `REMOVIDO`.
- Reserva: `ATIVA`, `CONCLUIDA`, `CANCELADA`.

## Regras de domínio

- Catálogo público não exige autenticação.
- Perfis e reservas exigem Firebase ID token.
- Operações administrativas dependem do papel autoritativo no PostgreSQL.
- Uma reserva pode incluir vários tipos de produto e quantidades.
- Reserva e baixa de estoque devem ser atômicas.
- A operação de criação registra o preço no momento da reserva.
- Cancelamento ativa novamente as unidades vinculadas.
- A remoção administrativa altera apenas unidades disponíveis.
- Unidades reservadas não podem ser removidas sem cancelar reservas relacionadas.
- Locais possuem janela de chegada/saída com fuso horário.
- Janelas inválidas não ficam disponíveis ao cliente.
- Histórico deve ser preservado por snapshots e exclusão lógica.

## Configuração

Novas configurações públicas usam `DOCURA_DE_ESPERANCA_*`. Existe fallback temporário para `MAPHI_*` para preservar instalações derivadas do projeto anterior.

Não publique no build:

- `SUPABASE_DB_URL`.
- Credenciais de service account.
- Refresh tokens.
- Segredos ou private keys.

O secret de banco pertence ao Secret Manager da Cloud Function.

## Fluxos críticos

### Sessão

1. O usuário faz login pelo Firebase.
2. A aplicação recebe ID token e refresh token.
3. O refresh token é salvo apenas nas preferências persistentes do dispositivo.
4. Na abertura futura, a sessão é renovada.
5. Logout remove a sessão persistida.

### Reserva

1. Cliente consulta estoque e locais disponíveis.
2. Seleciona produtos e quantidades.
3. Envia uma única operação à API com o ID token.
4. A função valida preço, estoque e local dentro de uma transação.
5. A reserva e seus itens são persistidos com snapshots.
6. As unidades escolhidas passam para `RESERVADO`.

### Cancelamento

1. Usuário ou dono identifica uma reserva ativa.
2. A função verifica autorização.
3. A reserva passa para `CANCELADA`.
4. As unidades passam novamente para `DISPONIVEL`.

## Diretrizes para novas alterações

- Mantenha MVC por feature.
- Não acesse o Supabase diretamente pelo cliente.
- Não confie em papel ou preço enviado pelo cliente.
- Preserve compatibilidade com Python 3.10+ e Flet.
- Use nomes novos `DocuraEsperanca*` e `DOCURA_DE_ESPERANCA_*`.
- Não reutilize nomes antigos em novos arquivos ou interfaces.
- Adicione testes focados em regras adicionadas ou corrigidas.
- Execute antes da entrega:
  - `.\.venv\Scripts\python.exe -m pytest`
  - `.\.venv\Scripts\python.exe -m pip check`
  - `git diff --check`

## Estado conhecido

O rebranding técnico foi aplicado no código e na documentação principal. Alterações no servidor, migrações do banco e publicação no Firebase dependem de validação e credenciais externas. Não presumir que ambientes remotos já refletem esta árvore local.
