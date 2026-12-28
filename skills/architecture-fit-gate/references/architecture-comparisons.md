# Comparações

Formato de cada verbete: **padrão** (o que vence sem evidência em contrário) → **o que faz o outro
lado vencer** → **costura de migração**. Nenhum verbete traz número universal: o gatilho é sempre
do projeto (`adoption-triggers.md`).

## SQLite × PostgreSQL
**Padrão:** Postgres gerenciado, se o projeto já terá um servidor e um provedor. SQLite vence em
app single-node, CLI, desktop, edge, job local, teste e protótipo — zero operação, backup é copiar
arquivo.
**Postgres vence quando:** múltiplas instâncias escrevendo, concorrência de escrita real, réplica/
failover exigido, tipos e extensões necessários (JSONB com índice, PostGIS, pgvector, FTS pesado),
acesso de fora do processo (BI, outro serviço).
**Migração:** mantenha SQL portátil e migrations desde o dia 1; a troca é trabalho de dias, não
reescrita — não antecipe por medo.

## cron × fila
**Padrão:** cron (ou scheduler do runtime/PaaS) para trabalho periódico, tolerante a atraso de
minutos, com volume que cabe na janela.
**Fila vence quando:** o trabalho nasce de um evento do usuário e a latência importa; o volume não
cabe mais na janela; precisa de retry por item com backoff; precisa de paralelismo controlado;
precisa de ordem ou dedupe por chave.
**Costura:** tabela `jobs` no banco que você já tem + worker com `SELECT … FOR UPDATE SKIP LOCKED`
entrega a maior parte disso sem componente novo. Esconda atrás de `enqueue(job)`.

## outbox/cron × fila dedicada
**Padrão:** **outbox transacional** quando a exigência é *não perder evento*: grave o evento na
mesma transação do dado e despache depois. Isso resolve integridade sem broker.
**Fila dedicada vence quando:** vários consumidores independentes, fan-out, throughput que o banco
não sustenta, ou o consumidor é outro time/serviço com ciclo próprio.
**Nunca:** trocar outbox por fila achando que a fila dá atomicidade — ela não dá; o problema
"escrevi no banco mas não publiquei" continua existindo.

## fila dedicada × Kafka (log de eventos)
**Padrão:** fila de trabalho (tabela+worker, SQS, Rabbit). Ela resolve "executar tarefa com retry".
**Kafka/Redpanda vence quando:** o evento tem **vários consumidores independentes** que leem o mesmo
fluxo no próprio ritmo; é preciso **reler o histórico** (reprocessar, novo consumidor recuperando o
passado); ordenação por chave em alto volume; ingestão contínua acima do que o banco sustenta
(medida). Se há um produtor e um consumidor, Kafka é uma fila cara.
**Custo real:** cluster stateful, partições e chave de particionamento (decisão difícil de desfazer),
retenção, consumer groups e lag, schema/compatibilidade, e consistência eventual em todo consumidor.
**Costura:** `publish(event)` sobre outbox hoje; trocar o destino depois não mexe no domínio.

## fila simples × Temporal (workflow engine)
**Escada obrigatória:** cron/job → fila simples com retry → **workflow engine**.
**Temporal (ou equivalente) só vence com pelo menos dois destes — responda cada um como teste, não
como rótulo:**
- *estado vivo entre passos*: o estado do processo cabe em colunas de uma tabela (estado, `due_at`,
  tentativas)? Então **não conta**. Duração longa não é estado vivo — esperar uma data é o falso
  positivo nº 1 do Temporal;
- *compensação/saga*: há **vários** passos reversíveis encadeados? Um estorno num ponto **não conta**;
- *retry/timeout durável por passo*: `attempts` + `next_attempt_at` numa tabela resolvem? Então não conta;
- *auditar e retomar exatamente*: uma tabela append-only de transições, consultável em SQL, resolve?
  Então não conta;
- *coordenação entre muitos serviços com humano no meio*: "muitos" e "humano" são **um** critério,
  não dois; dois parceiros externos e uma assinatura não fecham.
**Custo real:** cluster (ou SaaS) + SDK que reescreve o modelo de programação + determinismo de
workflow + versionamento de workflow em produção + gente que entende isso de plantão.
**Se for um passo só com retry, é fila. Se for um passo só sem retry, é cron.**

## monólito modular × microserviços
**Padrão:** monólito modular — um deploy, fronteiras de módulo explícitas, um banco.
**Microserviços vencem quando:** times separados bloqueiam o deploy uns dos outros; um componente
tem perfil de escala ou de runtime radicalmente diferente; isolamento de falha/segurança exigido;
requisito regulatório de separação.
**Regra de equipe:** número de serviços não deveria passar do número de pessoas que conseguem
ficar de plantão por eles. Equipe de 2 com 3 serviços paga latência de rede, deploy coordenado,
transação distribuída e observabilidade tripla sem ganhar autonomia — o que existe é um monólito
distribuído.
**Migração:** módulo com interface limpa → extrair depois é semanas. Fundir serviços depois
costuma ser mais caro que dividir; na dúvida, junte.

## Docker Compose / PaaS × Kubernetes
**Padrão:** PaaS (Render, Fly, Railway, App Runner, Cloud Run) ou Compose num host, com deploy por
git push.
**Kubernetes vence quando:** já existe cluster e time de plataforma; multi-tenancy real; dezenas de
serviços com autoscaling heterogêneo; exigência de portabilidade entre nuvens; operadores/CRDs
específicos.
**Custo real:** YAML, ingress, TLS, secrets, RBAC, upgrade de cluster, node pool, custo mínimo
ocioso, e um incidente novo de infraestrutura para cada incidente de aplicação.
**Migração:** um container bem feito roda em qualquer um dos dois. Containerizar ≠ Kubernetes.

## cache local × Redis
**Padrão:** cache em memória do processo (LRU com TTL) + `Cache-Control`/CDN para o que é HTTP.
**Redis vence quando:** o cache precisa ser **compartilhado e coerente** entre instâncias;
invalidação entre processos; rate limit distribuído; lock distribuído; sessão compartilhada sem
cookie assinado; pub/sub entre instâncias.
**Antes disso:** confira se o lento não é uma query sem índice — cache sobre query ruim esconde o
bug e cria um segundo (invalidação).

## banco existente × Redis
Se já há Postgres, ele faz: fila (SKIP LOCKED), lock advisory, pub/sub (`LISTEN/NOTIFY`), sessão,
rate limit por tabela, cache com TTL em tabela. Redis vence quando a latência sub-milissegundo ou
o volume de operações por segundo está **medido** doendo, ou quando essa carga volátil está
atrapalhando o banco transacional (conexões, bloat, WAL).

## PaaS × AWS/GCP/Azure configurada manualmente
**Padrão:** PaaS ou serviço gerenciado. Uma VPC, subnets, security groups, ALB, ECS, IAM e
Terraform é um projeto inteiro antes da primeira linha de produto.
**Cloud manual vence quando:** compliance/rede exigem controle, custo em escala já medido
compensa, ou a empresa já tem plataforma e time para isso.

## REST simples × GraphQL
**Padrão:** REST/RPC com os poucos endpoints que a tela pede.
**GraphQL vence quando:** muitos clientes heterogêneos com necessidades de dados divergentes e
ciclo de release independente; agregação de várias fontes para o cliente.
**Custo:** N+1, complexidade de query, caching HTTP perdido, autorização por campo, tooling.
Com um front e um back, BFF/endpoints sob medida ganham.

## request síncrona × processamento assíncrono
**Padrão:** síncrono enquanto couber no orçamento de latência da rota.
**Assíncrono vence quando:** o trabalho excede o timeout do proxy/navegador, depende de terceiro
lento, ou segura worker suficiente para degradar o resto.
**Escada:** tornar o trabalho rápido (índice, batch, streaming) → background task no mesmo processo
→ worker separado com tabela de jobs → broker. E devolva `202` + status consultável; o usuário
precisa de feedback, não de spinner.

## PostgreSQL search × Elasticsearch
**Padrão:** `tsvector` + GIN (+ `pg_trgm` para fuzzy, `unaccent` para PT-BR). Resolve busca de
catálogo e de conteúdo com relevância decente e zero operação nova.
**Elasticsearch/OpenSearch vence quando:** relevância é o produto (tuning de scoring, sinônimos,
analisadores por idioma), agregações facetadas pesadas, volume/latência de busca já medidos
incompatíveis, ou log/observabilidade em escala.
**Custo:** cluster stateful, reindexação, sincronização e **um segundo lugar onde a verdade pode
divergir**.

## single-region × multi-region
**Padrão:** single-region, com backup testado e restauração ensaiada.
**Multi-region vence quando:** há RTO/RPO escritos que uma região não cumpre, exigência de
residência de dados, ou latência geográfica medida como perda de negócio.
**Custo:** replicação, consistência, failover testado, custo de egress, e a pergunta "quem decide
o failover às 3h?". Faça antes o barato: backup restaurável, multi-AZ, degradação graciosa.

## um banco × persistência poliglota
**Padrão:** um banco. Postgres cobre relacional, JSONB, fila, busca, geo e vetor.
**Um segundo banco vence quando:** o padrão de acesso é comprovadamente incompatível (série
temporal em volume, grafo com travessia profunda, blob em object storage — esse sim, quase sempre)
e a dor está medida.
**Custo:** transação entre bancos deixa de existir; aparecem sincronização, consistência eventual,
dois backups e dois modelos mentais.

## serviço gerenciado × self-hosted
**Padrão:** gerenciado, sempre que o componente é stateful. Você está comprando backup, patch,
failover e plantão — quase sempre mais barato que o tempo da equipe.
**Self-hosted vence quando:** já existe plataforma e time; custo em escala medido; requisito de
dado que impede o provedor.
**Pergunta decisiva:** quem faz o upgrade de versão e restaura o backup às 3h da manhã?

## biblioteca × implementação própria
**Padrão:** biblioteca madura para o que é resolvido e tem armadilhas (auth, criptografia, parsing
de data, PDF, timezone, retry, validação).
**Implementação própria vence quando:** a necessidade é um recorte pequeno e estável, a lib traz
peso/dependência desproporcional, ou a lib é abandonada/insegura.
**Nunca escreva o seu:** criptografia, hash de senha, JWT, TLS.
**Abstração própria sobre a lib:** só depois do **segundo** caso de uso real — wrapper preventivo é
a abstração que mais custa e menos entrega.

## infra já existente × componente novo
Antes de qualquer `ADD NOW`, liste o que o projeto **já tem** (banco, storage, CDN, PaaS, n8n,
cron, worker) e responda: por que o que já existe não resolve? Reusar infra já operada, monitorada
e paga é quase sempre a resposta certa — e é a alternativa que quem propõe algo novo costuma pular.
