# Doçura de Esperança

Aplicação web em Python com Flet para catálogo, produção, reservas e retirada de produtos da loja **Doçura de Esperança**.

Este projeto foi derivado do Maphi_Vendas. A estrutura arquitetural foi preservada, mas o branding, os nomes de módulos, classes e novas configurações devem usar `Doçura de Esperança` e `docura_de_esperanca`.

## Visão geral

A aplicação atende dois perfis:

- **Cliente**: consulta o catálogo público, escolhe produtos e quantidades, seleciona um local de retirada e cria ou cancela reservas.
- **Dono**: administra catálogo, estoque, locais de retirada e reservas.

## Stack

- Flet para interface e build WebAssembly/PWA.
- Firebase Authentication para conta e sessão.
- Firebase Storage para imagens dos produtos.
- Firebase Hosting para arquivos estáticos e roteamento da API.
- Firebase Cloud Functions em Python para backend.
- PostgreSQL no Supabase para dados transacionais.

O cliente não acessa diretamente a API REST do Supabase. Todas as operações de catálogo, estoque, locais, reservas e perfis passam pela Cloud Function.

## Arquitetura

O projeto segue MVC por feature:

- `src/application.py`: aplicação principal e coordenação entre features.
- `src/docura_api.py`: cliente da API da loja.
- `src/firebase_rest.py`: integrações REST com Firebase.
- `src/features/*/*_logic.py`: modelos, regras de negócio e controllers.
- `src/features/*/*_view.py`: interfaces Flet.
- `functions/api.py`: rotas HTTP e regras de autorização.
- `functions/main.py`: entrada da Cloud Function.
- `context/schema_supabase.sql`: schema PostgreSQL.
- `context/project_context.md`: contexto detalhado para retomada por outra IA.

Fluxo principal:

`View -> controller da feature/aplicação -> API/serviço -> banco -> View`

## Executar localmente

Windows / PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install "flet>=1.1.2" "tzdata>=2024.2"
.\.venv\Scripts\flet.exe run --web
```

Para a suíte de testes:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests\features\catalog
```

## Configuração Firebase

Defina no `.env` da raiz as configurações públicas do Firebase. Para novas instalações, use as chaves:

- `DOCURA_DE_ESPERANCA_FIREBASE_API_KEY`
- `AUTH_DOMAIN`
- `PROJECT_ID`
- `STORAGE_BUCKET`
- `MESSAGING_SENDER_ID`
- `APP_ID`
- `MEASUREMENT_ID`
- `DOCURA_DE_ESPERANCA_API_URL` opcional

As chaves antigas prefixadas por `MAPHI_` continuam aceitas como fallback temporário de compatibilidade. Não coloque senha, conta de serviço ou `SUPABASE_DB_URL` no `.env` do cliente.

O segredo de banco é configurado separadamente:

```powershell
firebase functions:secrets:set SUPABASE_DB_URL
```

Para Google Sign-In, habilite Google no Firebase Authentication e autorize os domínios usados no ambiente.

## Banco de dados

Para um banco novo, execute `context/schema_supabase.sql` no SQL Editor do Supabase.

Para um banco criado pela versão anterior, revise e aplique `context/migration_supabase_app_alignment.sql` antes de publicar a nova função.

Regras importantes:

- Estoque individual é separado do tipo de produto.
- Reservas podem conter vários produtos e quantidades em uma única transação.
- Preços aplicados são registrados como snapshots da reserva.
- Cancelamentos restauram unidades disponíveis.
- Exclusões administrativas preservam registros por meio de exclusão lógica.
- Locais precisam usar datas ISO 8601 com fuso horário.

## API

Principais rotas públicas:

- `GET /api/v1/catalog`
- `GET /api/v1/pickup-spots`
- `GET /api/v1/health`

Rotas autenticadas:

- `GET|POST /api/v1/profile`
- `GET|POST /api/v1/reservations`
- `POST /api/v1/reservations/{id}/cancel`

Rotas administrativas exigem `public.users.role = 'DONO'`:

- `/api/v1/admin/item-types`
- `/api/v1/admin/items`
- `/api/v1/admin/pickup-spots`
- `/api/v1/admin/reservations`

## Build e deploy

O build Web gerado fica em `build/web`.

```powershell
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\flet.exe build web --include .env
firebase deploy --only hosting
```

Depois de alterações no backend:

```powershell
firebase deploy --only functions:api
```

Para publicar o conjunto completo:

```powershell
firebase deploy --only functions,hosting,storage
```

As regras do Storage e o CORS do bucket são configurações separadas. Para que
as imagens remotas sejam carregadas pela aplicação Web, aplique também o CORS
ao bucket (requer Google Cloud CLI autenticado no projeto):

```powershell
$bucket = "gs://docura-e-esperanca-app.firebasestorage.app"
gcloud storage buckets update $bucket --cors-file=storage.cors.json
gcloud storage buckets describe $bucket --format="yaml(cors_config)"
```

Consulte [context/project_context.md](context/project_context.md) antes de novas alterações arquiteturais.
