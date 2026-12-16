# Adicionar funções ao chat

Este guia descreve como conectar uma nova capacidade ao chat de forma explícita e testável. O fluxo atual separa a identificação do pedido, o acesso aos dados, a resposta da API e a atualização da interface.

## Fluxo atual

1. `POST /api/chat` em `backend/main.py` recebe a mensagem e prepara o contexto com os dados e filtros atuais.
2. `parse_search_request` e `parse_chart_request`, em `backend/chat_service.py`, identificam solicitações conhecidas.
3. Para busca de aluno, `main.py` chama `DataService.search` e passa a intenção e o resultado para `answer_chat`.
4. `answer_chat`, em `backend/chat_service.py`, responde diretamente para operações implementadas. Para perguntas gerais, consulta o Gemini.
5. Se o chat gerar uma visualização ou outra mudança de interface, `frontend/assets/app.js` interpreta a intenção e chama a API apropriada.
6. Solicitações sem função mapeada são registradas por `ChatRequestLogger` em `log/error_requests_chat.json`.

## Passos para adicionar uma função

### 1. Defina o contrato

Antes de codificar, registre:

- o que a função faz e quando deve ser chamada;
- quais parâmetros são obrigatórios e quais são opcionais;
- como pedir parâmetros ausentes ou inválidos;
- o formato do resultado;
- se a função apenas responde no chat ou também altera o dashboard.

Mantenha a função restrita à operação pedida. Não deixe o LLM inventar valores ou executar operações que não estejam implementadas.

### 2. Implemente a operação de dados

Adicione a lógica no serviço responsável pelos dados, normalmente `DataService` em `backend/data_service.py`. A função deve receber parâmetros explícitos e retornar dados estruturados, sem depender de estado da interface.

Se a função usa novas colunas:

- valide que as colunas existem e têm o tipo esperado;
- inclua aliases em `COLUMN_ALIASES` em `backend/chat_service.py`, quando necessário;
- atualize `NUMERIC_COLUMNS` ou `metadata()` em `backend/data_service.py` se o novo comportamento depender disso.

### 3. Identifique a intenção do chat

Adicione um parser dedicado ou estenda o parser relacionado em `backend/chat_service.py`. O parser deve:

- reconhecer frases em português e, se necessário, inglês;
- normalizar acentos e caixa como `_normalize`;
- retornar uma intenção estruturada com nome estável e parâmetros;
- indicar claramente quando faltam parâmetros, em vez de executar uma consulta incompleta.

Exemplo de formato:

```python
{
    "intent": "nome_da_funcao",
    "parametro": "valor",
}
```

Inclua testes para frases reconhecidas, parâmetros faltantes e mensagens que não devem corresponder à nova intenção. Evite que palavras muito genéricas capturem perguntas de outros tipos.

### 4. Conecte a intenção à operação

No endpoint `chat` em `backend/main.py`:

1. interprete a intenção;
2. se faltarem parâmetros, encaminhe a intenção para uma resposta de esclarecimento;
3. caso contrário, chame o serviço de dados e passe o resultado no contexto ou para o formatador da função;
4. trate resultados vazios e erros de validação explicitamente;
5. não registre como solicitação sem função algo que agora está implementado.

Em `answer_chat`, retorne uma resposta direta e reproduzível para operações determinísticas. Use o Gemini para linguagem natural quando for apropriado, mas não como substituto da execução da função.

### 5. Conecte API e interface, se necessário

Se a operação precisar ser chamada diretamente ou receber muitos parâmetros, crie/estenda um endpoint em `backend/main.py` e documente a entrada e saída.

Se a solicitação atualizar um gráfico ou outro componente do dashboard:

- inclua os parâmetros da visualização na intenção retornada;
- implemente a chamada e renderização em `frontend/assets/app.js`;
- valide a resposta HTTP antes de atualizar a interface;
- apresente títulos e rótulos compatíveis com as colunas escolhidas.

Para funções que apenas respondem com texto, não é necessário alterar a interface.

### 6. Atualize o classificador de solicitações pendentes

Revise `backend/chat_request_logger.py`:

- atualize as palavras-chave/categorias se a nova capacidade exigir uma categoria;
- inclua o nome real da função em `available_functions`;
- confirme que pedidos reconhecidos não são gravados como `unmapped_request`;
- mantenha os campos de classificação úteis para analisar pedidos futuros.

### 7. Teste ponta a ponta

Adicione testes:

- unitários para a operação no serviço de dados;
- unitários para o parser e a resposta do chat;
- de API para parâmetros válidos, ausentes e resultados não encontrados;
- para garantir que a intenção implementada não seja adicionada ao log de solicitações sem função;
- para a interface, se o dashboard for atualizado.

Rode a suíte completa com:

```powershell
python -m pytest
```

## Checklist de revisão

- [ ] A operação está implementada no serviço adequado e tem parâmetros claros.
- [ ] O chat identifica a intenção sem confundi-la com outras.
- [ ] Parâmetros ausentes e dados inexistentes geram respostas compreensíveis.
- [ ] O endpoint e a interface foram atualizados quando necessário.
- [ ] O logger não classifica a função implementada como não mapeada.
- [ ] Testes unitários e de integração cobrem o fluxo.
- [ ] `README.md` ou `Atualizacao.md` foi atualizado se o uso visível do produto mudou.
