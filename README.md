# Students Performance

Painel analitico em Python para o dataset de habitos de estudo e impacto da IA.

## Executar localmente

```powershell
cd Students_Performance
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Abra `http://127.0.0.1:8000`. Configure as credenciais no arquivo `.env` local, que é ignorado pelo Git:

```dotenv
GEMINI_API_KEY=sua_chave_da_api
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta
INITIAL_ADMIN_USERNAME=admin
INITIAL_ADMIN_PASSWORD=sua_senha_forte_com_12_caracteres_ou_mais
APP_DATABASE_PATH=data/app.sqlite3
```

O servidor carrega o `.env` automaticamente. Defina `INITIAL_ADMIN_USERNAME` e `INITIAL_ADMIN_PASSWORD` juntos; a senha precisa ter pelo menos 12 caracteres. Ao iniciar, o aplicativo cria esse administrador ou sincroniza a senha se a conta já existir como administradora. Portanto, enquanto essas variáveis estiverem configuradas, o `.env` é a fonte da senha e ela será reaplicada a cada reinício. Não é necessário criar o usuário via terminal. O primeiro acesso abre a tela de login; administradores podem criar contas adicionais no painel. O SQLite fica em `data/app.sqlite3` por padrão; defina `APP_DATABASE_PATH` para outro local persistente quando publicar no Render.

Sem sessão válida, a raiz e as páginas protegidas encaminham para `/login`.

## Testes

```powershell
python -m pytest
```

## Busca de alunos pelo chat

Solicitações suportadas:

- `Busque os dados de um aluno` solicita o identificador.
- `Mostre os dados do aluno S00001` consulta o registro diretamente no dataset.
- `Quais são os IDs dos alunos?` lista até 20 identificadores; `Quantos estudantes existem?` informa o total.
- `Qual é a maior nota final?` informa o máximo da coluna numérica indicada e respeita os filtros ativos do painel.

Solicitações sem uma função reconhecida são registradas no SQLite e podem ser revistas no painel de administração. O arquivo `log/error_requests_chat.json` é importado uma vez de forma idempotente como histórico legado.

## Desenvolver funções para o chat

Consulte [CHAT_FUNCTIONS.md](./CHAT_FUNCTIONS.md) para o fluxo de implementação de novas funções que o chat pode acionar.

Consulte [USER.md](./USER.md) para as telas e [DEV.md](./DEV.md) para autenticação, persistência, migração e administração.
