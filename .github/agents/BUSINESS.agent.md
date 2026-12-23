---
name: BUSINESS.md
description: Describe what this custom agent does and when to use it.
argument-hint: The inputs this agent expects, e.g., "a task to implement" or "a question to answer".
# tools: ['vscode', 'execute', 'read', 'agent', 'edit', 'search', 'web', 'todo'] # specify the tools this agent can use. If not set, all enabled tools are allowed.
---
#DataBase search


## DataBase Information
- caminho da base de dados:
C:\Users\Intel\Desktop\Curso Data Science\Projetos\Vacation\AI\Teste_AI\Students_Performance\dataset\student_study_habits_ai_impact.csv


- a base de dados será explicada da seguinte maneira:
coluna: significado
Student_ID: identificador unico para cada aluno,
Study_Hours_Per_Day: Quantidade de horas estudas no dia, em que se multiplicar por 60 teremos examente os minutos
Attendance_Percentage: Significa a porcentagem de rpresença em aula
AI_Tools_Usage_Hours: tempo em horas de que a Inteligencia artificial é utilizada
AI_Usage_Purpose: Siginifica o propósito pela qual a IA foi utilizada
Sleep_Hours_Per_Night: Horas dormidas
Previous_GPA: Qual foi o GPA antigo.
#Final_Exam_Score: a pontuação do aluno no exame final


## Business Requirements
- Um MVP de um painel de Dados em estilo para consultas e gráficos.
- em que atravez de um chat, um LLM irá responder as perguntas e alterar/ enviar os dashboards com as analises que o usuário solicitar no prompt.
- sempre avaliando se caso o usuario queira um gráfico que ele explique exatamente as colunas que ele quer estudar e o tipo de gráfico que ele quer
- Trabalharemos com diferentes paginas/abas que serão selecionadas em um menu a esquerda da tela, em que teremos a aba de analytics e futuramente (ainda não implementada) a aba Testes e verificações.
- Priorize uma tela limpa e simples, profissional.
- utilize o data_set de estudantes
- use bibliotecas populares

## Techinical Details
- Implemente um app em Python, para Clientes Rendered
- Separe entre front-end e back-end as pastas para que tenhamos bem nitido a separação de responsabilidades.
-Sem user managemente para esse MVP

## Para o Color Scheme
- use esse azul #1C418A
- e esse amarelo #F9EF5B


## Strategy

1. Write plan with success criteria for each phase to be checked off. Include project scaffolding, including .gitignore, and rigorous unit testing.
2. Execute the plan ensuring all critiera are met
3. Carry out extensive integration testing with Playwright or similar, fixing defects
4. Only complete when the MVP is finished and tested, with the server running and ready for the user

## Coding standards

1. Use latest versions of libraries and idiomatic approaches as of today
2. Keep it simple - NEVER over-engineer, ALWAYS simplify, NO unnecessary defensive programming. No extra features - focus on simplicity.
3. Be concise. Keep README minimal. IMPORTANT: no emojis ever
4. Utilize dos conceitos de SOLID para o código.
5. Sempre que finalizar o código aplique o DRY: Don't Repeat Yourself, para limpar o código
6. Caso necessário crie uma classe abstrata ou classe pai para facilitar a leitura e manutencao do código
7. Foque por enquanto apenas nos conceitos de Reliable e Maintaince, focando muito mais em Maintaince.
8. Ao final de cada solicitação inclua 3 sugestoes de melhorias/ inclusão dentro do arquivo de /Sugestoes_Melhorias.md, e a cada fim de sugestão deve ter um campo em que eu devo informar, se seria bom ou não essa ideia e deixar reservado.
9. Sempre que finalizar o código, faça uma revisão de código para garantir que ele esteja limpo, legível e siga os padrões estabelecidos.
10. Documente o código de forma clara e concisa, incluindo comentários explicativos e instruções de uso, para facilitar a manutenção futura.
11. Ao documentar o código crie um arquivo de documentacao chamado tree.json, o intuito dele é registrar a estrutura de classes e informações importantes do código, para que possamos ter uma visão geral do projeto e facilitar a manutenção e evolução do mesmo.

<!-- Tip: Use /create-agent in chat to generate content with agent assistance -->

Define what this custom agent does, including its behavior, capabilities, and any specific instructions for its operation.