# Exemplos

Casos resolvidos no formato de saída do gate. Note o tamanho: curto é parte do padrão.

---

## 1. "Vou fazer um MVP para 50 usuários. Devo usar Kubernetes?"

```
ARCHITECTURE FIT

Decisão: DEFER UNTIL
Problema: precisa hospedar e publicar um MVP.
Solução mínima: um container no PaaS (Render/Fly/Railway) + Postgres gerenciado, deploy por git push.
Tecnologia avaliada: Kubernetes.
Por que: não há escala, nem multi-tenancy, nem time de plataforma. 50 usuários cabem numa instância
pequena; o cluster adicionaria um sistema para operar antes de existir produto para operar.
Complexidade adicionada: infra (cluster, ingress, TLS, secrets), operação (upgrade, node pool),
observabilidade nova, conhecimento (ninguém de plantão), custo mínimo ocioso.
Gatilho para subir de nível: já existir cluster e time de plataforma na empresa; ou >6 serviços com
autoscaling heterogêneo; ou exigência escrita de portabilidade entre nuvens.
Caminho de evolução: containerize desde já (Dockerfile + 12-factor). O mesmo container roda no PaaS
hoje e em qualquer cluster depois — a migração é de configuração, não de código.
```

---

## 2. "Tenho jobs que duram 40 segundos e bloqueiam requests."

Escada percorrida em voz alta antes de propor infra:

```
| Decisão | Agora | Motivo | Gatilho futuro |
|---|---|---|---|
| Tornar o job rápido | ADD NOW | perfilar antes: 40s costuma ser N+1, índice faltando ou chamada serial a terceiro | — |
| Tirar da request (202 + status) | ADD NOW | timeout de proxy/navegador e worker preso são o problema real | — |
| Tabela de jobs + worker (SKIP LOCKED) | ADD NOW | dá retry, backoff e paralelismo com a infra já existente | — |
| Broker dedicado (SQS/Rabbit/Redis) | DEFER UNTIL | nenhum consumidor externo, nenhum fan-out | backlog > 500 itens por 15 min em horário normal, ou o Postgres aparecendo no top de contenção |
| Temporal | DEFER UNTIL | é um passo só com retry, não workflow de dias | processo passar a ter múltiplos passos com compensação e estado vivo por dias |
```

```
ARQUITETURA MÍNIMA RECOMENDADA
- App atual + endpoint assíncrono (202 + status consultável)
- Tabela `jobs` no Postgres existente + worker no mesmo deploy
- Métrica de backlog e de idade do job mais antigo

COMPLEXIDADE REJEITADA
- Broker dedicado — sem fan-out nem throughput que justifique — volta com backlog > 500 por 15 min
- Temporal — sem workflow longo nem compensação — volta se surgir saga multi-passo
```

---

## 3. "Tenho três microserviços mas uma equipe de duas pessoas."

```
ARCHITECTURE FIT

Decisão: REMOVE
Problema: três serviços deployados, versionados e observados por duas pessoas. O custo de
coordenação existe; a autonomia que microserviços compram, não — não há times separados para
desbloquear.
Solução mínima: monólito modular — um deploy, três módulos com fronteira explícita, um banco.
Tecnologia avaliada: manter a separação em serviços.
Por que: sem times independentes e sem perfil de escala divergente, o arranjo entrega latência de
rede, transação distribuída, deploy coordenado e observabilidade tripla — um monólito distribuído.
Complexidade adicionada (que sai): 3 pipelines, 3 runtimes, contratos entre serviços, tracing
distribuído, plantão fragmentado.
Gatilho para dividir de novo: um time separado assumir um domínio; ou um componente precisar de
escala/runtime radicalmente diferente; ou exigência de isolamento regulatório.
Caminho de evolução: funda primeiro os dois que mais conversam entre si, mantendo os módulos com
interface pública clara. Dividir depois custa semanas; conviver com o arranjo atual custa todo dia.
```

Se o usuário disser que a divisão é imposta por contrato/regulação, isso é evidência: a decisão
vira `KEEP`, e o gate passa a cortar complexidade **dentro** dela (um banco por serviço só onde
preciso, observabilidade unificada, deploy conjunto).

---

## 4. "Precisamos processar pagamentos e não podemos perder eventos." — YAGNI não se aplica

```
ARCHITECTURE FIT

Decisão: ADD NOW
Problema: evento de pagamento não pode ser perdido nem processado duas vezes. Requisito de
integridade financeira — não é hipótese de escala.
Solução mínima (e ela é obrigatória, não opcional):
- webhook do PSP gravado cru e idempotente por `event_id` (unique), antes de qualquer lógica;
- mudança de estado + evento na MESMA transação (outbox);
- despachante com retry/backoff lendo o outbox;
- conciliação periódica contra o extrato do PSP;
- auditoria append-only das transições.
Tecnologia avaliada: outbox transacional no Postgres existente × broker × event sourcing completo.
Por que: a garantia necessária é atomicidade + idempotência + reprocesso auditável. Outbox entrega
as três com o banco que já existe. Broker sozinho NÃO resolve o "gravei e não publiquei"; event
sourcing resolve, mas cobra um modelo novo para o sistema inteiro.
Complexidade adicionada: uma tabela de outbox, um despachante, um job de conciliação, alertas.
Gatilho para subir de nível: múltiplos consumidores independentes do evento de pagamento, ou
exigência regulatória de trilha de eventos completa → então broker / event sourcing no domínio
financeiro apenas.
Caminho de evolução: o outbox já é o log de eventos; publicar para um broker depois é trocar o
destino do despachante.
```

**Regra demonstrada:** o gate corta infraestrutura, nunca a garantia. "Só grava e reza, é MVP" é
falha do gate.

---

## 5. "Quero Redis porque talvez fique rápido."

```
ARCHITECTURE FIT

Decisão: DEFER UNTIL
Problema: nenhum problema comprovado. "Talvez fique rápido" é benefício hipotético.
Solução mínima: medir. Ache as rotas lentas no APM e as queries no `pg_stat_statements`; na maioria
dos casos falta índice. Se sobrar leitura cara e estável, cache em memória do processo com TTL.
Tecnologia avaliada: Redis.
Por que: sem métrica não há como saber se o gargalo é banco, N+1, serialização ou terceiro. Cache
sobre query ruim esconde o bug e cria o segundo problema (invalidação).
Complexidade adicionada: componente stateful novo, conexão, segredo, política de invalidação,
memória, e um modo de falha novo (cache stale servindo dado errado).
Gatilho para subir de nível: cache precisar ser coerente entre instâncias (invalidação cruzada,
rate limit ou lock distribuído, sessão compartilhada); ou p95 da rota continuar acima do orçamento
com índice e cache local já aplicados.
Caminho de evolução: esconda o cache atrás de `get/set/invalidate`. Trocar in-memory por Redis vira
uma implementação nova, não uma refatoração.
```

---

## 6. "O PostgreSQL já está saturando conexões e temos métricas mostrando o gargalo."

```
ARCHITECTURE FIT

Decisão: ADD NOW
Problema: conexões no limite da instância em horário normal, com métrica — requests falhando ou
enfileirando no pool.
Solução mínima: PgBouncer/pooler em transaction mode (ou o pooler do provedor gerenciado) + revisar
o tamanho do pool por instância. Esse é o degrau mais barato e resolve a causa direta.
Tecnologia avaliada: pooler × réplica de leitura × Redis × sharding.
Por que: a evidência existe e é específica — é saturação de *conexões*, não de CPU/IO. Réplica não
resolve conexão; Redis não resolve conexão; sharding é ordens de grandeza acima do problema.
Complexidade adicionada: um componente (quase sempre gerenciado), atenção a prepared statements e
a sessões em transaction mode.
Gatilho para subir de nível: se depois do pooler a CPU/IO do primário for o limite → réplica de
leitura para relatórios; se a contenção for de escrita → particionamento do que cresce.
Caminho de evolução: pooler é transparente para a aplicação; entra e sai por string de conexão.
```

**Regra demonstrada:** com evidência, o gate **aprova** — e ainda assim escolhe o menor degrau que
ataca a causa medida.

---

## 7. "Devemos usar Temporal?"

```
| Decisão | Agora | Motivo | Gatilho futuro |
|---|---|---|---|
| cron / job agendado | KEEP | cobre o periódico tolerante a atraso | — |
| fila simples (tabela + worker) | ADD NOW se houver trabalho disparado por evento com retry | retry, backoff e paralelismo sem componente novo | — |
| Temporal | DEFER UNTIL | requisitos atuais são de um passo com retry | processo com estado vivo por dias + compensação/saga entre passos + retomada auditável pós-crash |
```

Se o usuário confirmar dois ou mais dos requisitos de durable execution (workflow de dias,
compensação, retomada exata, coordenação com aprovação humana), a decisão vira `ADD NOW` — e a
recomendação é a versão **gerenciada** (Temporal Cloud), não cluster self-hosted, salvo equipe de
plataforma existente.

Se faltar informação sobre a duração e os passos do processo:

```
ARCHITECTURE FIT

Decisão: INSUFFICIENT EVIDENCE
Falta saber: (1) o processo dura minutos ou dias? (2) há passos que precisam ser desfeitos se um
passo falhar? (3) quantos serviços/terceiros participam? (4) alguém opera isso quando quebrar?
Enquanto isso, a solução mínima é fila simples com retry — ela não fecha nenhuma porta.
```
