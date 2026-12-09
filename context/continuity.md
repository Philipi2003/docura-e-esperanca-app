# Continuidade da Doçura de Esperança

Atualizado em 08/12/2026.

## Estado atual

O projeto é uma PWA derivada do Maphi_Vendas e agora identificada como **Doçura de Esperança**.

A base técnica atual é:

- Flet WebAssembly/PWA.
- Firebase Authentication.
- Firebase Storage.
- Firebase Hosting.
- Cloud Functions em Python.
- PostgreSQL no Supabase.

Arquitetura MVC organizada por feature:

- Views em `src/features/*/*_view.py`.
- Models, regras e controllers em `src/features/*/*_logic.py`.
- Coordenação geral em `src/application.py`.
- Integração da API em `src/docura_api.py`.
- Integração Firebase REST em `src/firebase_rest.py`.

## Dados e backend

- A API usa Firebase Admin para validar ID tokens.
- A autorização administrativa usa `public.users.role = 'DONO'`.
- O banco é acessado diretamente pela Cloud Function por `SUPABASE_DB_URL`.
- Catálogo, estoque, locais e reservas não são gravados pela API REST do Supabase.
- Reservas são processadas de forma transacional.
- Preços, nomes de cliente e dados dos locais são preservados por snapshots.
- Estoque disponível e reservado são controlados por status.
- Exclusões de reservas e locais são preferencialmente lógicas.

## Branding e compatibilidade

O projeto passou por rebranding técnico para Doçura de Esperança:

- `MaphiApplication` foi substituída por `DocuraEsperancaApplication`.
- `MaphiApiClient` foi substituído por `DocuraApiClient`.
- `src/maphi_api.py` foi substituído por `src/docura_api.py`.
- A chave de sessão passou a ser `docura_de_esperanca.auth.session`.
- Novas configurações usam prefixo `DOCURA_DE_ESPERANCA_`.

Aliases `MAPHI_*` permanecem temporariamente como fallback para configurações já existentes. Eles não devem ser usados em documentação ou novas integrações.

## Responsividade

- Mobile-first.
- Abaixo de 768 px, formulários e seleção de local usam comportamentos adaptados para tela.
- Em telas maiores, o app mantém diálogos e layouts adequados ao desktop.
- O cabeçalho do catálogo usa uma linha horizontal com a logo à esquerda e as ações à direita, inclusive em celulares.
- A logo é exibida em um selo circular de 72 px, com `BoxFit.CONTAIN` e recorte arredondado. O cabeçalho envia os bytes de `src/logo_doce_esperanca.png` no controle Flet, porque `flet debug web` devolve a página HTML para a URL `img/logo_doce_esperanca.png`, em vez do arquivo. A cópia em `src/assets/img/logo_doce_esperanca.png` permanece para o site construído.
- O cabeçalho foi conferido em 320, 390, 430, 768, 1024 e 1440 px, sem rolagem horizontal.

## Identidade visual atual

- A paleta de marca está definida em `src/app_config.py`; não trocar cores sem solicitação.
- No hero do catálogo, a chamada é “Doces que aquecem o coração”, o destaque é “Provem, e vejam como o Senhor é bom.” e o complemento é “Escolha seus favoritos e veja o que está fresquinho por aqui.”
- O destaque usa Georgia em itálico. Preservar os textos e a tipografia ao fazer mudanças limitadas ao cabeçalho.
- Não repetir o nome da loja em texto ao lado da logo: o nome já aparece na imagem original.

## Última validação local

- `py -m pytest`: 74 testes passaram.
- `git diff --check`: sem problemas.
- A prévia Flet foi verificada em mobile e desktop; a rolagem horizontal foi conferida nas larguras listadas acima.

## Validações pendentes

Validar nesta máquina antes de considerar a mudança concluída:

1. Confirmar que não restam imports antigos para `maphi_api`.
2. Confirmar que o build Flet Web termina sem erros.
3. Confirmar se o schema de produção já corresponde ao schema atual.
4. Confirmar as chaves públicas do Firebase usadas pelo ambiente.
5. Testar login, perfil, catálogo, reserva múltipla, cancelamento e imagens.

Não há confirmação neste arquivo de que uma publicação remota já contenha o rebranding ou as alterações locais.

## Próxima sessão

Leia primeiro [project_context.md](project_context.md) e [README.md](../README.md).

Antes de alterar código, execute a suíte existente e identifique o comportamento coberto pelos testes. Para novas regras, adicione casos focados na feature correspondente.
