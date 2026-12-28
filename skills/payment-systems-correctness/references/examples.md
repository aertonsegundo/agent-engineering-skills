# Cenários

Catálogo de falhas que o gate roda. Cada um: **o que fazer acontecer → o que é correto → o que
indica bug**. Use como roteiro de verificação e como teste automatizado — cenário sem teste é
`NEEDS EVIDENCE`, não `PASS`.

---

## 1. Webhook duplicado no depósito

**Cenário:** usuário deposita R$ 100. O provedor entrega o mesmo `event_id` duas vezes (retry por
timeout do seu 200).

**Correto:** saldo final R$ 100. O segundo evento é absorvido pela constraint
`unique(provider, event_id)` — `ON CONFLICT DO NOTHING` retorna 0 linhas e o processamento para
antes de qualquer lançamento. Resposta 200 nas duas vezes.

**Bug:** R$ 200. Também é bug: 500 na segunda entrega (o provedor vai reenviar mais), ou
`if not exists(...)` sem constraint (as duas entregas passam pelo `if` em paralelo).

**Variante obrigatória:** dois eventos com **ids diferentes** para o mesmo `charge`. A âncora do
efeito financeiro tem que ser o objeto (`charge_id` + tipo), não só o `event_id`.

---

## 2. Dois saques simultâneos

**Cenário:** saldo R$ 100, duas requisições de saque de R$ 80 disparadas no mesmo instante.

**Correto:** uma paga, a outra falha com saldo insuficiente. Saldo final R$ 20. O mecanismo tem que
ser apontável: `FOR UPDATE`, `UPDATE ... WHERE balance >= :v` com verificação de linhas afetadas,
ou serialização por conta — mais `CHECK (balance_cents >= 0)` como rede.

**Bug:** as duas pagam (saldo −60, ou 20 com R$ 160 pagos). Sinal no código: `SELECT` do saldo,
`if` em memória, `UPDATE` depois.

**Como provar:** teste com requisições realmente paralelas. Teste sequencial não reproduz e dá
falsa confiança.

---

## 3. Frontend manda saque de R$ 5.000 com saldo de R$ 50

**Cenário:** payload adulterado: `{ amount: 500000, balance: 500000, user_id: <outro> }`.

**Correto:** servidor ignora `balance` e `user_id` do corpo; identifica o usuário pela sessão; lê o
saldo do banco dentro da transação; rejeita por saldo insuficiente. Destino do saque vem de conta
cadastrada e verificada, não do payload.

**Bug:** qualquer comparação usando valor do corpo; `user_id` do corpo; chave Pix arbitrária aceita
na requisição. Cada um é `BLOCK` sozinho.

---

## 4. Provedor aprovou, servidor caiu antes de gravar

**Cenário:** `POST /charges` retorna 200 no provedor; o processo morre antes do commit local.

**Correto:** a conciliação (caso A: só no provedor) encontra o pagamento e aplica o efeito com o
**mesmo** `operation_id` que o fluxo normal usaria — o crédito acontece uma vez, tenha o webhook
chegado ou não. Retry do cliente com a mesma idempotency key devolve o resultado original em vez
de cobrar de novo.

**Bug:** só o webhook resolve (se ele se perder, o usuário pagou e não recebeu); ou o retry cria
uma segunda cobrança; ou a correção é manual, no SQL, sem trilha.

**Variante:** timeout na chamada. Estado é **desconhecido** — consultar o provedor pelo id, nunca
assumir falha.

---

## 5. Chargeback depois do saque

**Cenário:** depósito de R$ 500 no cartão → usuário saca → 40 dias depois, chargeback.

**Correto:** existe regra explícita, no código. Aceitáveis: retenção de saque para origem
reversível, limite por janela, ou saque só do que veio de método irreversível. Quando o chargeback
chega: lançamento de débito + contrapartida; se o saldo fica devedor, vira **dívida modelada**
(conta própria, limite, bloqueio de novos saques, trilha), e o depósito original permanece intacto.
O sistema sabe dizer, a qualquer momento, sua exposição a valores reversíveis.

**Bug:** `available` negativo silencioso; apagar ou editar o depósito; descobrir a perda só pela
fatura do PSP; não ter número de exposição.

**Nota:** aceitar a perda é decisão de negócio legítima. Não detectá-la é falha de engenharia.

---

## 6. Refund altera a transação original

**Cenário:** `UPDATE transactions SET amount = 0, status = 'refunded' WHERE id = X`.

**Correto:** `BLOCK`, sem discussão (item 5). Refund é lançamento novo, de sinal oposto, com
`reverses_entry_id` apontando para o original e idempotência própria. O histórico precisa mostrar
que houve cobrança **e** estorno — os dois são verdade.

**Bug (mesma família):** `DELETE` de lançamento; "estorno" que zera coluna de saldo; refund parcial
sem constraint de que a soma não ultrapassa o original; dois cliques no painel gerando dois
estornos.

---

## 7. Marketplace: split entre plataforma e vendedor

**Cenário:** venda de R$ 100 → R$ 85 vendedor, R$ 12 plataforma, R$ 3 taxa do PSP.

**Correto:** contas separadas para vendedor, receita da plataforma e taxa; pernas do split somando
exatamente o total; valor do vendedor entra como `pending` e só vira `available` no ciclo de
liquidação; refund de venda dividida tem regra definida (quem devolve a taxa, o que acontece se o
vendedor já sacou); arredondamento com regra de resto testada (`sum(partes) == total`).

**Bug:** valor do vendedor creditado como disponível na hora da venda (saque antes de liquidar =
exposição direta); taxa subtraída implicitamente, sem lançamento (receita não auditável);
divisão em float; refund resolvido "no braço".

**Teste do centavo:** R$ 10,00 divididos em 3. Se `sum(partes) != 1000`, há dinheiro inventado ou
evaporado.

---

## 8. Aposta com saldo interno

**Cenário:** usuário com R$ 100 aposta R$ 30 num pote; a rodada liquida; depois ele tenta sacar.

**Correto:** a aposta move R$ 30 de `available` para `held` na **mesma transação** que registra a
aposta; saque só enxerga `available`; a liquidação é idempotente por id da rodada (reprocessar não
paga prêmio duas vezes); cancelamento devolve exatamente o reservado, por lançamento; o pote fecha:
soma das apostas = prêmios + taxa da casa.

**Bug:** apostar sem reservar (saldo continua disponível para saque = double spend por construção);
liquidação por job sem chave (reexecução paga de novo); `UPDATE` de status em vez de lançamentos;
saque considerando valor em jogo.

---

## Cenários complementares

Rode também quando o produto tiver o elemento correspondente:

- **transferência entre usuários:** duas pernas na mesma transação; A→B e B→A simultâneos não podem
  travar (deadlock) nem duplicar; auto-transferência bloqueada; idempotência por intenção.
- **reserva órfã:** operação que reserva e morre. Varredura com timeout devolve para `available`,
  mas só depois de confirmar com o provedor que nada saiu.
- **evento fora de ordem:** `refunded` chega antes de `succeeded`. Estado terminal não regride.
- **moeda:** operação em moedas diferentes na mesma conta, ou soma de valores sem checar `currency`.
- **payout falhado:** o PSP aceita, depois rejeita (conta inválida). O valor volta para `available`
  por lançamento, e o usuário é notificado — não fica em `held` para sempre.
- **replay antigo:** requisição assinada capturada e reenviada horas depois. Tolerância de timestamp
  rejeita.
- **retenção:** consegue reconstruir o extrato de um usuário de 12 meses atrás? Se a tabela é
  podada, a auditoria não existe.

---

## Esqueleto do relatório

Títulos e rótulos fixos em inglês; texto no idioma do usuário. Formato normativo: ver SKILL.md.

```
PAYMENT CORRECTNESS

Status: BLOCK
Secondary findings: NEEDS EVIDENCE (sem suíte de testes), PROVIDER OVERLAY REQUIRED (PSP por auditar)

Financial flows: depósito (cartão, via PSP) → saldo interno → aposta → saque Pix.
Ledger: ausente. Saldo é coluna `users.balance` incrementada. [PROVEN ISSUE — BLOCK 1, 4]
Idempotency: webhook sem unicidade; `if not exists` em memória. [PROVEN ISSUE — BLOCK 2, 9]
Reconciliation: inexistente (procurado: nenhum job, nenhuma leitura da API do PSP). [PROVEN ISSUE — BLOCK 6]
Concurrency: SELECT + if + UPDATE no saque; sem CHECK de não-negativo. [PROVEN ISSUE — BLOCK 7]
Withdrawals: `amount` e `balance` lidos do corpo da requisição. [PROVEN ISSUE — BLOCK 3]
Financial invariants: nenhuma verificável hoje — não há trilha para reconstruir saldo.
Critical risks:
  1. [PROVEN ISSUE] Dois saques paralelos de R$ 80 com saldo R$ 100 pagam os dois → perda direta.
  2. [PROVEN ISSUE] Webhook reenviado credita duas vezes → saldo inventado, sacável.
  3. [RISK TO CONFIRM] Driver pode devolver `numeric` como string, e a comparação vira
     lexicográfica ("9.00" >= "80"). Falta o módulo `./db` para confirmar.
Required changes before production:
  1. Ledger append-only; saldo derivado, na mesma transação.
  2. Unicidade (provider, event_id) + processamento idempotente do webhook.
  3. Saque: identidade da sessão, saldo do banco, UPDATE condicional + CHECK >= 0.
  4. Conciliação diária com fila de exceções.

RECOMMENDATIONS
- Outbox transacional para notificações derivadas do financeiro.
- Varredura de reserva órfã em `held`, liberando só após confirmar com o provedor.

FINANCIAL INVARIANTS
- SUM(ledger_entries por conta) = wallets.balance_cents  → job diário + teste
- available >= 0 sempre  → CHECK constraint
- um event_id → no máximo um conjunto de lançamentos  → unique index + teste de replay
- sum(partes do split) = total  → property test de arredondamento

FAILURE SCENARIOS EXAMINED
Não há suíte de testes no repositório; tudo abaixo é análise de código e schema.
- Webhook duplicado → esperado: crédito único → observado: credita duas vezes
  Test status: NOT TESTED
- Dois saques concorrentes → esperado: um falha → observado: ambos pagam
  Test status: NOT TESTED
- Crash pós-provedor → esperado: conciliação reaplica → observado: não há conciliação
  Test status: NOT TESTED
- Tipo devolvido pelo driver na comparação de saldo → esperado: inteiro em centavos →
  observado: não determinável (módulo `./db` não fornecido)
  Test status: NOT VERIFIABLE
```
