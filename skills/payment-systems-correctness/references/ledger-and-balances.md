# Ledger e saldos

## O teste que separa ledger de "coluna saldo"

Faça esta pergunta ao sistema: **"o saldo do usuário X é R$ 137,42 por causa de quais eventos?"**

- Se a resposta vem de uma soma de lançamentos → há ledger.
- Se a resposta é "porque a coluna diz isso" → **BLOCK** (item 1 e 4 da lista de bloqueio).

Um ledger é a fonte da verdade; o saldo é **derivado**. A coluna `balance` pode existir como cache
materializado, mas precisa ser reconstruível: `SELECT SUM(amount) FROM entries WHERE account = X`
tem que bater com ela. Se não dá para reconstruir, não é cache — é a verdade sem trilha.

## O que procurar no código

**Sinal de BLOCK — mutação acumulativa sem trilha:**
```sql
UPDATE wallets SET balance = balance + :valor WHERE user_id = :id;   -- e nada mais
```
```python
user.balance += amount; user.save()      # ORM, mesmo defeito
```
Não há como responder "de onde veio", "quem autorizou", "isso foi aplicado uma ou duas vezes".

**Forma correta — lançamento primeiro, saldo derivado, na mesma transação:**
```sql
BEGIN;
INSERT INTO ledger_entries (id, account_id, amount_cents, direction, currency,
                            operation_id, kind, ref_type, ref_id, created_at)
VALUES (...);                                  -- append-only, nunca UPDATE/DELETE
UPDATE wallets SET balance_cents = balance_cents + :valor  -- cache, reconstruível
 WHERE user_id = :id;
COMMIT;
```
Se o `INSERT` e o `UPDATE` não estão na mesma transação, é **BLOCK** (item 8): o crash entre os
dois deixa saldo e história divergentes para sempre.

## Append-only de verdade

Verificável, não prometido:

- não existe `UPDATE` nem `DELETE` em `ledger_entries` no código — procure e mostre o resultado;
- a permissão do usuário do app no banco não inclui `UPDATE`/`DELETE` nessa tabela (o jeito mais
  forte: `GRANT INSERT, SELECT` apenas), ou existe trigger/rule que rejeita;
- correção de erro acontece por **lançamento compensatório** com `reverses_entry_id` apontando
  para o original, não por edição.

Se a única garantia é "a gente combinou de não fazer UPDATE", isso é `NEEDS EVIDENCE`.

## Dupla entrada — quando é obrigatória

Obrigatória quando o dinheiro **se move entre partes**: usuário ↔ plataforma, comprador ↔ vendedor,
saldo ↔ payout, pote ↔ ganhador, taxa ↔ receita. Cada movimento produz no mínimo duas linhas que
somam zero:

```
depósito de R$ 100:  [+10000 conta_usuario]  [-10000 conta_entrada_psp]
split de R$ 100:     [-10000 conta_comprador] [+8500 conta_vendedor] [+1500 conta_taxa]
```

Contas de sistema também são contas: `psp_entrada`, `taxas`, `arredondamento`, `chargeback`,
`conta_prejuizo`. Sem elas o dinheiro "some" na fronteira do sistema e a soma nunca fecha.

**Transição entre estados da mesma conta também é dupla entrada.** `pending → available`,
`available → held`, `held → saída` movem dinheiro entre contas de estado (`acc:X:pending`,
`acc:X:available`, `acc:X:held`) e geram duas pernas que somam zero. Perna única numa transição
quebra as duas invariantes centrais: a operação deixa de fechar em zero e o saldo deixa de ser
reconstruível a partir do ledger.

Entrada simples é aceitável só quando o saldo é **crédito interno sem lastro** (pontos não
resgatáveis, crédito promocional que não vira dinheiro nem saque). Se o crédito pode virar
dinheiro ou abater fatura, trate como dinheiro.

## Anatomia mínima do lançamento

Sem estes campos, auditoria não existe (item 10 da lista de bloqueio):

| Campo | Por quê |
|---|---|
| `id` | identidade do lançamento |
| `account_id` + `direction` (débito/crédito) | origem e destino |
| `amount_cents` **inteiro** + `currency` | valor exato, moeda explícita |
| `operation_id` | agrupa as pernas do mesmo movimento; é o alvo da idempotência |
| `kind` | depósito, saque, taxa, refund, chargeback, ajuste, reserva |
| `ref_type` + `ref_id` | o fato externo que causou (id do PSP, do pedido, da aposta) |
| `reverses_entry_id` | preenchido só em compensação |
| `created_at` (do servidor) | ordem e retenção |
| `actor` | quem/o quê originou: usuário, webhook, job, operador |

## Dinheiro nunca em float

```python
amount = 0.1 + 0.2        # 0.30000000000000004  → BLOCK
```
Use inteiro em centavos (menor unidade da moeda) ou decimal exato de ponta a ponta: banco, API,
serialização JSON, cálculo de taxa. Procure `float`, `double`, `real`, `number` em coluna ou DTO
de valor — cada ocorrência é um lugar onde centavo nasce ou evapora.

**Arredondamento de split** é o caso que mais cria dinheiro do nada: R$ 10,00 divididos em três
partes de 3,33 perdem 1 centavo. A regra precisa ser explícita e testada — resto para uma parte
definida (plataforma, maior parte, primeira parte) ou conta `arredondamento` — e o teste é
`sum(partes) == total`, sempre.

## Estados de saldo

Uma coluna só não modela dinheiro que ainda não é do usuário. Separe o que existir no produto:

| Estado | Significa | Erro clássico |
|---|---|---|
| `pending` | entrou, mas ainda pode não se confirmar (D+N, antifraude, boleto compensando) | deixar sacar antes de compensar |
| `available` | pode ser gasto ou sacado agora | única coluna do sistema |
| `held` / `blocked` | reservado para uma operação em curso (aposta, saque em processamento, disputa) | reservar e nunca liberar em caso de falha |
| `withdrawn` | já saiu | não existir, e o saque ser inferido |
| `refunded` / `charged_back` | voltou ao pagador | tratar como saída normal, sem exposição |

Transição é **lançamento**, não `UPDATE` de status: reservar move de `available` para `held`;
falhar move de volta; concluir move de `held` para fora. Cada perna vira linha no ledger.

Se o produto tem saque, `pending` e `available` **têm** que ser distintos — senão o usuário saca
dinheiro que o provedor ainda pode não liquidar, e a perda é da plataforma.

## Invariantes deste bloco

Cada uma precisa virar query ou teste:

1. **Fecha em zero:** `SELECT SUM(amount_cents) FROM ledger_entries WHERE operation_id = X` = 0
   (com dupla entrada), e o total global do sistema só muda por conta de fronteira explícita.
2. **Saldo derivado bate:** para toda conta, `SUM(entries)` = `wallets.balance_cents`. Rode como
   job periódico e como teste — divergência é incidente, não aviso.
3. **Sem negativo silencioso:** nenhuma conta de usuário fica com `available < 0` a não ser por
   regra explícita e nomeada (dívida por chargeback, com limite e trilha).
4. **Todo lançamento tem causa:** `ref_type`/`ref_id` não nulos para tudo que não seja ajuste
   manual — e ajuste manual exige `actor` humano identificado.
5. **Imutabilidade:** nenhuma linha de `ledger_entries` muda depois de criada; compensação existe
   e aponta para o original.
6. **Conservação:** dinheiro só nasce em conta de fronteira (entrada do PSP) e só morre em conta
   de fronteira (payout, refund, taxa). Qualquer outro "nascimento" é bug.
