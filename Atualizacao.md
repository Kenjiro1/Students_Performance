## Atualizacao 1.1
### Criando funções de calculo e consulta
- Vamos criar funções para que o chat consiga chamar elas e retornar os resultados delas
- Primeira implementacoes de funcoes:
        search: o usuario solicita um aluno, a funcao search que irá procurar ele na base e retornar as informacao, o chat deve solicitar os parametros caso nao receba

### Modificacoes do Chat
-o chat deverá receber uma solicitacao do usuário, e irá puxar a função necessária para isso.

## Atualizacao 1.1 - Funcao search
- Criada a busca de aluno por `Student_ID`.
- Quando o usuario solicitar dados de um aluno sem informar o identificador, o chat respondera pedindo o `Student_ID`.
- Quando o identificador for informado, o chat consultara diretamente o dataset e retornara estudo, presenca, uso de IA, proposito, sono, GPA anterior e nota final.
- A busca aceita identificadores como `S00001`.
- Rotas relacionadas: `GET /api/students/{student_id}` e `POST /api/chat`.

## Atualizacao 1.2 - Registro de solicitacoes sem funcao
- Solicitacoes sem uma funcao reconhecida sao registradas em `log/error_requests_chat.json`.
- Cada registro guarda data/hora UTC, mensagem original, categoria sugerida, termos e colunas detectados, filtros ativos e estado de revisao.
- O arquivo JSON agrega as solicitacoes na propriedade `requests`, permitindo categorizar pedidos futuros e planejar novas funcoes.