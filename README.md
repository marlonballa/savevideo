# SaveVideo

Baixador pessoal de vídeos públicos (Instagram, TikTok, YouTube e outros sites que o `yt-dlp` suporta).
Acesso protegido por senha. Nada é guardado no servidor: o arquivo é gerado, entregue e apagado.

- Design: `docs/superpowers/specs/2026-12-14-savevideo-design.md`
- Plano: `docs/superpowers/plans/2026-12-14-savevideo.md`

```
frontend/  Next.js 14 (Vercel)  →  savevideo.sistemakihap.com.br
backend/   FastAPI + yt-dlp (Render, Python, sem Docker)  →  api-savevideo.sistemakihap.com.br
```

## Rodar localmente

Backend (Python 3.12):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env   # e defina as variáveis no ambiente (APP_PASSWORD, TOKEN_SECRET, ALLOWED_ORIGIN)
uvicorn app.main:create_app --factory --port 8000
pytest                 # testes (sem rede)
```

Frontend:

```bash
cd frontend
npm install
cp .env.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                    # http://localhost:3000
npm test && npm run lint && npm run build
```

Em desenvolvimento, `ALLOWED_ORIGIN` do backend deve ser `http://localhost:3000`.

## Variáveis de ambiente (backend)

| Variável | Obrigatória | Padrão | Para que serve |
|---|---|---|---|
| `APP_PASSWORD` | sim | | Senha única de acesso |
| `TOKEN_SECRET` | sim | | Chave que assina os tokens de login (string aleatória longa) |
| `ALLOWED_ORIGIN` | recomendada | `https://savevideo.sistemakihap.com.br` | Origem permitida no CORS |
| `MAX_DURATION_SECONDS` | não | 1800 | Duração máxima do vídeo |
| `MAX_FILESIZE_BYTES` | não | 524288000 | Tamanho máximo do arquivo |
| `MAX_CONCURRENT` | não | 2 | Downloads simultâneos |
| `TICKET_TTL_SECONDS` | não | 300 | Validade do link de download |
| `TOKEN_TTL_SECONDS` | não | 43200 | Validade do login (12 h) |
| `LOGIN_MAX_ATTEMPTS` / `LOGIN_WINDOW_SECONDS` | não | 5 / 300 | Limite de tentativas de login por IP |
| `YTDLP_COOKIES` | não | | Conteúdo de um `cookies.txt` (formato Netscape) para o YouTube |
| `PYTHON_VERSION` | no Render | | Defina `3.12` |

Frontend: `NEXT_PUBLIC_API_URL` (URL pública da API, sem barra final).

## Deploy

**Render (backend)**
1. New Web Service a partir do repositório; Root Directory `backend`; Runtime Python.
2. Build: `pip install -r requirements.txt`
3. Start: `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'` (sem isso o limite de login enxerga todo mundo como o mesmo IP do proxy do Render)
4. Defina as variáveis da tabela acima, incluindo `PYTHON_VERSION=3.12`.
5. Mantenha **uma única instância**: os links de download ficam em memória.
6. Em Custom Domains, adicione `api-savevideo.sistemakihap.com.br` e crie na King Host o CNAME que o Render indicar.

**Vercel (frontend)**
1. Novo projeto a partir do repositório; Root Directory `frontend`.
2. Variável `NEXT_PUBLIC_API_URL=https://api-savevideo.sistemakihap.com.br`.
3. O domínio `savevideo.sistemakihap.com.br` deve estar neste projeto.
4. Ajuste `ALLOWED_ORIGIN` no Render para `https://savevideo.sistemakihap.com.br`.

## Manutenção

- **Quando um download parar de funcionar**, o mais provável é o `yt-dlp` desatualizado: faça um redeploy do backend (ele instala sempre a versão mais recente). `GET /api/health` mostra a versão em uso.
- **YouTube bloqueando o servidor** ("A plataforma bloqueou o pedido"): exporte os cookies de uma sessão sua do YouTube para `cookies.txt` e cole o conteúdo em `YTDLP_COOKIES`; ou rode o backend no seu computador.
- Na primeira inicialização o `static-ffmpeg` baixa o binário do ffmpeg, então a partida a frio demora um pouco mais.
- O plano gratuito do Render dorme quando ocioso; a primeira requisição demora alguns segundos.

## Checklist manual (após o deploy)

- [ ] Login com a senha certa entra; com a errada mostra "Senha incorreta."
- [ ] Vídeo público do Instagram: prévia aparece; MP4 baixa e abre; MP3 baixa e toca.
- [ ] Vídeo público do TikTok: MP4 e MP3.
- [ ] Vídeo público do YouTube curto: MP4 e MP3 (se bloquear, ver Manutenção).
- [ ] Link inválido (`abc`) e link privado mostram mensagem em português.
- [ ] Vídeo com mais de 30 minutos mostra o aviso de limite.
- [ ] No celular e no desktop a tela está legível.
