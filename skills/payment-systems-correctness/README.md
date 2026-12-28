# payment-systems-correctness

**Gate de correção financeira antes de produção.** Não é uma skill de integração com PSP — é a
camada que decide se o seu núcleo financeiro pode ir para produção, seja qual for o provedor.

*A pre-production correctness gate for money-moving systems. Provider-agnostic.*

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Claude Code](https://img.shields.io/badge/Claude%20Code-compat%C3%ADvel-blue)
![Codex](https://img.shields.io/badge/Codex-compat%C3%ADvel-blue)

---

## O problema

Bug comum quebra uma tela. Bug financeiro credita R$ 200 num depósito de R$ 100, paga dois saques
com um saldo só, ou apaga a prova de que a cobrança existiu. Quando alguém percebe, o dinheiro já
saiu — e não há histórico para reconstruir o que aconteceu.

O agravante é que esse código **parece certo**. `SELECT` do saldo, `if` comparando, `UPDATE`
subtraindo: lê bem, passa em review, passa nos testes sequenciais, e perde dinheiro na primeira vez
que duas requisições chegam juntas. Integrar Stripe ou Mercado Pago corretamente não protege disso:
o SDK não sabe que a sua coluna `balance` não tem trilha.

## A pergunta central

> ### Este sistema consegue movimentar dinheiro sem perder, duplicar, inventar ou permitir gastar o mesmo valor duas vezes?

Dinheiro não é um número numa tabela. Toda mutação financeira precisa ser rastreável, idempotente,
auditável, reconciliável e resistente a retry, replay, concorrência e crash.

A skill verifica dez blocos — ledger, saldos, idempotência, webhooks, concorrência, saques,
reconciliação, refund/chargeback, invariantes e crash recovery — com **checagens falsificáveis**:
o que procurar no código, e o que conta como prova em vez de promessa.

## Status

| Status | Significado |
|---|---|
| `BLOCK` | Existe falha concreta de correção financeira que impede produção. |
| `NEEDS EVIDENCE` | Nenhum `BLOCK` provado, mas faltam evidências essenciais para afirmar correção. |
| `PROVIDER OVERLAY REQUIRED` | O núcleo passou; falta a validação específica do PSP. |
| `PASS` | O núcleo comprovadamente satisfaz os critérios, e ou não há provedor externo, ou o overlay já foi executado e aprovado. |

**Precedência:** `BLOCK` > `NEEDS EVIDENCE` > `PROVIDER OVERLAY REQUIRED` > `PASS`.

A saída tem **um único Status principal**. Havendo `BLOCK`, o status é `BLOCK` mesmo que também
falte evidência e o provedor siga por auditar — os demais entram no corpo, sob `Secondary
findings:`. Como achado secundário, `PROVIDER OVERLAY REQUIRED` indica apenas pendência de
validação do provedor; não afirma que o núcleo passou.

Regra que sustenta tudo: **ausência de prova é `NEEDS EVIDENCE`, nunca `PASS`.**

## Qualificação de achados

Antes de classificar o sistema, a skill classifica cada achado. Essa distinção é o que impede
tanto o alarmismo quanto o carimbo fácil:

| Qualificação | Quando | Efeito |
|---|---|---|
| `PROVEN ISSUE` | há código, schema, config ou comportamento observável que **prova** o defeito | pode sustentar `BLOCK` |
| `RISK TO CONFIRM` | possibilidade tecnicamente plausível, mas falta uma peça do sistema para comprovar | **sozinho nunca vira `BLOCK`** |
| `NOT VERIFIABLE` | o material fornecido não permite determinar | nunca vira `BLOCK` |

Prova de ausência (o `grep` vazio, o schema sem a constraint) só vale **quando foi possível
inspecionar o lugar onde o mecanismo deveria estar**. Módulo chamado mas não entregue é
`RISK TO CONFIRM`, não `PROVEN ISSUE`.

## Bloqueio automático

Qualquer um destes para o deploy:

1. saldo por `UPDATE` acumulativo sem trilha de lançamentos;
2. webhook sem idempotência;
3. saque — ou qualquer operação financeira — confiando em valor, saldo, identidade ou destino vindos do frontend, ou exposta sem autenticação do ator;
4. saldo interno sem ledger;
5. refund que altera ou apaga o lançamento original;
6. ausência de reconciliação contra a fonte externa (em sistema de crédito fechado, a exigência vira a verificação periódica do saldo derivado contra o ledger);
7. double spend conhecido ou possível;
8. operação crítica sem transação/atomicidade;
9. retry capaz de duplicar valor;
10. ausência de auditoria (não dá para responder *quem moveu, quando, por quê, a partir de quê*);
11. representação monetária ambígua ou com perda de precisão no caminho, ou split cujo arredondamento não fecha com o total.

Mecanismo obrigatório **provadamente ineficaz** equivale a ausência: conciliação que nunca detecta
divergência é o mesmo que não ter conciliação.

## Os blocos verificados

### Ledger append-only

O teste que separa ledger de coluna `saldo`: *"o saldo do usuário X é R$ 137,42 por causa de quais
eventos?"*. Se a resposta vem de uma soma de lançamentos, há ledger; se é "porque a coluna diz
isso", é bloqueio. O ledger é a fonte da verdade e o saldo é **derivado** — a coluna pode existir
como cache, desde que seja reconstruível.

Append-only precisa ser **verificável**, não combinado: `GRANT INSERT, SELECT` sem `UPDATE`/
`DELETE`, ou trigger que rejeita. Correção acontece por lançamento compensatório com
`reverses_entry_id`, nunca por edição. Dupla entrada é obrigatória quando o dinheiro se move entre
partes — e transição entre estados da mesma conta (`pending → available`) também é dupla entrada.

### Idempotência

Executar N vezes tem que produzir o mesmo efeito financeiro que executar uma vez, e devolver a
mesma resposta. O único mecanismo que sobrevive a concorrência e a crash é uma **constraint de
unicidade no banco**:

```sql
INSERT INTO webhook_events (provider, event_id, payload, status)
VALUES (:p, :e, :body, 'received')
ON CONFLICT (provider, event_id) DO NOTHING
RETURNING id;   -- 0 linhas = já processado; a inserção decide quem ganha
```

Check-then-act (`if not exists: process()`) é race condition. Idempotência em cache volátil é
idempotência que expira. Ambos duplicam dinheiro sob carga.

### Webhooks

Seis testes: assinatura sobre o **corpo bruto**, timestamp com tolerância, replay, ordem fora de
sequência, duplicados com ids diferentes, eventos atrasados. E uma regra de arquitetura: **receber
≠ processar** — valide, grave cru, responda 200, processe em worker idempotente. Webhook também
nunca é o único caminho: se ele se perde, quem descobre é a reconciliação.

### Concorrência e double spend

Dois saques de R$ 80 com saldo de R$ 100. Ler, decidir na aplicação e escrever depois não protege —
`BEGIN/COMMIT` em volta não fecha a janela em `READ COMMITTED`. O mecanismo tem que ser apontável:

```sql
UPDATE wallets SET balance_cents = balance_cents - :v
 WHERE user_id = :id AND balance_cents >= :v;   -- 0 linhas = saldo insuficiente
ALTER TABLE wallets ADD CONSTRAINT saldo_nao_negativo CHECK (balance_cents >= 0);
```

A constraint vem **junto** com o lock ou o update condicional: ela transforma um caminho esquecido
em erro barulhento em vez de conta drenada.

### Saques

Autoridade é do servidor, sempre: identidade pela sessão, saldo relido do banco na transação,
destino só de conta cadastrada e verificada. Reserva atômica **antes** de chamar o provedor, e a
chamada fora da transação. E a regra que mais economiza dinheiro: **timeout não é falha**, é
desconhecido — devolver o saldo reservado depois de um timeout faz o dinheiro sair no provedor
*e* voltar para o usuário.

### pending / available / held

Uma coluna só não modela dinheiro que ainda não é do usuário. `pending` (entrou, pode não
confirmar), `available` (pode ser gasto ou sacado), `held` (reservado para operação em curso),
`withdrawn`, `refunded`. Cada transição é lançamento, não `UPDATE` de status. Se o produto tem
saque, `pending` e `available` **têm** que ser distintos — senão o usuário saca o que o provedor
ainda pode não liquidar, e a perda é da plataforma.

### Reconciliação

É o único mecanismo que detecta que todo o resto falhou, e por isso a ausência dela é bloqueio.
Três pontas: ledger interno × provedor × extrato/payout. Quatro tipos de divergência (só no
provedor, só no ledger, valor diferente, estado diferente), cada um com tratamento distinto — e
apenas o primeiro pode ser auto-resolvido. Divergência vira **registro com dono, prazo e estado**,
não número num dashboard.

### Refunds e chargebacks

Refund é lançamento compensatório com `reverses_entry_id` — nunca `UPDATE` no original. O
histórico precisa mostrar que houve cobrança **e** estorno: os dois são verdade.

Para chargeback depois do saque, a skill não exige uma política específica; exige que **exista uma,
explícita e modelada**: exposição calculável (quanto do saldo veio de método reversível e ainda
está na janela de disputa), regra de liberação no código, e dívida explícita com limite e trilha em
vez de `available` negativo silencioso. Aceitar a perda é decisão de negócio legítima; **não
detectá-la** é falha de engenharia.

### Crash recovery

Para cada ponto entre "chamei o provedor", "gravei local", "publiquei evento" e "atualizei saldo",
o sistema precisa saber responder: **repetir, reconciliar, compensar ou parar.** Outbox
transacional é o que torna isso possível — fila não dá atomicidade: "gravei no banco mas não
publiquei" continua existindo com fila.

## Invariantes financeiras principais

Cada uma precisa virar query ou teste, não comentário:

- **conservação** — dinheiro só nasce e morre em conta de fronteira; qualquer outro nascimento é bug;
- **toda operação fecha em zero** — `SUM` assinado por `operation_id` = 0;
- **saldo derivado bate** — `SUM(lançamentos)` por conta = colunas da carteira;
- **sem negativo silencioso** — `available < 0` só por regra de dívida explícita, nomeada e limitada;
- **um efeito por evento** — mesmo `event_id` processado N vezes → um único conjunto de lançamentos;
- **uma intenção, uma operação** — mesma chave de idempotência → um `operation_id` e a mesma resposta;
- **imutabilidade** — nenhuma linha do ledger muda após criada;
- **todo lançamento tem causa** — `ref_type`/`ref_id` presentes; ajuste manual tem ator humano;
- **reserva antes da saída** — nenhum saque sai sem valor reservado atomicamente antes;
- **sem `available` prematuro** — nada vira sacável antes do evento de liquidação;
- **o split fecha** — `sum(partes) == total`, com regra de resto definida e testada.

## Quando ativar

Sempre que existir estado financeiro próprio: saldo interno, carteira, créditos, cashback
resgatável, marketplace, split de pagamento, apostas/potes, depósito, saque, payout, refund,
chargeback, settlement, liquidação assíncrona, transferência entre usuários, ledger, conciliação ou
webhook financeiro.

O rigor sobe quando o dinheiro parado é de terceiro ou o saque é irreversível (carteira com saque,
marketplace, apostas, cashback resgatável, PSP/subadquirente): nesses casos `NEEDS EVIDENCE` é o
default, não `PASS`.

## Quando NÃO ativar

Checkout que redireciona para o provedor e **não guarda estado financeiro próprio**; tela de preço;
formulário e validação de dados de cartão; fatura sem movimento de dinheiro; relatório contábil.

O gatilho não é "o assunto é pagamento" — é **existir dinheiro guardado, crédito acumulado,
dinheiro de terceiro em trânsito ou dinheiro saindo**. Na dúvida, com o provedor como única fonte
da verdade e nada financeiro persistido do seu lado, o gate não abre.

## Relação com skills de provedor

| Camada | Skill | Responde |
|---|---|---|
| núcleo financeiro | **payment-systems-correctness** (esta) | o sistema perde, duplica ou inventa dinheiro? |
| Stripe | `stripe-best-practices` | `PaymentIntent`, `Connect`, webhooks e SDK usados certo? |
| Mercado Pago | `mp-integrate` | preferências, `x-idempotency-key`, IPN/webhook corretos? |

**As overlays não são dependências.** Esta skill funciona por inteiro sem nenhuma delas instalada —
nesse caso ela lista o que precisa ser auditado na integração (formato e algoritmo da assinatura,
qual timestamp é comparado, chave de idempotência aceita pelo provedor, semântica de cada evento,
modelo de split/payout, comportamento sob retry e timeout) e segue. A ausência do overlay nunca é
tratada como erro.

`PASS` no overlay **não** compensa `BLOCK` aqui: SDK correto sobre ledger errado continua perdendo
dinheiro.

## Formato de saída

Títulos e rótulos fixos em inglês; o texto de cada seção segue o idioma do usuário.

```
PAYMENT CORRECTNESS

Status: BLOCK | NEEDS EVIDENCE | PROVIDER OVERLAY REQUIRED | PASS
Secondary findings: (só quando houver)

Financial flows:     Ledger:          Idempotency:
Reconciliation:      Concurrency:     Withdrawals:
Financial invariants:
Critical risks:
Required changes before production:
Provider overlay:

RECOMMENDATIONS
FINANCIAL INVARIANTS
FAILURE SCENARIOS EXAMINED
```

A seção final chama-se **examined**, não *tested*: o cenário pode ter sido identificado por análise
estática. Cada linha carrega `Test status: TESTED | NOT TESTED | NOT VERIFIABLE`, e **`TESTED`
nunca é inferido da leitura do código** — ele afirma que o teste existe, não que ele passa.

## Known limitations

A skill foi construída para **não inventar evidência**. Esse compromisso deixa quatro fronteiras
deliberadamente em aberto, resolvidas pelo julgamento de quem avalia e não por regra:

1. **Fronteira núcleo × overlay na assinatura de webhook.** "Existe verificação de assinatura" é
   mecanismo de núcleo; "o formato e o algoritmo estão corretos para este PSP" é overlay. Um
   cenário em que a verificação existe mas não foi auditada encaixa nas duas leituras.
2. **`RISK TO CONFIRM` × `NOT VERIFIABLE` com material incompleto.** A separação é operacional —
   "falta esta peça, e sei qual" versus "não é possível determinar". Quando nem a lista de peças
   faltantes é conhecível, a fronteira fica a critério do avaliador.
3. **Recorte parcial de schema/configuração.** Um `schema.sql` entregue isoladamente conta como "o
   schema inteiro" (e então a constraint ausente é `PROVEN ISSUE`) ou como recorte (e então é
   `RISK TO CONFIRM`)? A regra exige ter inspecionado o lugar onde o mecanismo deveria estar, mas
   não define o que é "o lugar" quando o repositório vem pela metade.
4. **`NEEDS EVIDENCE` em avaliações com recorte parcial.** Todo material parcial gera algum
   `NOT VERIFIABLE`, então o achado secundário tende a aparecer quase sempre. A skill manda
   registrá-lo apenas quando a lacuna **muda** o que se pode afirmar — mas esse juízo é do
   avaliador.

Em todas elas a skill erra para o lado conservador: prefere dizer "não verificável" a afirmar
cobertura que não viu. Um `BLOCK` sempre exige evidência concreta ou ausência comprovada.

## Instalação

### Claude Code — global

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/aertonsegundo/payment-systems-correctness.git ~/.claude/skills/payment-systems-correctness
```

### Claude Code — por projeto

```bash
mkdir -p .claude/skills
git clone https://github.com/aertonsegundo/payment-systems-correctness.git .claude/skills/payment-systems-correctness
```

### Codex

```bash
mkdir -p ~/.codex/skills
git clone https://github.com/aertonsegundo/payment-systems-correctness.git ~/.codex/skills/payment-systems-correctness
```

### Manual (ZIP)

Baixe em **Code → Download ZIP**, descompacte, renomeie a pasta de
`payment-systems-correctness-main` para `payment-systems-correctness` (**o nome da pasta é o nome
do comando**) e mova para um dos diretórios acima. Reinicie a sessão do agente.

Invocação: automática pela descrição, ou `/payment-systems-correctness`.

## Estrutura

```
payment-systems-correctness/
├── SKILL.md                                # o gate: fluxo, bloqueios, status, formato de saída
├── references/
│   ├── ledger-and-balances.md              # append-only, dupla entrada, estados, centavos
│   ├── idempotency-and-webhooks.md         # chaves, constraints, assinatura, replay, ordem
│   ├── reconciliation-and-settlement.md    # 3 pontas, fila de exceções, split, liquidação
│   ├── withdrawals-and-risk.md             # autoridade do servidor, double spend, chargeback, crash
│   └── examples.md                         # cenários de falha resolvidos
├── tests/
│   └── regression-cases.md                 # casos executados, com resultados e ressalvas
├── README.md
└── LICENSE
```

O `SKILL.md` carrega o que é normativo — incluindo o conjunto mínimo de cenários de falha, que não
exige abrir `references/`. O detalhe técnico fica nas referências, carregadas sob demanda
(*progressive disclosure*).

## Compatibilidade

Frontmatter apenas com campos do spec portátil (`name`, `description`, `license`, `compatibility`,
`metadata`): funciona em **Claude Code**, **Codex** e qualquer agente que leia `SKILL.md`. Sem
dependências, sem scripts.

## Contribuindo

Os PRs mais valiosos são casos em que o gate **errou**: deixou passar um jeito de perder dinheiro,
ou bloqueou código correto. Abra uma issue com o trecho de código e o veredito que saiu.

## Aviso

Esta skill reduz risco de engenharia. Ela não certifica sistema nenhum, não substitui auditoria, e
não dá aconselhamento jurídico, regulatório ou contábil-fiscal — quando algo depende de licença,
KYC/AML, custódia de terceiro ou tributação, ela aponta o requisito técnico que isso impõe e
devolve a decisão a quem responde pela área.

## Licença

[MIT](LICENSE)
