# SaveVideo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ferramenta pessoal, protegida por senha, que baixa vídeos públicos (Instagram, TikTok, YouTube e similares) em MP4 ou MP3, em `savevideo.sistemakihap.com.br`.

**Architecture:** Monorepo com `backend/` (FastAPI + `yt-dlp` + `static-ffmpeg`, Render, runtime Python, sem Docker) e `frontend/` (Next.js 14 App Router + Tailwind, Vercel). O navegador chama a API direto; o arquivo é entregue por ticket de uso único e apagado em seguida. Nada fica armazenado.

**Tech Stack:** Python 3.12, FastAPI, yt-dlp, static-ffmpeg, itsdangerous, pytest, httpx; Next.js 14, TypeScript, Tailwind CSS 3, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-14-savevideo-design.md`

## Global Constraints

- Sem Docker. ffmpeg vem do pacote `static-ffmpeg` (`static_ffmpeg.add_paths()` na inicialização).
- Segredos só por variável de ambiente: `APP_PASSWORD`, `TOKEN_SECRET`. Nunca no código.
- Limites: duração máx. 1800 s (30 min), tamanho máx. 500 MB (`500 * 1024 * 1024`), 2 downloads simultâneos, timeout 300 s por download.
- Só links `http`/`https`; recusar hosts que resolvam para IP privado, loopback, link-local ou reservado.
- Ticket de download: uso único, validade 300 s. Token de login: validade 12 h (43200 s).
- Login: máx. 5 tentativas falhas por IP em 300 s.
- CORS liberado só para `ALLOWED_ORIGIN` (`https://savevideo.sistemakihap.com.br`).
- `yt-dlp` sem versão fixa em `requirements.txt`; `GET /api/health` informa a versão.
- Textos de erro ao usuário em português, sem stack trace, sem "por favor", sem exclamação.
- Playlists e canais: baixar só um vídeo (`noplaylist=True`).
- Commits em Conventional Commits (`feat|fix|chore|docs|test(scope): msg`). Testes do backend com `yt-dlp` simulado; nenhuma rede real nos testes.

## Review Focus

1. Link para `http://127.0.0.1`, `http://169.254.169.254`, host que resolve a IP privado, IPv6 loopback ou `file://` → rejeitado com mensagem clara (Task 2).
2. Ticket usado duas vezes ou depois de expirar → não entrega o arquivo de novo (Task 4, Task 6).
3. Vídeo acima de 30 min ou 500 MB → erro claro e nada sobra em disco (Task 5).
4. `yt-dlp` falha (privado, removido, bloqueado) → mensagem em português, sem detalhes internos, arquivo temporário limpo (Task 5, Task 6).
5. Token expirado ou ausente no meio do uso → API responde 401 e o frontend volta ao login (Task 3, Task 7).

---

### Task 1: Esqueleto do backend, configuração e health

**Files:**
- Create: `.gitignore`, `README.md`, `docs/superpowers/specs/2026-12-14-savevideo-design.md` (cópia do design), `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/pytest.ini`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/main.py`
- Test: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `Settings` (dataclass congelada: `app_password`, `token_secret`, `allowed_origin`, `max_duration_seconds`, `max_filesize_bytes`, `max_concurrent`, `download_timeout_seconds`, `ticket_ttl_seconds`, `token_ttl_seconds`, `login_max_attempts`, `login_window_seconds`, `ytdlp_cookies: str | None`, `tmp_dir: Path`); `get_settings() -> Settings` (cacheado, usado como dependência FastAPI); `create_app() -> FastAPI`.

- [ ] **Step 1:** Copiar o design para `docs/superpowers/specs/` e criar `.gitignore` (venv, `__pycache__`, `node_modules`, `.next`, `.env*`, arquivos temporários).
- [ ] **Step 2:** Escrever `test_health.py`: `GET /api/health` devolve 200 com `{"status": "ok", "ytdlp_version": <str não vazia>}`.
- [ ] **Step 3:** Rodar `pytest backend/tests/test_health.py -v` → FAIL (módulo não existe).
- [ ] **Step 4:** Implementar `config.py` (valores padrão da seção Global Constraints; `APP_PASSWORD`/`TOKEN_SECRET` obrigatórios fora de testes) e `main.py` com `create_app()`, CORS restrito a `allowed_origin`, rota `/api/health`; chamar `static_ffmpeg.add_paths()` no startup.
- [ ] **Step 5:** Rodar o teste → PASS. Commit `chore(backend): scaffold FastAPI app with health endpoint`.

### Task 2: Validação de URL (SSRF)

**Files:**
- Create: `backend/app/security.py`
- Test: `backend/tests/test_security.py`

**Interfaces:**
- Produces: `class UrlRejected(ValueError)` (com `user_message: str`); `validate_public_url(url: str, resolver=socket.getaddrinfo) -> str` (devolve a URL normalizada ou levanta `UrlRejected`).

- [ ] **Step 1:** Testes parametrizados (resolver injetado, sem rede): rejeita `file:///etc/passwd`, `ftp://x`, `http://127.0.0.1`, `http://[::1]`, `http://169.254.169.254/latest`, `http://10.0.0.5`, host cujo resolver devolve IP privado, URL sem host, string vazia; aceita `https://www.instagram.com/reel/abc` (resolver devolve IP público).
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar `validate_public_url`: checa esquema, extrai host, resolve todos os endereços e rejeita se qualquer um for `is_private/is_loopback/is_link_local/is_reserved/is_multicast/is_unspecified` (módulo `ipaddress`).
- [ ] **Step 4:** Rodar → PASS. Commit `feat(backend): validate public URLs against SSRF`.

### Task 3: Autenticação (login, token, limite de tentativas)

**Files:**
- Create: `backend/app/auth.py`, `backend/app/routes_auth.py`
- Modify: `backend/app/main.py` (incluir o router)
- Test: `backend/tests/test_auth.py`

**Interfaces:**
- Consumes: `Settings`, `get_settings` (Task 1).
- Produces: `check_password(given: str, expected: str) -> bool` (comparação em tempo constante); `issue_token(secret: str) -> str`; `verify_token(secret: str, token: str, max_age: int) -> bool`; `class LoginLimiter(max_attempts: int, window_seconds: int, clock=time.monotonic)` com `allow(key) -> bool`, `record_failure(key) -> None`, `reset(key) -> None`; dependência `require_auth(request) -> None` (lê `Authorization: Bearer <token>`, 401 se ausente, inválido ou expirado); rota `POST /api/login` (`{"password": str}` → `{"token": str}`; 401 senha errada; 429 após exceder tentativas).

- [ ] **Step 1:** Testes: senha certa devolve token que passa em `verify_token`; senha errada → 401; 6ª tentativa falha do mesmo IP → 429; sucesso zera o contador; token com `max_age=0` expirado falha; `require_auth` sem cabeçalho → 401.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar com `itsdangerous.URLSafeTimedSerializer`; limiter em memória; IP vem de `request.client.host`.
- [ ] **Step 4:** Rodar → PASS. Commit `feat(backend): password login with signed tokens and rate limit`.

### Task 4: Tickets de download de uso único

**Files:**
- Create: `backend/app/tickets.py`
- Test: `backend/tests/test_tickets.py`

**Interfaces:**
- Produces: `@dataclass Ticket(path: Path, filename: str, media_type: str)`; `class TicketStore(ttl_seconds: int, clock=time.monotonic)` com `issue(ticket: Ticket) -> str`, `redeem(token: str) -> Ticket | None` (remove o ticket ao resgatar), `pop_expired() -> list[Ticket]`.

- [ ] **Step 1:** Testes com relógio falso: resgatar duas vezes → 2ª devolve `None`; resgatar após o TTL → `None`; token desconhecido → `None`; `pop_expired` devolve só os vencidos e os remove.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar com `secrets.token_urlsafe(32)` e dicionário protegido por `threading.Lock`.
- [ ] **Step 4:** Rodar → PASS. Commit `feat(backend): single-use download tickets`.

### Task 5: Wrapper do yt-dlp com limites

**Files:**
- Create: `backend/app/downloader.py`
- Test: `backend/tests/test_downloader.py`

**Interfaces:**
- Consumes: `Settings` (Task 1).
- Produces: `@dataclass VideoInfo(title: str, thumbnail: str | None, duration_seconds: int | None, platform: str, uploader: str | None)`; `class DownloadError(Exception)` com `user_message: str`; `class LimitExceeded(DownloadError)`; `fetch_info(url: str, settings: Settings, ydl_factory=yt_dlp.YoutubeDL) -> VideoInfo`; `download_media(url: str, fmt: Literal["mp4","mp3"], workdir: Path, settings: Settings, ydl_factory=yt_dlp.YoutubeDL) -> Path`.

- [ ] **Step 1:** Testes com `ydl_factory` falso: `fetch_info` mapeia os campos; duração 1801 s → `LimitExceeded`; exceção de `yt_dlp.utils.DownloadError` ("Private video") → `DownloadError` com `user_message` em português e sem o texto bruto; `download_media` com `mp4` pede formato `bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b` e `merge_output_format="mp4"`, com `mp3` usa o pós-processador `FFmpegExtractAudio` (`preferredcodec="mp3"`); `noplaylist=True` sempre; `max_filesize` vem de `settings`; se falhar no meio, nenhum arquivo sobra em `workdir`; com `ytdlp_cookies` definido, grava um arquivo de cookies temporário e o passa em `cookiefile`.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar; limitar `socket_timeout`; checar duração antes de baixar usando `fetch_info`; apagar o conteúdo parcial de `workdir` em qualquer falha.
- [ ] **Step 4:** Rodar → PASS. Commit `feat(backend): yt-dlp wrapper with duration and size limits`.

### Task 6: Rotas de info, download e entrega do arquivo

**Files:**
- Create: `backend/app/routes_media.py`, `backend/app/cleanup.py`
- Modify: `backend/app/main.py` (routers, `TicketStore` e semáforo no estado da aplicação, tarefa de limpeza periódica no startup)
- Test: `backend/tests/test_media_routes.py`, `backend/tests/test_cleanup.py`

**Interfaces:**
- Consumes: `validate_public_url`/`UrlRejected` (Task 2), `require_auth` (Task 3), `TicketStore`/`Ticket` (Task 4), `fetch_info`/`download_media`/`DownloadError`/`LimitExceeded`/`VideoInfo` (Task 5).
- Produces: `POST /api/info` (`{"url"}` → `{"title","thumbnail","duration_seconds","platform","uploader"}`); `POST /api/download` (`{"url","format":"mp4"|"mp3"}` → `{"download_url": "/api/file/<ticket>"}`); `GET /api/file/{ticket}` (sem cabeçalho `Authorization`, o ticket é a credencial; envia o arquivo em streaming e apaga em seguida); `sweep_expired(store: TicketStore) -> int` em `cleanup.py` (apaga arquivos de tickets vencidos e devolve quantos).

- [ ] **Step 1:** Testes de rota (dependências substituídas por falsos): sem token → 401 em `/api/info` e `/api/download`; URL rejeitada → 400 com mensagem; `LimitExceeded` → 413 com mensagem; `DownloadError` → 502 com `user_message`, sem vazar texto interno e sem arquivo em `tmp_dir`; download ok devolve `download_url`; `GET /api/file/<ticket>` devolve o conteúdo com `Content-Disposition` e o arquivo some do disco depois; segunda chamada ao mesmo ticket → 404; ticket vencido → 404; 3º download simultâneo (semáforo com 2) → 429 com "Muitos downloads em andamento"; teste de `sweep_expired` apaga arquivos vencidos.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar. Endpoints síncronos (`def`) para rodar `yt-dlp` em threadpool; semáforo não bloqueante (`acquire(blocking=False)`); arquivo apagado por `BackgroundTask` após o streaming; tarefa periódica (a cada 60 s) chama `sweep_expired`; diretório de trabalho por download dentro de `settings.tmp_dir`.
- [ ] **Step 4:** Rodar a suíte inteira (`pytest backend -v`) → PASS. Commit `feat(backend): info, download and file delivery endpoints`.

### Task 7: Frontend: esqueleto, cliente da API e login

**Files:**
- Create: `frontend/` (Next.js 14 App Router, TypeScript, Tailwind 3, Vitest), `frontend/src/lib/api.ts`, `frontend/src/lib/auth.ts`, `frontend/src/app/login/page.tsx`, `frontend/.env.example`
- Test: `frontend/src/lib/api.test.ts`

**Interfaces:**
- Produces: `class ApiError extends Error { status: number }`; `getToken(): string | null`, `setToken(t: string): void`, `clearToken(): void` (em `sessionStorage`); `login(password: string): Promise<void>`; `getInfo(url: string): Promise<VideoInfo>`; `requestDownload(url: string, format: "mp4" | "mp3"): Promise<string>` (devolve a URL absoluta do arquivo); tipo `VideoInfo = { title: string; thumbnail: string | null; duration_seconds: number | null; platform: string; uploader: string | null }`. A base da API vem de `NEXT_PUBLIC_API_URL`.

- [ ] **Step 1:** Testes do cliente com `fetch` simulado: `login` guarda o token; `getInfo` envia `Authorization: Bearer`; resposta 401 limpa o token e lança `ApiError` com `status === 401`; erro 4xx/5xx lança `ApiError` com a mensagem do corpo; `requestDownload` junta `NEXT_PUBLIC_API_URL` ao `download_url`.
- [ ] **Step 2:** Rodar `npm test` em `frontend/` → FAIL.
- [ ] **Step 3:** Criar o projeto e implementar `api.ts`/`auth.ts`; tela de login (campo senha, botão "Entrar", erro inline; ao entrar, vai para `/`).
- [ ] **Step 4:** `npm test`, `npm run lint` e `npm run build` → PASS. Commit `feat(frontend): scaffold, API client and login`.

### Task 8: Frontend: tela principal

**Files:**
- Create: `frontend/src/app/page.tsx`, `frontend/src/components/link-form.tsx`, `frontend/src/components/video-preview.tsx`
- Test: `frontend/src/components/video-preview.test.tsx`

**Interfaces:**
- Consumes: `getInfo`, `requestDownload`, `getToken`, `clearToken`, `ApiError`, `VideoInfo` (Task 7).
- Produces: componente `VideoPreview({ info, format, onFormatChange, onDownload, busy })`.

- [ ] **Step 1:** Teste do `VideoPreview`: mostra título, plataforma, duração formatada (`42` → `0:42`; `3725` → `1:02:05`), marca o formato escolhido, chama `onDownload` ao clicar em "Baixar vídeo" e mostra o botão ocupado quando `busy`.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar a tela seguindo os mockups aprovados (coluna centralizada de ~560 px; no celular, prévia empilhada; no desktop, miniatura à esquerda e opções à direita). Sem token, redireciona para `/login`; um `ApiError` 401 limpa o token e volta ao login; outros erros aparecem como mensagem inline; baixar navega para a URL devolvida por `requestDownload`.
- [ ] **Step 4:** `npm test`, `npm run lint`, `npm run build` → PASS. Verificar no navegador em viewport de celular e de desktop. Commit `feat(frontend): main screen with preview and download`.

### Task 9: Documentação e preparação do deploy

**Files:**
- Modify: `README.md`
- Create: `backend/.env.example`

- [ ] **Step 1:** Documentar no README: o que é, como rodar localmente (backend com `uvicorn app.main:create_app --factory`, frontend com `npm run dev`), todas as variáveis de ambiente com exemplo, e os passos de deploy: Render (root `backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT`, variáveis, domínio `api-savevideo...` com CNAME na King Host); Vercel (root `frontend`, `NEXT_PUBLIC_API_URL`, domínio `savevideo.sistemakihap.com.br` já adicionado); cookies do YouTube (`YTDLP_COOKIES`); como atualizar o `yt-dlp` (redeploy).
- [ ] **Step 2:** Checklist manual de ponta a ponta, no computador do Marlon, com um vídeo público de cada plataforma (Instagram, TikTok, YouTube) em MP4 e MP3, e um link inválido.
- [ ] **Step 3:** Rodar a suíte completa do backend e do frontend → PASS. Commit `docs: setup, deploy and manual QA checklist`.

---

## Self-review

- Cobertura do design: login e limites (T3), SSRF (T2), tickets (T4), limites de duração/tamanho e `yt-dlp` (T5), fluxo `info/download/file` e limpeza (T6), telas (T7–T8), health/versão (T1), YouTube/cookies e atualização (T5, T9), repositório e deploy (T1, T9). A ação "criar serviços no Vercel/Render/DNS" é do Marlon e está no README (T9).
- Consistência de tipos: `Settings`, `Ticket`, `VideoInfo`, `DownloadError`/`LimitExceeded` e as assinaturas do cliente do frontend aparecem com os mesmos nomes nas tasks que as consomem.
- Limite conhecido: a validação de SSRF resolve o DNS antes e o `yt-dlp` resolve de novo depois (janela de DNS rebinding). Aceitável para uso pessoal com senha; registrar como dívida se o modo público vier.
- Tickets ficam em memória: valem para uma única instância do Render. Escalar para várias instâncias exigiria armazenamento compartilhado.
