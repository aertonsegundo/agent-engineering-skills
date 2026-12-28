---
name: payment-systems-correctness
description: Gate de correção financeira antes de produção — verifica se o sistema movimenta dinheiro sem perder, duplicar, inventar ou deixar gastar o mesmo valor duas vezes. Use quando houver saldo interno, carteira, créditos, cashback, marketplace, split de pagamento, apostas/potes, depósito, saque, payout, refund, chargeback, settlement, liquidação assíncrona, transferência entre usuários, ledger, conciliação financeira ou webhook de pagamento. Cobre ledger append-only, dupla entrada, estados de saldo, idempotência, replay e ordem de webhook, concorrência e double spend, autoridade do servidor no saque, reconciliação e invariantes testáveis. Independente de provedor — Stripe, Mercado Pago, Asaas, Pagar.me e afins entram como overlay, não substituem este gate. Not for: checkout redirect with no stored balance, pricing or UI work, invoices with no money movement, accounting reports.
license: MIT
compatibility: Nenhuma dependência. Funciona em qualquer agente que leia SKILL.md (Claude Code, Codex e compatíveis).
metadata:
  version: "1.0.0"
  domain: payments
  role: gate
  output-format: correctness-report
---

# Payment Systems Correctness

Gate de engenharia financeira. Uma pergunta:

> **Este sistema consegue movimentar dinheiro sem perder, duplicar, inventar ou permitir gastar o
> mesmo valor duas vezes?**

Dinheiro não é um número numa tabela: toda mutação financeira precisa ser rastreável, idempotente,
auditável, reconciliável e resistente a retry, replay, concorrência e crash. Você não aprova
arquitetura nem escolhe provedor aqui — responde se o núcleo está correto e, se não estiver, o que
exatamente bloqueia produção.

## Quando não abrir o gate

Checkout que redireciona para o provedor e **não guarda estado financeiro próprio** (sem saldo,
sem ledger, sem payout, sem conciliação); tela de preço; formulário e validação de dados de cartão;
fatura sem movimento de dinheiro; relatório contábil. Abra assim que aparecer **saldo guardado, crédito acumulado (mesmo que só gastável dentro do
produto, sem saque), dinheiro de terceiro em trânsito ou dinheiro saindo** — aí existe estado
financeiro, mesmo sem carteira declarada. Na dúvida, com o provedor como única fonte da verdade e
nada financeiro persistido do seu lado, não abra.

## Fluxo

### 1. Mapeie os fluxos de dinheiro
Para cada um: **quem paga → por onde entra → onde fica → quem pode tirar → quando vira
irreversível**. Um fluxo não mapeado é um fluxo não auditado; se o código não deixa isso claro,
já é `NEEDS EVIDENCE`.

### 2. Verifique os 10 blocos
Ledger · Saldos · Idempotência · Webhooks · Concorrência · Saques · Reconciliação ·
Refund/chargeback · Invariantes · Crash recovery.
Checagens falsificáveis de cada bloco, com o que procurar no código:
`references/ledger-and-balances.md` · `references/idempotency-and-webhooks.md` ·
`references/reconciliation-and-settlement.md` · `references/withdrawals-and-risk.md`.

### 3. Rode os cenários de falha
Não pergunte "tem idempotência?" — pergunte "o que acontece se este webhook chegar duas vezes?".

**Conjunto mínimo obrigatório** — considere cada um sempre que o elemento existir no produto:

1. webhook duplicado / replay;
2. operação concorrente / double spend;
3. crash após efeito externo e antes da persistência;
4. timeout de provedor com resultado desconhecido;
5. refund repetido;
6. evento perdido;
7. eventos fora de ordem;
8. chargeback após saldo já utilizado ou sacado.

Acrescente, quando o produto tiver o elemento: payload de saque forjado (valor, saldo, identidade,
destino) · assinatura de webhook inválida · split que não fecha no centavo · settlement de pote
reprocessado · reserva órfã em `held`.

Estes requisitos são normativos e vivem aqui; `references/examples.md` é complementar (cenário
comentado e variantes) e não precisa ser aberto para saber o que é exigido.

### 4. Qualifique cada achado
Antes de classificar o sistema, classifique o que você encontrou:

- `PROVEN ISSUE` — há código, schema, configuração ou comportamento observável que **prova** o
  defeito. Cite o arquivo/linha/constraint.
- `RISK TO CONFIRM` — possibilidade tecnicamente plausível, mas falta uma peça do sistema para
  comprovar. Diga **qual peça** falta.
- `NOT VERIFIABLE` — o material não permite determinar; inclui o teste que existe mas cuja
  semântica você não consegue verificar (depende de helper ou fixture ausente).

`RISK TO CONFIRM` **sozinho nunca vira `BLOCK`**. Um `BLOCK` precisa de evidência concreta do
defeito, ou da ausência comprovada de um mecanismo obrigatório: o schema sem a constraint, o
`grep` sem resultado, a tabela que não existe.

**Prova de ausência só vale quando você pôde inspecionar o lugar onde o mecanismo deveria estar.**
Módulo chamado mas não entregue, arquivo fora do recorte, repositório parcial → `RISK TO CONFIRM`
ou `NOT VERIFIABLE`, nunca `PROVEN ISSUE`. Diga qual peça falta.

**Mecanismo obrigatório provadamente ineficaz equivale a ausência.** Conciliação que nunca detecta
divergência, constraint que não cobre o caminho real, idempotência ancorada na chave errada: se
você prova que não funciona, é `PROVEN ISSUE` do item correspondente da lista de bloqueio. Mas se a
ineficácia depende do contrato de uma peça não entregue, a regra anterior vence: `RISK TO CONFIRM`.

### 5. Classifique o sistema — um único Status

| Status | Quando |
|---|---|
| `BLOCK` | existe falha concreta de correção financeira que impede produção |
| `NEEDS EVIDENCE` | nenhum `BLOCK` provado, mas faltam evidências essenciais para afirmar correção |
| `PROVIDER OVERLAY REQUIRED` | núcleo passou; falta a validação específica do PSP/provedor |
| `PASS` | o núcleo comprovadamente satisfaz os critérios avaliados, e (a) não há provedor externo, ou (b) o overlay do provedor já foi executado e aprovado |

**Precedência:** `BLOCK` > `NEEDS EVIDENCE` > `PROVIDER OVERLAY REQUIRED` > `PASS`.

Havendo `BLOCK`, o Status principal é `BLOCK` mesmo que também falte evidência e o provedor siga
por auditar — os demais entram no corpo, sob `Secondary findings:`. Nunca devolva dois status
principais. Como achado secundário, `PROVIDER OVERLAY REQUIRED` significa apenas *pendência de
validação do provedor*; não afirma que o núcleo passou. Só registre `NEEDS EVIDENCE` como
secundário quando a lacuna **muda** o que se pode afirmar; recorte parcial cujas peças ausentes não
afetam o veredito não precisa virar achado. Ausência de prova é `NEEDS EVIDENCE`, nunca `PASS`; um único item da lista abaixo é
`BLOCK`, mesmo que todo o resto esteja impecável.

### 6. Emita a saída no formato adiante. Sem teoria, sem tutorial.

## Bloqueio automático

Qualquer um destes **bloqueia produção**:

1. saldo calculado por `UPDATE` acumulativo sem trilha de lançamentos;
2. webhook sem idempotência;
3. saque — ou qualquer operação financeira — confiando em valor, saldo, identidade ou destino
   vindos do frontend, ou exposta sem autenticação do ator;
4. saldo interno sem ledger;
5. refund que altera ou apaga o lançamento original;
6. ausência de reconciliação contra a fonte externa (provedor, banco, extrato). Em sistema de
   crédito fechado, sem nenhuma fonte externa, o que se exige no lugar é a verificação periódica
   do saldo derivado contra o ledger;
7. double spend conhecido ou possível;
8. operação crítica sem transação/atomicidade;
9. retry capaz de duplicar valor;
10. ausência de auditoria (não dá para responder *quem moveu, quando, por quê, a partir de quê*);
11. representação monetária ambígua ou com perda de precisão no caminho (regra abaixo), ou split
    cujo arredondamento não fecha com o total.

O item 11 não estava na lista clássica, mas produz o mesmo dano: valor inventado ou evaporado.

**Regra monetária.** O sistema precisa ter uma representação **inequívoca de ponta a ponta**.
Padrão preferido para moedas de duas casas: inteiro em unidade menor (`amount_cents`). Percorra o
caminho inteiro e diga **em que ponto exato** a precisão ou a unidade se perde:

> payload do provedor → parser → DTO → lógica de aplicação → banco → eventos → API → ledger →
> reconciliação

- `numeric`/`decimal` no Postgres é **decimal exato** — nunca o classifique como float;
- mas `numeric` no banco com `valor / 100` em `number` de JavaScript (ou qualquer aritmética em
  ponto flutuante, ou unidade implícita atravessando a fronteira) **não** satisfaz a garantia;
- o achado precisa nomear o ponto: *"`evt.amount / 100` na linha X converte centavos para reais em
  ponto flutuante antes de gravar"*. Nunca escreva "numeric é float".

## Como decidir

**Prova, não intenção.** Aceite como evidência: constraint no banco, teste que falha sem a
proteção, transação visível no código, log de auditoria com o campo, conciliação rodando. Não
aceite: "o ORM cuida disso", "a gente sempre manda idempotency key", "nunca deu problema",
"o provedor garante", comentário no código, documentação sem o código.

**Prova por mecanismo.** Nunca aceite nem escreva "há proteção contra concorrência", "o webhook é
seguro", "o saldo é transacional". Todo item verificado aponta um mecanismo localizável: constraint
`UNIQUE` · fronteira de transação · `SELECT ... FOR UPDATE` · `UPDATE` condicional com checagem de
linhas afetadas · chave de idempotência persistida · verificação de assinatura · lançamento no
ledger · job de conciliação · máquina de estados · constraint `CHECK`. Mecanismo não localizável =
ausência de evidência (`NEEDS EVIDENCE` ou `NOT VERIFIABLE`), nunca "parece ok". Em concorrência é
literal: "tem transação" não basta — `READ COMMITTED` com leitura-depois-escrita perde dinheiro
dentro de `BEGIN/COMMIT`.

**Severidade por dano, não por elegância.** Ordene por: dinheiro perdido/duplicado > double spend
> dado financeiro não auditável > divergência não detectada > operação manual frágil. Não gaste
linha com estilo de código.

**Correção × provedor.** "Precisa de idempotência" é correção; "use `PaymentIntent` em vez de
`Charge`" é overlay. Não misture, e não vire tutorial de SDK.

**Fora de escopo:** aconselhamento jurídico, regulatório ou contábil-fiscal. Quando algo depende de
licença, KYC/AML, custódia de terceiro ou tributação, aponte o requisito de **engenharia** que isso
impõe (trilha, retenção, segregação, limite) e devolva a decisão a quem responde pela área, sem
opinar sobre a norma.

## Rigor por tipo de sistema

Suba o rigor quando o dinheiro parado é de terceiro ou o saque é irreversível:
carteira com saque · marketplace/split · apostas, potes e saldo de jogo · cashback resgatável ·
PSP/subadquirente. Nesses casos, reserva de saldo, settlement (quando o produto tiver essa etapa) e saque exigem
prova explícita — isto é, **mecanismo localizado e citado**; teste executado reforça, mas a
ausência de suíte não rebaixa o Status por si só. `NEEDS EVIDENCE` é o default, não `PASS`. Detalhe em `references/withdrawals-and-risk.md`.

## Formato de saída

Os **títulos e rótulos são fixos, em inglês**; o texto dentro de cada seção segue o idioma do
usuário.

```
PAYMENT CORRECTNESS

Status: BLOCK | NEEDS EVIDENCE | PROVIDER OVERLAY REQUIRED | PASS
Secondary findings: (só quando houver; ex.: NEEDS EVIDENCE, PROVIDER OVERLAY REQUIRED)

Financial flows:
Ledger:
Idempotency:
Reconciliation:
Concurrency:
Withdrawals:
Financial invariants:
Critical risks:
Required changes before production:
Provider overlay: (o que falta auditar na integração; "n/a" se não há provedor externo)

RECOMMENDATIONS

FINANCIAL INVARIANTS

FAILURE SCENARIOS EXAMINED
```

**Campos de `Financial flows:` a `Financial invariants:`** — 1 a 3 linhas cada: o veredito mais o
**mecanismo localizado** (arquivo/linha/constraint) ou a ausência dele. Nunca adjetivo solto.

**`Critical risks`** — cada item traz o cenário concreto que perde dinheiro (entrada → passo →
resultado errado), não o nome do problema, e a qualificação do achado: `PROVEN ISSUE`,
`RISK TO CONFIRM` ou `NOT VERIFIABLE`.

**`Required changes before production`** — o que bloqueia produção, ordenado por dano. Invariante
obrigatória violada sem dano monetário direto entra aqui também, no fim, marcada `[invariante]`:
é obrigatória mesmo não sendo bloqueio, e por isso não pode cair em `RECOMMENDATIONS`. Se o item
cai na lista de bloqueio automático, ele é bloqueio numerado — não use `[invariante]` para
rebaixá-lo.

**`Provider overlay:`** — a checklist do provedor mora aqui, nunca em `RECOMMENDATIONS` (ela não
é opcional) nem misturada aos bloqueios do núcleo.

**`RECOMMENDATIONS`** — somente melhorias que (a) não são necessárias para resolver o `BLOCK`,
(b) não fazem parte das invariantes obrigatórias e (c) agregam robustez, operação ou manutenção.
Nunca misture recomendação opcional com bloqueio de produção.

**`FINANCIAL INVARIANTS`** — cada invariante com **como verificar** (a query, a constraint, o teste).

**`FAILURE SCENARIOS EXAMINED`** — o nome é *examined*, não *tested*: o cenário pode ter sido
identificado por análise estática. Uma linha por cenário:

```
- <cenário> → esperado: <comportamento> → observado: <comportamento ou "não determinável">
  Test status: TESTED | NOT TESTED | NOT VERIFIABLE
```

- `TESTED` — existe teste automatizado que exercita o cenário e você o viu. **Nunca infira
  `TESTED` a partir da leitura do código**, por mais correto que o código pareça. `TESTED` afirma
  que o teste existe, não que ele passa — se um teste contradiz o código entregue, isso é achado
  próprio em `Critical risks`, não um detalhe da linha;
- **corte quando faltam fixtures:** teste que chama a função de produção entregue e cuja asserção
  é legível → `TESTED`; teste composto só de wrappers/fixtures não entregues → `NOT VERIFIABLE`;
- `NOT TESTED` — analisado no código/schema, sem teste que o cubra;
- `NOT VERIFIABLE` — o material fornecido não permite determinar.

Cenário cujo elemento não existe no produto sai da lista (não o marque `NOT VERIFIABLE`); registre
em uma linha quais foram considerados inaplicáveis. Quando não há suíte de testes no material, diga
isso em uma linha no topo da seção.

## Overlays de provedor

Este gate é **independente de provedor**. Ele valida o núcleo; a integração específica é overlay,
e nenhuma substitui a outra:

| Camada | Skill | Responde |
|---|---|---|
| núcleo financeiro | **payment-systems-correctness** (esta) | o sistema perde, duplica ou inventa dinheiro? |
| Stripe | `stripe-best-practices` | `PaymentIntent`, `Connect`, webhooks e SDK usados certo? |
| Mercado Pago | `mp-integrate` | preferências, `x-idempotency-key`, IPN/webhook do MP certos? |

Os overlays são **complementares, nunca dependências**: esta skill funciona por inteiro sem
nenhum deles instalado.

- núcleo passou **e** existe PSP específico → Status `PROVIDER OVERLAY REQUIRED`, seguido de
  *"execute a validação específica do provedor, se houver skill ou documentação disponível"*;
- skill de overlay instalada → encaminhe para ela;
- não instalada → **não é erro desta skill**. Liste o que precisa ser revisado (formato e algoritmo
  da assinatura, qual timestamp é comparado, chave de idempotência aceita pelo provedor, semântica
  de cada evento, modelo de split/payout, comportamento sob retry e timeout) e siga.

`PASS` no overlay **não** compensa `BLOCK` aqui: SDK correto sobre ledger errado continua perdendo
dinheiro.
