# Idempotência e webhooks

## Idempotência: a regra em uma frase

Executar a mesma operação N vezes tem que produzir **o mesmo efeito financeiro que executá-la uma
vez** — e devolver a mesma resposta. Retry é inevitável (timeout, deploy, fila, usuário clicando
duas vezes, provedor reenviando): a pergunta nunca é *se* vai repetir, é o que acontece quando
repetir.

## Onde a chave é obrigatória

Pagamento · depósito · saque · payout · refund · transferência entre usuários · webhook ·
liquidação/settlement · reserva de saldo. Qualquer endpoint ou job que cria lançamento.

## A chave precisa ser persistida e única no banco

O único mecanismo que sobrevive a concorrência e a crash é uma **constraint de unicidade**:

```sql
CREATE UNIQUE INDEX ON ledger_entries (operation_id);
CREATE UNIQUE INDEX ON webhook_events (provider, event_id);
CREATE UNIQUE INDEX ON withdrawals (idempotency_key);
```

```sql
-- o padrão correto: a própria inserção decide quem ganha
INSERT INTO webhook_events (provider, event_id, payload, status)
VALUES (:p, :e, :body, 'received')
ON CONFLICT (provider, event_id) DO NOTHING
RETURNING id;
-- 0 linhas = já processado (ou em processamento) → não reprocessa efeito financeiro
```

**Sinais de BLOCK:**

```python
if not db.exists(event_id):      # checa...
    process(event)               # ...e age: duas requisições passam pelo if juntas
    db.save(event_id)
```
```python
cache.get(key)                   # idempotência só em Redis/memória:
                                 # cache reinicia, evicta, e o dinheiro duplica
```
Checagem-antes-de-agir sem constraint é race condition; idempotência em cache volátil é
idempotência que expira. Ambos duplicam dinheiro sob carga — exatamente quando dói mais.

## Escopo e conteúdo da chave

- **Origem:** para requisições do seu cliente, a chave vem do **cliente** e é estável no retry
  (mesma chave = mesma intenção). Gerar a chave no servidor a cada request não idempotentiza nada.
- **Escopo:** por operação e por ator. `user_id + intenção + valor` não basta se o usuário pode
  legitimamente repetir a mesma operação — use um id de intenção criado uma vez pelo cliente.
- **Colisão com payload diferente:** mesma chave, corpo diferente, é **erro** (`409`), nunca
  "executa o novo". Guarde um hash do payload junto da chave e compare.
- **Resposta memorizada:** guarde o resultado da primeira execução e devolva-o no retry. Devolver
  erro no retry faz o cliente tentar de novo — e alguns clientes "consertam" isso duplicando.
- **Retenção:** a chave precisa viver mais que a janela de retry do provedor e da sua fila
  (dias, não minutos).

## Webhooks: os seis testes

**1. Assinatura.** Verificada com o segredo, sobre o **corpo bruto** (raw body). Se o framework
já parseou e re-serializou o JSON, a assinatura quebra ou, pior, alguém "resolve" desligando a
verificação. Comparação em tempo constante. Sem verificação de assinatura, qualquer um credita
saldo na sua carteira com um `curl` — **BLOCK**.

**2. Timestamp e tolerância.** Rejeite evento fora da janela (padrão comum: 5 minutos), usando o
timestamp assinado, não o `created` do corpo. Sem isso, uma requisição capturada é replay válida
para sempre.

**3. Replay.** Mesmo `event_id` chegando de novo não pode produzir segundo efeito — é a constraint
de unicidade acima. Teste real: mande o mesmo webhook duas vezes e confira o saldo.

**4. Fora de ordem.** `payment.succeeded` pode chegar depois de `payment.refunded`; `captured`
antes de `authorized`. Nunca aplique transição cega. Duas defesas, use as duas:
- máquina de estados que só aceita transições válidas e **ignora regressão**
  (`UPDATE ... WHERE status = 'esperado'` e verifique linhas afetadas);
- versão/ocorrido-em do provedor: evento mais antigo que o estado atual é descartado com log.

**5. Duplicados com ids diferentes.** Alguns provedores emitem eventos distintos para o mesmo
fato. Idempotência não pode depender só do `event_id`: ancore o efeito financeiro no **objeto**
(`payment_intent_id`, `charge_id`) + tipo de efeito, com unicidade em `ledger_entries.operation_id`.

**6. Atrasados.** Evento que chega horas depois (ou depois de você já ter conciliado) precisa cair
na mesma lógica idempotente, e nunca em um caminho "de emergência" manual. Se o sistema só funciona
quando o webhook chega rápido, ele não está correto — está com sorte.

## Webhook não é a fonte da verdade

Regra de arquitetura, não de estilo: **receber ≠ processar**.

```
1. valida assinatura + timestamp
2. INSERT ... ON CONFLICT DO NOTHING em webhook_events  (grava cru)
3. responde 200 imediatamente
4. processa em job/worker, idempotente, com retry e backoff
```

Motivos: processar dentro do handler faz o provedor dar timeout e reenviar (mais duplicação);
e guardar cru permite reprocessar depois de um bug sem pedir nada ao provedor.

Três consequências que o gate cobra:

- **erro no processamento não pode devolver 200** silenciosamente — o evento fica preso e ninguém
  descobre. Marque `failed`, alerte, e permita reprocesso;
- **webhook não pode ser o único caminho.** Ele se perde. Precisa haver *pull* de reconciliação
  (`references/reconciliation-and-settlement.md`) que descobre o pagamento aprovado cujo evento
  nunca chegou;
- **nunca confie no valor do corpo sem confirmar**: para efeito financeiro, use o valor que veio
  no evento assinado **e**, em operação sensível, confirme consultando o provedor pelo id. Payload
  não assinado é entrada do usuário.

## Invariantes deste bloco

1. Mesmo `event_id` processado N vezes → exatamente um conjunto de lançamentos.
2. Mesma `idempotency_key` → exatamente um `operation_id` e a mesma resposta.
3. Nenhum efeito financeiro acontece sem assinatura verificada.
4. Evento fora de ordem nunca regride um estado financeiro terminal.
5. Todo evento recebido está gravado cru e tem status final (`processed` ou `failed` visível).
6. Existe um caminho de descoberta que não depende de webhook.
