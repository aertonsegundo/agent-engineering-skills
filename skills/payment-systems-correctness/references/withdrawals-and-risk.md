# Saques, concorrência e risco

## Autoridade é do servidor. Sempre.

O frontend envia **intenção**, nunca valor autoritativo. Para um saque, o servidor decide tudo:
quem é o usuário (pela sessão/token, não pelo corpo), qual conta, quanto pode sair, para onde vai.

**Sinais de BLOCK (item 3):**

```js
POST /withdraw { user_id: 42, amount: 500000, balance: 500000, pix_key: "..." }
// user_id no corpo → saca da conta de outro
// balance no corpo → o cliente "informa" quanto tem
// amount aceito sem reler o saldo no banco, na mesma transação → double spend
```
```js
if (req.body.balance >= req.body.amount) { ... }   // saldo do cliente como autoridade
```

Destino do saque (chave Pix, conta bancária) **não** pode vir livre no payload: ou já está
cadastrado e verificado, ou passa por um fluxo próprio de cadastro com confirmação. Saque para
destino arbitrário enviado na requisição é o caminho mais curto entre um XSS e o seu caixa.

## Double spend — o mecanismo, não a intenção

Dois saques de R$ 80 com saldo de R$ 100, simultâneos. Sem proteção real, os dois leem 100, os dois
aprovam, sai 160.

**Não protege:**
```python
saldo = db.query("SELECT balance FROM wallets WHERE user_id=:id")   # lê
if saldo >= valor:                                                   # decide
    db.execute("UPDATE wallets SET balance = balance - :v ...")      # age
```
Isso é leitura-depois-escrita em `READ COMMITTED`: o intervalo entre ler e agir é a janela do
ataque. `BEGIN/COMMIT` em volta **não** fecha essa janela nesse nível de isolamento.

**Protege — escolha um e prove qual está no código:**

```sql
-- 1. Bloqueio pessimista da linha
SELECT balance_cents FROM wallets WHERE user_id = :id FOR UPDATE;
```
```sql
-- 2. Update condicional atômico (o banco decide, não o app)
UPDATE wallets SET balance_cents = balance_cents - :v
 WHERE user_id = :id AND balance_cents >= :v;
-- 0 linhas afetadas = saldo insuficiente. Verifique esse retorno — ignorá-lo anula a proteção.
```
```sql
-- 3. Constraint como rede de segurança final
ALTER TABLE wallets ADD CONSTRAINT saldo_nao_negativo CHECK (balance_cents >= 0);
```
```
-- 4. Serialização por chave: uma partição/fila por conta, ou SERIALIZABLE com retry no conflito
```

A constraint (3) deve existir **junto** com 1 ou 2: ela transforma um bug silencioso em erro
barulhento. Sem ela, um caminho de código esquecido drena a conta sem ninguém perceber.

Teste que prova: dispare N requisições concorrentes de verdade (não sequenciais) e verifique que
exatamente uma passa e o saldo final é o esperado. Se esse teste não existe, o item é
`NEEDS EVIDENCE` — código que *parece* certo já perdeu muito dinheiro.

## O fluxo de saque, passo a passo

```
1. valida intenção (chave de idempotência do cliente, destino já cadastrado e verificado)
2. transação:
     - reserva: available -= v, held += v, com UPDATE condicional + lançamento
     - cria withdrawal(status='requested', idempotency_key único)
   COMMIT                                  ← o dinheiro já está reservado antes de sair
3. chama o provedor, fora da transação, com chave de idempotência derivada do withdrawal
4. resposta:
     sucesso  → held -= v, lançamento de saída, status='paid'
     falha definitiva → held -= v, available += v (devolve), status='failed'
     timeout/indefinido → status='unknown': NÃO devolve, NÃO repete cegamente;
                          consulta o provedor pelo id e/ou deixa para a conciliação
```

Dois erros que este fluxo previne, e que o gate procura:

- **chamar o provedor dentro da transação do banco**: a transação fica aberta durante uma chamada
  de rede; timeout e o banco decide o contrário do provedor;
- **tratar timeout como falha e devolver o saldo**: o dinheiro sai no provedor **e** volta para o
  usuário. É a forma mais cara de perder dinheiro — e é comum.

Timeout não é falha. Timeout é **desconhecido**, e desconhecido é trabalho da conciliação.

## Chargeback depois do saque

Cenário: usuário deposita R$ 500 (cartão), joga/vende/transfere, saca, e 40 dias depois o portador
abre chargeback. O dinheiro saiu; o provedor debita a plataforma. A perda é sua.

O gate não exige uma política específica — exige que **exista uma, explícita e modelada**:

- **exposição calculável**: para cada usuário, quanto do saldo veio de método reversível (cartão) e
  ainda está dentro da janela de disputa. Sem esse número, não há decisão possível;
- **regra de liberação**: método reversível pode exigir período de retenção, limite por janela, ou
  saque só de valor originado de método irreversível (Pix, boleto compensado). Qualquer uma serve,
  desde que esteja no código e não na cabeça de alguém;
- **quando acontece**: lançamento de chargeback (débito) + lançamento de contrapartida. Se o saldo
  fica negativo, isso é **dívida explícita** — conta própria, limite, bloqueio de novos saques,
  trilha — não um `available` negativo silencioso;
- **nunca** apague ou edite o depósito original. O histórico é: depósito, saque, chargeback,
  dívida. Todos verdadeiros ao mesmo tempo.

Perda aceita é uma decisão de negócio válida. Perda **não detectada** é falha de engenharia — e é
isso que o gate bloqueia.

## Refund

- lançamento compensatório com `reverses_entry_id`, nunca `UPDATE` no original (**BLOCK**, item 5);
- refund parcial: soma dos refunds ≤ valor original, garantido por constraint ou checagem atômica,
  com idempotência própria (dois cliques no painel não podem estornar duas vezes);
- se o valor já foi gasto/sacado, cai na mesma modelagem de exposição do chargeback;
- refund iniciado no painel do provedor precisa chegar aqui por webhook **ou** pela conciliação —
  se só existe o caminho do seu botão, seu ledger vai divergir.

## Crash recovery

Para cada ponto entre "chamei o provedor", "gravei local", "publiquei evento" e "atualizei saldo",
o sistema precisa saber responder: **repetir, reconciliar, compensar ou parar.**

| Crash em | Estado | Ação correta |
|---|---|---|
| antes de chamar o provedor | reserva feita, nada lá fora | repetir com a mesma chave (idempotente) |
| durante a chamada (timeout) | desconhecido | **consultar** o provedor pelo id; nunca repetir cegamente nem devolver saldo |
| depois do provedor, antes do commit local | dinheiro moveu lá, nada aqui | conciliação caso A: aplicar efeito idempotente |
| depois do commit, antes do evento/notificação | financeiro correto, efeito colateral faltando | reprocessar pelo outbox — e é por isso que ele existe |

**Outbox transacional** é o que torna isso possível: o efeito externo (publicar evento, notificar,
disparar payout) é gravado na **mesma transação** do lançamento e despachado depois por worker
idempotente. Fila não dá atomicidade — "gravei no banco mas não publiquei" continua existindo com
fila. Se o sistema publica evento financeiro fora da transação, aponte como risco.

Reserva órfã (dinheiro em `held` cuja operação nunca concluiu) precisa de varredura com timeout que
devolve para `available` — só depois de confirmar com o provedor que nada saiu.

## Rigor extra: apostas, potes e saldo de jogo

Todo o acima, mais:

- **reserva no ato**: valor apostado sai de `available` para `held` no momento da aposta, dentro da
  mesma transação que registra a aposta. Apostar sem reservar é double spend por construção;
- **settlement uma vez só**: liquidar o resultado é operação idempotente ancorada no id da
  rodada/pote — reprocessar não paga o prêmio duas vezes;
- **o pote fecha**: soma das apostas = soma dos prêmios + taxa da casa. Vira invariante e teste;
- **cancelamento/empate** devolve exatamente o reservado, por lançamento, nunca por `UPDATE`;
- **saque só de `available`**, jamais de valor em jogo;
- dinheiro de terceiro parado em conta interna eleva o requisito de segregação e trilha — é
  requisito de engenharia; a parte regulatória é de quem responde pela área.

## Invariantes deste bloco

1. Nenhum saque sai sem que o valor tenha sido reservado atomicamente antes.
2. Duas operações concorrentes sobre a mesma conta nunca gastam o mesmo saldo (teste concorrente
   real prova isso).
3. `available` nunca fica negativo sem regra de dívida explícita, nomeada e limitada.
4. `available + held` = soma dos lançamentos disponíveis da conta.
5. Nenhum valor em `held` fica órfão além do timeout definido.
6. Timeout de provedor nunca resulta em devolução automática de saldo.
7. Todo saque tem `idempotency_key` única e um estado terminal (`paid`, `failed`, ou exceção
   aberta na conciliação).
