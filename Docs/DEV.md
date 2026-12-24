# Guia de desenvolvimento: autenticação e revisão de logs

## Arquitetura

- `backend/auth_service.py`: hash/verificação de senha e criação de sessões opacas.
- `backend/auth_routes.py`: login, logout, sessão atual e dependências de autorização/CSRF.
- `backend/database.py`: esquema SQLite, migração dos logs JSON, usuários, sessões, solicitações e categorias.
- `backend/admin_routes.py`: rotas administrativas para logs, categorias e contas.
- `backend/chat_request_logger.py`: grava novos pedidos não mapeados no SQLite do aplicativo.
- `backend/main.py`: inicializa os serviços, configura o aplicativo FastAPI e protege as rotas de Analytics.
- `frontend/login.html` e `frontend/assets/login.js`: entrada e redirecionamento conforme o papel.
- `frontend/admin.html` e `frontend/assets/admin.js`: quadro Kanban, detalhes JSON, tags e gestão de contas.
- `frontend/index.html` e `frontend/assets/app.js`: painel Analytics existente, agora protegido por sessão.

## Papéis e segurança

Os papéis são `user` e `admin`. Usuários autenticados podem acessar Analytics e o chat; administradores também podem acessar a área de administração. A autorização é aplicada no backend.

Visitas sem sessão às páginas protegidas são redirecionadas para `/login`; usuários sem papel de administrador que abrem `/admin` são enviados para `/analytics`.

Senhas são armazenadas como PBKDF2-HMAC-SHA256 com salt aleatório. A sessão usa um cookie opaco `HttpOnly`, persistido como hash no banco e com validade de 12 horas. Operações que alteram dados exigem o token CSRF retornado pela sessão. Contas inativas não autenticam; redefinir senha ou desativar uma conta invalida suas sessões.

Não há cadastro público. Configure `INITIAL_ADMIN_USERNAME` e `INITIAL_ADMIN_PASSWORD` no `.env` para criar o administrador configurado ou sincronizar sua senha em uma conta administrativa existente. A senha deve ter ao menos 12 caracteres. Enquanto essas variáveis estiverem no ambiente, a senha configurada será reaplicada a cada inicialização e sessões existentes dessa conta serão invalidadas quando ela mudar. O administrador pode criar contas subsequentes. O backend não permite rebaixar ou desativar o último administrador ativo.

## Logs e categorias

Na inicialização, `log/error_requests_chat.json` é importado para a tabela `logs`. `request_id` é a chave idempotente: executar novamente a inicialização não duplica os registros. O JSON integral é preservado em `payload`; os novos pedidos são gravados no SQLite.

O campo original `category` (por exemplo, `unmapped_request`) e `requested_capability` são preservados para contagens e contexto. O estado Kanban (`pending`, `in_progress`, `resolved`) e a tag administrativa opcional são campos separados. Cada solicitação pode receber no máximo uma tag; excluir uma categoria remove a associação sem excluir o log. A idade é calculada em dias UTC a partir de `received_at`.

## Configuração local

Instale as dependências, preencha `.env` e inicie o servidor:

```powershell
pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Variáveis:

- `APP_DATABASE_PATH`: caminho do SQLite; padrão `data/app.sqlite3`.
- `INITIAL_ADMIN_USERNAME` e `INITIAL_ADMIN_PASSWORD`: credenciais do administrador sincronizadas na inicialização; use uma senha com pelo menos 12 caracteres.
- `GEMINI_API_KEY`: chave opcional para habilitar respostas do Gemini no chat.
- `SESSION_COOKIE_SECURE`: use `true` em HTTPS. Em Render, o cookie é seguro por padrão.

As credenciais de bootstrap não substituem senhas de usuários existentes e não devem ser incluídas em arquivos versionados.

## Render

O sistema de arquivos padrão de um serviço Render pode ser efêmero. Para manter contas, tags e mudanças nos logs entre deploys, configure um Persistent Disk e defina `APP_DATABASE_PATH` para um caminho dentro do ponto de montagem desse disco. Configure também as duas variáveis do primeiro administrador como secrets/environment variables no serviço e mantenha HTTPS habilitado.

## Testes

```powershell
python -m pytest
```

Os testes de API usam bancos temporários, incluindo a importação dos registros existentes, e verificam papéis, sessão/CSRF, manutenção de categorias e estado, persistência e gestão de contas.
