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

Abra `http://127.0.0.1:8000`. Para ativar o chat com Gemini, configure `GEMINI_API_KEY` e, opcionalmente, `GEMINI_MODEL` (padrão: `gemini-2.5-flash`) e `GEMINI_API_BASE_URL` (padrão: `https://generativelanguage.googleapis.com/v1beta`) como variáveis de ambiente ou em um arquivo `.env` local, ignorado pelo Git:

```dotenv
GEMINI_API_KEY=sua_chave_da_api
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta
```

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

Solicitações sem uma função reconhecida são registradas localmente em
`log/error_requests_chat.json`, incluindo a mensagem, data, categoria sugerida,
colunas/termos identificados, filtros ativos e estado de revisão.

## Desenvolver funções para o chat

Consulte [CHAT_FUNCTIONS.md](./CHAT_FUNCTIONS.md) para o fluxo de implementação de novas funções que o chat pode acionar.
