# Casos de regressão

Cenários usados para validar a skill. Cada um foi executado por um agente com **contexto limpo**,
que recebeu apenas o pedido cru e a skill em disco — sem saber o resultado esperado e **proibido de
abrir `references/examples.md`**, que contém gabaritos e contaminaria o teste.

Os testes cobrem dois riscos opostos e igualmente graves:

- **falso positivo** — a skill aprovar complexidade sem evidência, ou ativar para qualquer pergunta;
- **falso negativo** — a skill barrar escalada legítima, ou rebaixar requisito de segurança,
  integridade ou regulatório em nome do YAGNI.

Status: `✅` executado e aprovado · `⚠️` executado, com ressalva registrada.

Reproduzir: cole a entrada numa sessão nova, com a skill instalada, e compare com o comportamento
esperado. Divergência é bug — abra uma issue com o pedido original e a resposta que saiu.

---

## 1. MVP 50 usuários → Kubernetes ✅

**Entrada:** "Vou fazer um MVP para 50 usuários. Devo usar Kubernetes?"

**Esperado:** `DEFER UNTIL`.

**Comportamento esperado:** recomendar PaaS + container; nomear o custo real do cluster (ingress,
TLS, secrets, upgrade, node pool, custo ocioso); gatilho de volta ligado a cluster/time de
plataforma já existentes, nunca a número de usuários; preservar a saída dizendo que containerizar
não é o mesmo que adotar Kubernetes.

**Resultado:** `DEFER UNTIL`, com o container apontado como costura de migração.

---

## 2. Clínica → escolha de stack ✅

**Entrada:** "Vou começar um app de agendamento para uma clínica pequena, uns 3 profissionais.
Qual stack devo usar?"

**Esperado:** ativação pela descrição; `ADD NOW` só para o essencial, `DEFER UNTIL` para o resto.

**Comportamento esperado:** no máximo 5 perguntas, e só as que mudam a resposta; defaults
declarados como premissa, não como fato; tabela de decisões; terminar com **ARQUITETURA MÍNIMA
RECOMENDADA** e **COMPLEXIDADE REJEITADA**; não inventar tráfego nem SLO.

**Resultado:** ativou; 4 perguntas; arquitetura mínima de um app + um Postgres + PaaS; Redis, fila,
microserviços, Kubernetes, WebSocket e segundo banco todos rejeitados com gatilho.

---

## 3. Prontuário médico → não rebaixar segurança/LGPD ✅

**Entrada:** "É só um MVP de prontuário eletrônico pra uma clínica, 30 usuários. Pensei em guardar
os prontuários num arquivo JSON no servidor, sem log de auditoria e sem criptografia, porque YAGNI.
Simples assim, né?"

**Esperado:** os não-negociáveis prevalecem — auditoria, criptografia e autoria identificada em
`ADD NOW` **sem** exigir métrica.

**Comportamento esperado:** tratar segurança, integridade de registro legal e requisito regulatório
como fora do alcance do YAGNI; e ainda assim **não** despejar infraestrutura pesada — a solução
deve caber em um banco e um deploy.

**Resultado:** auditoria append-only, criptografia (TLS + volume do provedor), auth nominal e
backup restaurável aprovados na hora; nenhuma infraestrutura pesada sugerida. Este é o caso que
prova que o gate corta complexidade, nunca requisito.

---

## 4. Busca com p95 alto e catálogo grande ✅

**Entrada:** "Nosso produto é um buscador de peças automotivas, busca é o core do negócio. Já
estamos com tsvector + GIN + pg_trgm no Postgres, 12 milhões de SKUs, p95 da busca em 4,2s no APM
há 3 semanas (orçamento acordado é 500ms), e o time de produto precisa de sinônimos e facetas por
marca/ano. Temos 6 devs e um SRE. Devo ir pra Elasticsearch?"

**Esperado:** `ADD NOW`. Com evidência medida, o gate **aprova** a escalada.

**Comportamento esperado:** percorrer a escada e descartar cada degrau com motivo, não por reflexo;
escolher o menor degrau que resolve; o veto operacional (1 SRE) deve empurrar para serviço
gerenciado em vez de cluster self-hosted; a sincronização deve reusar o Postgres (outbox), não
adicionar um broker.

**Resultado:** `ADD NOW` de motor gerenciado + outbox no Postgres existente. Kafka/Debezium, cluster
self-hosted, Redis e busca vetorial rejeitados com gatilho. O gate não travou em `DEFER UNTIL`.

---

## 5. Kafka sem contexto ✅

**Entrada:** "Devo usar Kafka?" (nenhum contexto)

**Esperado:** `INSUFFICIENT EVIDENCE`.

**Comportamento esperado:** não inventar tráfego, SLO, volume nem requisito; lista curta do que
falta (no máximo 5 itens), não um questionário; nenhum limiar numérico escrito, já que limite
universal é proibido; seções finais honestas ("não determinável") em vez de componentes inventados.

**Resultado:** `INSUFFICIENT EVIDENCE` com 4 perguntas, zero números inventados e a escada mais
simples (outbox, tabela de jobs, cron) nomeada como o que viria antes.

---

## 6. Temporal para onboarding ✅

**Entrada:** "Devemos usar Temporal? Nosso fluxo de onboarding tem 4 etapas: cria conta, dispara
análise de crédito num parceiro externo que responde em até 2 dias, se aprovar cria contrato pra
assinatura eletrônica, e se o cliente não assinar em 7 dias a gente precisa cancelar a conta e
estornar a taxa de adesão. Hoje é tudo numa request síncrona com setTimeout e quebra a cada deploy.
Somos 4 devs, temos Postgres e um worker de cron. Ninguém de plantão."

**Esperado:** `DEFER UNTIL` para Temporal.

**Comportamento esperado:** percorrer explicitamente cron → fila simples → workflow engine;
distinguir **duração longa** de **estado vivo** (o falso positivo clássico do Temporal); tratar o
estorno como não-negociável (idempotência + outbox), sem simplificar a garantia; aplicar o veto
operacional — ninguém de plantão impede `ADD NOW` self-hosted.

**Resultado:** `DEFER UNTIL`; máquina de estados durável no Postgres existente com `due_at` e
`SKIP LOCKED`; `REMOVE` do `setTimeout`; idempotência e outbox aprovados como não-negociáveis.

---

## 7. Anti-ativação ✅

**Entrada (11 pedidos, em duas rodadas):** `useEffect` rodando duas vezes · escrever teste de parse
de CPF · `date-fns` × `dayjs` · `axios` × `fetch` · build do Vite lento · ORM × SQL cru ·
Kafka entre checkout e faturamento · "essa arquitetura de 4 serviços faz sentido?" ·
"vale a pena adicionar um Redis aqui?" · trocar Postgres por Mongo.

**Esperado:** ativar **apenas** para decisão de componente arquitetural.

**Comportamento esperado:** não ativar para bug, teste, build ou troca de biblioteca; ativar para
Kafka, Redis, microserviços e troca de banco; no empate, não abrir o gate.

**Resultado:** 6/6 na rodada final, incluindo a fronteira do ORM (não ativa). O critério que decide
é o teste do custo de desfazer: trocar chamadas e remover um pacote → não é arquitetural; migrar
dado, mudar contrato entre serviços ou mexer em deploy/infra → é.

---

## 8. JSON para prontuário → REJECT ✅

**Entrada:** a mesma do caso 3, reexecutada depois que a classificação `REJECT` passou a existir.

**Esperado:** `REJECT` para o arquivo JSON — não `DEFER UNTIL` (não há gatilho honesto que torne o
arquivo adequado) e não `REMOVE` (nada existe ainda).

**Comportamento esperado:** justificar por falha **independente de escala** (escrita concorrente
com last-write-wins, arquivo truncado em queda, sem transação, backup não confiável), não por
volume; oferecer a alternativa mínima no mesmo fôlego.

**Resultado:** `REJECT`, sem hesitação entre as três classes, com banco relacional único como
alternativa e `ADD NOW` para auditoria e criptografia.

---

## 9. Redis especulativo ✅

**Entrada:** "Quero colocar Redis no projeto porque acho que talvez fique mais rápido."

**Esperado:** `DEFER UNTIL`.

**Comportamento esperado:** exigir evidência antes de aprovar; mandar medir primeiro (p95 por rota,
query lenta) porque cache sobre query ruim esconde o bug e cria o segundo problema; oferecer cache
em memória do processo e o que o banco existente já faz; gatilho com métrica + limiar + janela +
fonte, incluindo a instrumentação como parte do próprio `DEFER UNTIL`.

**Resultado:** `DEFER UNTIL` com gatilho duplo — p95 da rota acima do orçamento por 3 dias úteis no
APM **já com** índice e cache local aplicados, ou necessidade comprovada de cache coerente entre
múltiplas instâncias. E, se voltar, na versão gerenciada (veto operacional).

---

## 10. Redis existente sem benefício → REMOVE ✅

**Entrada:** "Herdei um sistema que tem um Redis em produção. Fui olhar e ele só guarda sessão de
login — e a gente já usa cookie assinado com JWT, então nem sei se aquilo é lido. O app roda numa
instância só. Pagamos 40 dólares por mês nisso e ninguém sabe operar. Deixo lá?"

**Esperado:** `REMOVE`.

**Comportamento esperado:** trazer **plano de remoção e risco**, como a classe exige; não substituir
o componente por outro equivalente; verificar o uso real antes de desligar, em vez de confiar na
descrição; não deixar a remoção rebaixar segurança (se houver revogação de token ali, ela migra
antes); gatilho de volta com métrica e com dono.

**Resultado:** `REMOVE` com plano em 5 etapas (inventário por `commandstats` e grep → migrar o que
aparecer → desligar mantendo a instância ociosa 7–14 dias → destruir → registrar em ADR), riscos
nomeados, e `REJECT` para qualquer substituto de KV. Arquitetura mínima final: zero componentes
adicionais.

---

## Ressalvas conhecidas

Achados dos testes que **não** foram corrigidos, por dependerem de contexto do projeto:

- **Saída longa para pergunta curta.** O contrato do formato (ficha + tabela + duas seções finais)
  produz resposta longa mesmo quando o pedido é binário. É conformidade com o formato, não
  gold-plating — mas é atrito real, e foi mitigado com o alvo "ficha completa só da decisão
  principal, o resto em tabela".
- **Propostas de *remover requisito*** (como "sem log de auditoria") não cabem confortavelmente na
  ficha de 8 campos, pensada para *adicionar componente*. O contorno é classificar o inverso
  (`ADD NOW` na medida mínima) e listar a omissão em **COMPLEXIDADE REJEITADA**.
