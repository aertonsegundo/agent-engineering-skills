# Gatilhos de adoção

Um `DEFER UNTIL` sem gatilho é só procrastinação. Um gatilho serve para que **ninguém precise
reabrir a discussão** — quando ele dispara, a decisão já está tomada.

## Anatomia

`<métrica> <operador> <limiar> por <janela>, medido em <fonte>` → então `<decisão>`

Os quatro elementos são obrigatórios:
- **métrica** — algo que já existe ou que você diz como instrumentar;
- **limiar** — definido pelo projeto (orçamento de latência, janela de batch, SLO, custo);
- **janela** — evita disparar por pico isolado;
- **fonte** — onde se olha (APM, log, painel do provedor, query, fatura).

**Proibido:** "acima de 10 mil usuários, use Kafka", "quando ficar grande", "quando começar a
doer", "em produção séria". Limite universal e gatilho vago não são gatilhos.

## Famílias de gatilho

**Latência.** p95/p99 da rota X acima do orçamento acordado, por N dias.
*Não* "está lento": nomeie rota, percentil e orçamento.

**Backlog / fila.** Itens pendentes acima de X por Y minutos em horário normal; ou idade do item
mais antigo acima do aceitável para o negócio.

**Janela de processamento.** O job não termina dentro da janela (ex.: precisa acabar antes das 6h)
em N execuções do mês.

**Banco.** Conexões ativas próximas do limite do pool/instância em horário normal; lock/wait
aparecendo no top de queries; tamanho de tabela/índice tornando a manutenção inviável; réplica com
lag acima do tolerado.

**Disponibilidade.** Indisponibilidade acumulada acima do SLO no período, ou N incidentes da mesma
causa. Sem SLO escrito, primeiro escreva o SLO — não compre HA.

**Custo.** Custo mensal atual do arranjo simples maior que o da alternativa, incluindo horas de
operação, por 2 meses seguidos.

**Equipe / deploy.** Deploys bloqueados por coordenação entre times N vezes por mês; rollback de um
módulo obrigando rollback de tudo; mais de um time com ciclo de release próprio no mesmo artefato.

**Regulatório / contratual / organizacional.** Nem toda condição é numérica. Aqui o gatilho é um
**evento verificável com dono**: "se o prontuário digital substituir o papel", "se o contrato do
cliente X exigir isolamento", "quando o segundo time assumir o domínio de faturamento". Sem métrica,
mas sem ambiguidade: dá para responder sim ou não olhando um fato, e alguém sabe quando aconteceu.

**Capacidade operacional.** O gatilho negativo mais importante: existe alguém que saiba operar isso
e esteja disponível quando quebrar? Se não, o gatilho **não** dispara, mesmo com métrica estourada
— nesse caso a resposta é serviço gerenciado ou contratar/treinar, não self-hosted.

**Dados / volume.** Tamanho de índice ou coleção passando o que a instância comporta; taxa de
ingestão acima do que a escrita atual sustenta (medida, não estimada).

**Terceiro / integração.** Indisponibilidade do provedor externo causando perda de evento N vezes;
limite de rate do parceiro atingido.

## Regras de higiene

1. **Um gatilho, uma decisão.** "Se X, então adotar Redis para sessão" — não "então revisar".
2. **Só instrumente o que vai ser olhado.** Se o gatilho depende de métrica que ninguém coleta,
   parte do `DEFER UNTIL` é *instrumentar* — diga isso.
3. **Registre onde o gatilho mora** (ADR, README, issue). Gatilho que só existe na conversa morre
   na conversa.
4. **Gatilho disparado é `ADD NOW`, não debate.** Reabrir só se a evidência mudou.
5. **Gatilho vencido é `REMOVE`.** Se o motivo de um componente existir sumiu, a complexidade sai.
