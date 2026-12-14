# Design: SaveVideo (baixador de vídeos públicos)

Data: 2026-12-14 · Status: aguardando aprovação

## Intenção e porquê

Uma ferramenta pessoal para baixar vídeos públicos de Instagram, TikTok, YouTube e outras plataformas conhecidas: cola o link, confere o vídeo, baixa o arquivo. Uso próprio do Marlon, agora. Abrir ao público com anúncios é uma ideia futura e **fora do escopo** desta fase; o desenho só evita fechar essa porta.

## Metas

- Colar um link e baixar em MP4 (vídeo) ou MP3 (só áudio).
- Mostrar título, miniatura e duração antes de baixar.
- Funcionar em celular e desktop (uso mobile-first).
- Acesso protegido por senha única.
- Hospedado em `savevideo.sistemakihap.com.br`, seguindo a organização já usada no Kihap: frontend no Vercel, backend no Render.

## Não-metas (esta fase)

- Modo público, anúncios, contas de usuário, histórico, playlists ou lote de links.
- Conteúdo privado, stories ou qualquer coisa que exija login na plataforma de origem.
- Guardar vídeos no servidor.

## Anti-metas (seria falha mesmo que funcione)

- Qualquer problema do baixador afetar o Kihap (queda, abuso, risco jurídico à marca). Por isso o projeto é isolado.
- Virar um serviço aberto por acidente (sem senha, sem limites).

## Restrições

- Padrão de infraestrutura do Kihap: Vercel (frontend) e Render (backend), **sem Docker**.
- O Vercel não roda o motor de download (funções curtas, limite de resposta). O download precisa ir do Render direto ao navegador.
- O Render não traz `ffmpeg` no ambiente Python nativo; usa-se um pacote Python que traz o binário (`static-ffmpeg`), sem Dockerfile.
- O YouTube (e às vezes o Instagram) bloqueia IPs de datacenter. Haverá falhas intermitentes; ver "Riscos".
- O subdomínio `savevideo.sistemakihap.com.br` já está adicionado no Vercel (Production). O DNS do domínio é gerenciado na King Host.

## Abordagens consideradas

| Abordagem | Resumo | Veredito |
|---|---|---|
| A. Serviço único no Render | FastAPI serve a página e o download; domínio aponta para o Render | Mais simples, mas foge do padrão Vercel + Render |
| **B. Vercel + Render (escolhida)** | Página Next.js no Vercel; API FastAPI no Render; download direto Render → navegador | Mesmo padrão do Kihap; o subdomínio já criado é aproveitado |
| C. Público em domínio e infra próprios | Marca separada, proxy, limites por IP, páginas legais, SEO | Fase futura, só se a monetização virar objetivo |

Escolha do Marlon: **B**. Para o ffmpeg: pacote Python em vez de Docker, para respeitar o padrão sem Docker.

## Desenho

**Repositório:** novo, `savevideo`, separado do `kihapsaas`, com `frontend/` (Next.js 14, App Router, Tailwind) e `backend/` (FastAPI). No Vercel, o root directory é `frontend`; no Render, `backend`.

**Frontend** (`savevideo.sistemakihap.com.br`, Vercel): uma tela de login (senha) e uma tela principal (campo do link, prévia com título/miniatura/duração, escolha MP4 ou MP3, botão baixar, mensagens de erro claras).

**Backend** (Render, serviço web Python): FastAPI + `yt-dlp` + `static-ffmpeg`. Endereço próprio, por exemplo `api-savevideo.sistemakihap.com.br` (CNAME na King Host), com CORS liberado apenas para a origem do frontend.

**Fluxo:**
1. `POST /api/login` com a senha → devolve um token assinado de curta duração.
2. `POST /api/info` com o link → metadados (título, miniatura, duração, plataforma), sem baixar.
3. `POST /api/download` com link e formato → valida, baixa para disco temporário, e devolve uma URL de uso único, válida por poucos minutos.
4. `GET /api/file/{ticket}` → envia o arquivo em streaming direto ao navegador e apaga o arquivo temporário ao terminar.
5. Uma varredura periódica apaga arquivos temporários esquecidos.

O token vai no cabeçalho `Authorization` nas chamadas da API; o download usa o ticket de uso único na URL (o navegador não consegue mandar cabeçalho ao baixar um arquivo por link).

**Segurança (decisões do desenho, não combinadas com o usuário):**
- Só aceita links `http`/`https`; resolve o host e recusa endereços internos ou privados (proteção contra SSRF).
- Limites: duração máxima 30 min, tamanho máximo 500 MB, no máximo 2 downloads simultâneos, tempo máximo por download.
- Limite de tentativas de login por IP.
- Senha e chave de assinatura em variáveis de ambiente, nunca no código.

**Atualização do `yt-dlp`:** sem versão fixa no `requirements.txt`; cada redeploy pega a mais recente. `GET /api/health` informa a versão do `yt-dlp` em uso. Quando uma plataforma mudar e quebrar o download, o remédio é redeployar.

**YouTube bloqueado:** variável opcional `YTDLP_COOKIES` (cookies do YouTube do Marlon). O backend também roda localmente (`uvicorn`) no computador dele, onde o IP residencial não é bloqueado.

**Pronto para abrir no futuro:** limites e fila ficam como configuração; nada é gravado; frontend e backend já estão separados. Abrir ao público depois seria a abordagem C, com domínio e marca próprios, e não exige reescrever a base.

## Testes e qualidade

- Backend: `pytest` com `yt-dlp` simulado (validação de URL e SSRF, limites, fluxo de ticket de uso único, limpeza de arquivos). Um teste manual de ponta a ponta com um vídeo público de cada plataforma, feito no computador do Marlon.
- Frontend: lint e build; verificação manual no celular e no desktop.
- Commits no padrão Conventional Commits, como no Kihap.

## Riscos

- Bloqueio de IP pelo YouTube/Instagram no Render (mitigação: cookies, execução local).
- Quebra periódica do `yt-dlp` por mudança nas plataformas (mitigação: redeploy).
- Plano gratuito do Render dorme quando ocioso; decidir no deploy se vale o plano pago para uso confortável.
- Uso deve se limitar a vídeos públicos e a fins pessoais; direitos autorais do conteúdo baixado são de quem o publicou.

## Ações do Marlon (fora do código)

1. Criar o repositório vazio `savevideo` no GitHub.
2. Criar o projeto no Vercel apontando para `frontend/` (o domínio `savevideo.sistemakihap.com.br` já está adicionado).
3. Criar o serviço no Render apontando para `backend/` e definir as variáveis de ambiente.
4. Criar na King Host o CNAME do subdomínio da API para o endereço do Render.

## Deixado ao construtor

Aparência da tela (limpa e simples, mobile-first), textos de erro, valores exatos dos limites dentro das faixas acima, formato de nome do arquivo baixado.
