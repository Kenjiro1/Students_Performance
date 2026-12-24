# Tutorial: adicionar funcionalidades ao chat

## Como o fluxo funciona hoje

O chat não usa chamadas nativas de ferramentas do Gemini. Ele identifica intenções conhecidas no backend e executa essas operações diretamente; perguntas gerais seguem para o Gemini como fallback.

O caminho de uma solicitação é:

1. `POST /api/chat`, em `backend/main.py`, recebe a mensagem e prepara o contexto com os filtros atuais.
2. Parsers em `backend/chat_service.py` identificam intenções conhecidas, como consulta de aluno, análise de dados ou gráfico.
3. `main.py` chama o serviço responsável pela operação e coloca o resultado no contexto.
4. `answer_chat` em `backend/chat_service.py` formata respostas determinísticas. Se não houver intenção reconhecida, pode consultar o Gemini.
5. Solicitações não mapeadas são registradas por `ChatRequestLogger`.
6. Para gráficos, o frontend usa a intenção retornada para chamar o endpoint e atualizar o painel.

## Caminho mínimo para uma nova função

Use este fluxo para uma operação determinística que responde no chat, sem alterar gráficos.

### 1. Defina o contrato

Antes de codificar, anote:

- o que a função faz e quais perguntas devem acioná-la;
- parâmetros obrigatórios e opcionais;
- o que responder se faltarem parâmetros ou não houver dados;
- quais filtros ativos do painel devem ser aplicados.

Mantenha a intenção específica. Evite palavras genéricas que possam fazer uma pergunta diferente ser interpretada como essa função.

### 2. Implemente a operação no serviço de dados

Adicione a lógica a `DataService` em `backend/data_service.py`. Receba valores explícitos, aplique os filtros necessários e retorne dados estruturados. Valide os parâmetros no serviço e use os erros de validação já adotados pelo projeto (`ValueError`).

Por exemplo, as funções `get_student_ids()`, `get_students_max_column_value(...)` e `get_average_statistics(...)` são operações de dados que podem ser chamadas pelo chat; a resposta em linguagem natural é montada em outra camada.

### 3. Reconheça a pergunta e crie uma intenção

Em `backend/chat_service.py`, adicione ou estenda o parser relacionado. Retorne um objeto estruturado, por exemplo:

```python
{
    "intent": "nome_da_operacao",
    "parametro": "valor",
}
```

Se um parâmetro estiver ausente ou for inválido, marque a intenção como necessitando de esclarecimento. Não chame a operação com dados incompletos.

Inclua testes para:

- frases que devem corresponder à intenção;
- parâmetros ausentes ou inválidos;
- perguntas parecidas que **não** devem corresponder.

### 4. Despache a intenção e prepare a resposta

No endpoint `chat` em `backend/main.py`:

1. Interprete a mensagem com o parser.
2. Coloque a intenção no contexto.
3. Se os parâmetros forem válidos, chame o método do `DataService` e coloque o resultado no contexto.
4. Passe os filtros ativos do painel quando a operação depender deles.

Em `answer_chat` no `backend/chat_service.py`, formate uma resposta determinística para a intenção. Trate resultados vazios e esclarecimentos com mensagens claras; não dependa do Gemini para executar cálculos que o backend já implementa.

O fluxo de `max_column_value` em `parse_data_request`, `chat` e `_data_answer` é um exemplo existente dessa integração.

### 5. Atualize somente as partes necessárias

- **Resposta somente em texto:** não precisa alterar o frontend nem criar endpoint.
- **Novo gráfico ou mudança no painel:** atualize a intenção e a renderização em `frontend/assets/app.js`. Reutilize os endpoints existentes quando possível; valide a resposta HTTP antes de atualizar o painel. O frontend só deve tratar como gráfico uma intenção que inclua `chart_type`.
- **Novo endpoint público ou entrada própria:** crie ou estenda a rota em `backend/main.py`.
- **Registro de solicitações:** verifique a condição de logging em `main.py`. Se a solicitação reconhecida ainda for classificada como não mapeada, atualize as palavras-chave/categorias e `available_functions` em `backend/chat_request_logger.py`.
- **Comportamento visível novo:** atualize a documentação de uso correspondente.

## Testes e validação

Adicione testes unitários para a operação de dados e para parser/resposta; adicione teste de API para confirmar a integração. Cubra parâmetros válidos, ausentes ou inválidos e resultados sem dados. Se alterar gráficos ou logging, teste esses caminhos também.

Execute a suíte:

```powershell
python -m pytest
```
