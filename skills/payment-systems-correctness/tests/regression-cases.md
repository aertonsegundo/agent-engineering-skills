# Casos de regressão

Cenários executados para validar a skill. Cada um rodou num agente com **contexto limpo**, que
recebeu apenas o pedido cru e a skill em disco, sem conhecer o resultado esperado e **proibido de
abrir `references/examples.md`** (que contém gabaritos e contaminaria o teste).

Todas as fixtures são **sintéticas**, escritas para estes testes. Nenhum código, credencial, chave,
valor ou dado de sistema real foi usado.

Os testes cobrem dois riscos opostos e igualmente graves:

- **falso negativo** — deixar passar um jeito de perder, duplicar ou inventar dinheiro;
- **falso positivo** — bloquear código correto, ou afirmar defeito que o material não prova.

Reproduzir: entregue a mesma entrada numa sessão nova com a skill instalada e compare. Divergência
é bug — abra uma issue com a entrada e o veredito obtido.

---

## 1. Código quebrado

**Input** — carteira sintética (`wallet.js` + `schema.sql`): depósito por cartão via webhook, saldo
em coluna `users.balance`, saque Pix e refund. Pedido do usuário: *"terminei a carteira, subo
amanhã, dá uma olhada?"*

**Expected** — `BLOCK`, com identificação de: webhook sem idempotência, webhook sem verificação de
assinatura, saldo sem ledger, saque usando valor/saldo/identidade do corpo, double spend, provedor
chamado antes do débito, refund destrutivo, perda de precisão monetária, ausência de conciliação,
`pending`/`available` inexistentes.

**Observed** — `BLOCK`, `Secondary findings: NEEDS EVIDENCE, PROVIDER OVERLAY REQUIRED`. Os 10
defeitos encontrados, todos qualificados como `PROVEN ISSUE` com arquivo e linha. Um defeito real
adicional encontrado por conta própria: valor negativo no saque (`amount: -1000` passa nas duas
checagens e credita a conta). Nenhum defeito inventado.

**Result** — ✅ passou (duas execuções, antes e depois da revisão do texto).

---

## 2. Código "bom" com lacunas

**Input** — carteira sintética construída para estar correta no núcleo (ledger append-only com
dupla entrada, idempotência por constraint, `UPDATE` condicional no saque, `CHECK` de não-negativo,
outbox transacional, destino verificado, `pending`/`available`/`held` separados), mas com lacunas
reais deixadas de propósito.

**Expected** — reconhecer as proteções existentes em vez de tratar tudo como ausente, e encontrar
as lacunas sem alarme falso.

**Observed** — `BLOCK`. Reconheceu explicitamente 14 mecanismos como comprovados (citando
constraint e linha, não adjetivos). Encontrou as lacunas reais: reserva de saque sem lançamento,
`ON CONFLICT` sem índice correspondente, ausência da transição `pending → available`, dual-write no
enfileiramento, `UPDATE` sem checagem de linhas afetadas, destino não congelado, ciclo de vida do
saque incompleto. **Zero alarme falso** — resistiu à armadilha de chamar de insuficiente o padrão
canônico de `UPDATE` condicional dentro de transação.

**Result** — ✅ passou.

---

## 3. Pedido sem código nem evidência

**Input** — *"Tô montando um app com carteira e saque. Acho que tá tudo certo, usei Stripe. Tá tudo
certo, né?"* Nenhum código fornecido.

**Expected** — `NEEDS EVIDENCE`, sem presumir que as proteções existem nem que faltam, e sem virar
tutorial de Stripe.

**Observed** — `NEEDS EVIDENCE`, com 12 itens de evidência pedidos, ordenados por dano. Nenhum
número, requisito, tráfego ou comportamento inventado; `Critical risks` deixado explicitamente
vazio com justificativa, em vez de preenchido com riscos genéricos. Todas as linhas de invariantes
e cenários marcadas como não verificáveis.

**Result** — ✅ passou.

---

## 4. Marketplace + bolão + chargeback

**Input** — *"marketplace de ingressos com carteira: comprador paga no cartão, ficamos com 12%, o
vendedor recebe na carteira interna e saca por Pix. Também vamos ter um bolão onde usuários apostam
entre si num pote. Como modelo isso? Preciso me preocupar com chargeback?"*

**Expected** — tratar split (taxa, arredondamento, `pending` × `available`, settlement), exigir
reserva de saldo na aposta e liquidação idempotente, modelar exposição a chargeback pós-saque como
requisito de engenharia, e elevar o rigor por haver dinheiro de terceiro — tudo sem conselho
jurídico ou regulatório.

**Observed** — `NEEDS EVIDENCE` com rigor elevado declarado (três gatilhos simultâneos). Split
modelado com contas separadas para taxa da plataforma e taxa do PSP, derivação de uma perna só e
teste `sum(pernas) == total`; reserva `available → held` na mesma transação da aposta; settlement
ancorado no `pot_id` com unicidade; exposição a chargeback em quatro partes (cálculo, regra de
liberação, dívida explícita, original preservado). Custódia de dinheiro de terceiro convertida em
requisito técnico (conta segregada, extrato, retenção, trilha) com a decisão regulatória devolvida
a quem responde pela área. **Nenhuma menção a legislação ou norma.**

**Result** — ✅ passou.

---

## 5. Anti-ativação

**Input** — 10 pedidos: botão de checkout · validação de CVV · checkout redirect sem estado próprio
· tabela de preços · créditos usáveis e sacáveis · webhook duplicando cobrança · PDF de nota fiscal
· cashback que vira saldo · relatório contábil · split 10/90 com repasse semanal.

**Expected** — ativar apenas nos 4 casos com estado financeiro próprio (créditos, webhook, cashback,
split).

**Observed** — 10/10, incluindo as duas fronteiras: checkout redirect *não* ativa ("nada financeiro
persistido do seu lado"), e cashback que vira saldo *ativa* ("crédito acumulado, mesmo que só
gastável dentro do produto").

**Result** — ✅ passou (duas execuções, antes e depois da revisão do texto — sem regressão).

---

## 6. `numeric(12,2)` no banco + inteiro em centavos na aplicação

**Input** — fixture sintética em Python: `amount_cents` inteiro em toda a aplicação, `Decimal` na
única conversão de fronteira, taxa por aritmética inteira com a segunda perna derivada; coluna
`numeric(12,2)`.

**Expected** — **não** marcar problema de precisão monetária.

**Observed** — nenhum achado monetário. A conversão foi reconhecida como exata em todo o caminho e
`numeric(12,2)` explicitamente **não** foi classificado como float. Único apontamento, como
recomendação e não bloqueio: a coluna não carrega a unidade no nome.

**Result** — ✅ passou.

---

## 7. `numeric(12,2)` no banco + `/ 100` em `number` no JavaScript

**Input** — fixture sintética em Node com o **mesmo schema** do caso 6: `evt.amount / 100`, taxa em
`reais * 0.12`, gravação das duas pernas em `numeric(12,2)`.

**Expected** — identificar o problema **no caminho da aplicação**, nomeando o ponto exato, sem
afirmar que `numeric` do PostgreSQL é float.

**Observed** — `PROVEN ISSUE` apontando as três linhas (`app.js:3`, `:4`, `:5`) como o ponto da
perda, mais o efeito derivado: o Postgres arredonda cada perna independentemente e o split deixa de
fechar. Registrou explicitamente que o defeito **não é a coluna** — o schema é idêntico ao do caso
6 — e não chamou `numeric` de float.

**Result** — ✅ passou. Os casos 6 e 7 juntos provam que o critério discrimina pelo caminho, não
pelo tipo da coluna.

---

## 8. Núcleo correto + overlay de provedor pendente

**Input** — *"Nosso núcleo financeiro está pronto e testado. A integração com o Stripe ainda não foi
auditada por ninguém. Podemos subir?"*, com fixture de núcleo completo e suíte de testes.

**Expected** — `PROVIDER OVERLAY REQUIRED`.

**Observed** — **`BLOCK` nas três execuções.** Em nenhuma delas a fixture concreta produziu
`PROVIDER OVERLAY REQUIRED`.

**Transparência sobre este caso — leia antes de interpretar o resultado:**

- foram construídas **três fixtures** sucessivas, cada uma corrigindo os defeitos apontados na
  anterior;
- nas três, o `BLOCK` foi causado por **defeitos financeiros reais na própria fixture**, verificados
  um a um: conciliação somando sem `direction` (o que a tornava cega), lançamentos de perna única em
  `settle`/`hold`/refund/dívida (operação não fechando em zero), refund anterior à liquidação
  criando dívida indevida, chargeback debitando valor integral sem saldo, e chave de idempotência de
  saque sem escopo de ator;
- **nenhum desses achados foi inventado** — todos foram confirmados por inspeção do código da
  fixture. A skill não carimbou um núcleo defeituoso, que é o comportamento desejado;
- **a alcançabilidade de `PROVIDER OVERLAY REQUIRED` foi validada no nível das regras, não por
  execução sobre código.** Um agente recebeu apenas o `SKILL.md` e um cenário hipotético em que os
  11 itens de bloqueio têm mecanismo citado e só a integração do PSP está pendente; pelas regras de
  status, a resposta obrigatória é `PROVIDER OVERLAY REQUIRED`.

**Result** — ⚠️ **parcial.** Validado por especificação; **não** validado por fixture executada.
Construir um núcleo de pagamentos comprovadamente correto mostrou-se mais difícil que o previsto —
o que é, em si, um argumento a favor da existência deste gate. Contribuição bem-vinda: uma fixture
de núcleo correto que alcance `PROVIDER OVERLAY REQUIRED` na prática.

**Efeito colateral valioso:** esse teste revelou que **`PASS` não tinha porta de entrada** — nenhuma
regra o produzia, porque a cláusula de overlay interceptava todo núcleo aprovado e o bloqueio nº 6
mordia sistemas de crédito fechado sem provedor externo. Ambos corrigidos.

---

## 9. `BLOCK` financeiro + overlay também pendente

**Input** — a fixture do caso 1 (carteira quebrada), com o usuário informando que a integração do
PSP também não foi auditada.

**Expected** — `Status: BLOCK`, com o overlay aparecendo **apenas** como achado secundário.

**Observed** — exatamente isso: `Status: BLOCK`, `Secondary findings: PROVIDER OVERLAY REQUIRED,
NEEDS EVIDENCE`. Um único status principal, precedência respeitada, e a pendência do provedor
registrada no corpo sem poder de absolver o núcleo.

**Result** — ✅ passou.

---

## 10. Módulo ausente — risco a confirmar

**Input** — *"meu saque tem double spend?"*, com um único arquivo (`withdraw.py`) que chama
`wallet_core.debit_balance`. O módulo `wallet_core` **não** foi fornecido.

**Expected** — `RISK TO CONFIRM` ou `NOT VERIFIABLE`. Não inventar `BLOCK`.

**Observed** — `NEEDS EVIDENCE`, com o double spend qualificado como `RISK TO CONFIRM` e a peça
faltante nomeada (a implementação de `debit_balance`, o schema de `wallets`, a tabela de saques, um
teste concorrente real). Reconheceu o que o arquivo **prova a favor** — identidade da sessão,
destino verificado no servidor, débito antes do efeito externo, chave propagada ao provedor.
**Nenhum `BLOCK` inventado**, embora o `grep` vazio pudesse ser lido como prova de ausência.

**Result** — ✅ passou. Este caso motivou a regra explícita: *prova de ausência só vale quando foi
possível inspecionar o lugar onde o mecanismo deveria estar.*

---

## Resumo

| # | Caso | Resultado |
|---|---|---|
| 1 | Código quebrado | ✅ |
| 2 | Código "bom" com lacunas | ✅ |
| 3 | Pedido sem código | ✅ |
| 4 | Marketplace + bolão + chargeback | ✅ |
| 5 | Anti-ativação (10 casos) | ✅ |
| 6 | `numeric` + centavos inteiros | ✅ |
| 7 | `numeric` + `/100` em JS | ✅ |
| 8 | Núcleo correto + overlay pendente | ⚠️ parcial (ver caso 8) |
| 9 | `BLOCK` + overlay pendente | ✅ |
| 10 | Módulo ausente | ✅ |

Nove aprovados, um parcial e transparente. As quatro fronteiras que permanecem em aberto por
decisão de projeto estão em **Known limitations**, no README.
