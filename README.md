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
.\.venv\Scripts\python.exe -m pip install "flet[test]>=1.1.2" "flet-cli>=1.1.2" "flet-web>=1.1.2" "tzdata>=2024.2"
.\.venv\Scripts\flet.exe debug web --include .env --include assets -d edge -- --web-port 5000
```

O controle FCM é uma extensão Flutter compilada com o cliente Web do Flet.
Por isso, use `flet debug web` para desenvolvimento ou gere o pacote com
`flet build web`; `flet run --web` usa um cliente genérico sem essa extensão.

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
- `FCM_VAPID_KEY`
- `DOCURA_DE_ESPERANCA_API_URL` opcional

As chaves antigas prefixadas por `MAPHI_` continuam aceitas como fallback temporário de compatibilidade. Não coloque senha, conta de serviço ou `SUPABASE_DB_URL` no `.env` do cliente.

`FCM_VAPID_KEY` é a chave pública Web Push do Firebase Cloud Messaging, obtida em **Firebase Console → Configurações do projeto → Cloud Messaging → Web Push certificates**. Ela não é uma credencial privada. Cadastre-a também como variável `FCM_VAPID_KEY` em **GitHub → Settings → Secrets and variables → Actions → Variables**.

Depois do login, use **Ativar notificações** no menu da conta e aceite a
permissão do navegador. O pedido é executado pelo cliente Flutter na janela
principal do navegador; o Python do build estático roda em um Worker e não pode
acessar `window`. O service worker FCM fica sob `/fcm/` para não substituir o
service worker PWA do Flutter.

Ao testar um build local servido por `flet serve`, configure também
`DOCURA_DE_ESPERANCA_API_URL=https://docura-e-esperanca-app.web.app` no `.env`.
Sem essa URL, o app tenta enviar as rotas `/api/v1` ao servidor estático local,
que não aceita operações POST.

O segredo de banco é configurado separadamente:

```powershell
firebase functions:secrets:set SUPABASE_DB_URL
```

O login com Google está temporariamente oculto na interface porque ainda não foi validado/configurado no Firebase. Use e-mail e senha; não reative o botão antes de habilitar o provedor no Firebase Authentication e validar os domínios autorizados.

## Banco de dados

Para um banco novo, execute `context/schema_supabase.sql` no SQL Editor do Supabase.

Para um banco criado pela versão anterior, revise e aplique `context/migration_supabase_app_alignment.sql` antes de publicar a nova função.

Para habilitar notificações neste banco, execute também `context/migration_supabase_notifications.sql` no SQL Editor do Supabase. Ela cria a tabela privada de tokens FCM; a Function registra e envia notificações sem expor tokens ao cliente.

Para registrar a forma de pagamento nas reservas existentes, execute
`context/migration_supabase_reservation_payment.sql` no SQL Editor do Supabase
antes de publicar a nova versão da Function. Reservas antigas ficam marcadas
como “Não informada”.

Para adicionar categorias aos sabores e preservar a categoria nos itens de
reservas existentes, execute
`context/migration_supabase_item_categories.sql` no SQL Editor do Supabase
antes de publicar a nova versão da Function. Sabores atuais recebem a
categoria “Outros”.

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
- `POST|DELETE /api/v1/notifications/token`

Rotas administrativas exigem `public.users.role = 'DONO'`:

- `/api/v1/admin/item-types`
- `/api/v1/admin/items`
- `/api/v1/admin/pickup-spots`
- `/api/v1/admin/reservations`

## Build e deploy

O build Web gerado fica em `build/web`.

O `.env` da raiz não é incluído automaticamente porque o diretório da aplicação
Flet é `src`. Para gerar um build local com Firebase, copie temporariamente o
`.env` para `src` e inclua-o no pacote. O arquivo deve conter somente variáveis
públicas do cliente; nunca inclua `SUPABASE_DB_URL` ou credenciais privadas.

```powershell
if (Test-Path src\.env) {
    throw "src\.env já existe; preserve-o e confira sua configuração antes do build."
}
Copy-Item .env src\.env
try {
    $env:PYTHONUTF8 = "1"
    .\.venv\Scripts\flet.exe build web --include .env --yes
} finally {
    Remove-Item -LiteralPath src\.env
}
firebase deploy --only hosting
```

Para testar o build localmente antes do deploy, execute:

```powershell
flet serve build\web --port 5000
```

O comando serve o pacote compilado em `http://localhost:5000`; essa origem já é
permitida pela API. Interrompa-o com `Ctrl+C` quando terminar. O build já contém
as configurações públicas empacotadas a partir de `src\.env`.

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

## Notificações Web Push

O Web/PWA usa Firebase Cloud Messaging. O usuário ativa as notificações pelo menu da conta; a permissão do navegador é solicitada apenas após esse clique. O token é associado à conta em `public.fcm_tokens` e enviado pelo backend com Firebase Admin SDK. Ao sair, o token do navegador é desassociado da conta. Notificações recebidas com o app aberto aparecem como avisos temporários; em segundo plano, o service worker exibe a notificação do navegador.

Eventos enviados:

- nova reserva para contas `DONO` com notificações ativadas;
- conclusão ou cancelamento pelo dono para o cliente da reserva (inclusive cancelamentos causados pela remoção de um local de retirada);
- novo sabor ativo e novas unidades para clientes que ativaram notificações.

Depois de aplicar a migração do Supabase e cadastrar `FCM_VAPID_KEY` no `.env` local e nas Actions variables do GitHub, publique a Function e o Hosting. A chave VAPID é pública; não use a chave privada da conta de serviço no cliente.

## Pagamento da reserva

Ao confirmar uma reserva, o cliente escolhe Pix, dinheiro ou cartão (crédito ou
débito). Para dinheiro, pode informar opcionalmente “troco para” com o valor da
nota (por exemplo, R$ 50,00); esse valor precisa ser maior que o total da
reserva. A forma escolhida e o troco solicitado aparecem nos detalhes da
reserva para o cliente e para o dono. Essa pergunta aparece somente quando um
cliente faz a reserva; reservas criadas pelo dono não solicitam forma de
pagamento.
