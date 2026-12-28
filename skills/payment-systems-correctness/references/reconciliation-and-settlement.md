# Reconciliação e liquidação

## Por que é obrigatória

Webhook se perde, request dá timeout depois do provedor ter cobrado, refund é feito no painel do
provedor e nunca vira lançamento, taxa muda, chargeback aparece semanas depois. Sem conciliação
você não tem sistema financeiro: tem uma opinião sobre o que aconteceu.

**Ausência de reconciliação é BLOCK** (item 6). Não é "boa prática" nem tarefa do próximo sprint:
é o único mecanismo que detecta que o resto falhou.

## Conciliação a três pontas

Compare, no mínimo:

| Ponta | Fonte | Pergunta |
|---|---|---|
| **1. Ledger interno** | seu banco | o que eu acho que aconteceu |
| **2. Provedor** | API/relatório do PSP | o que o provedor registrou |
| **3. Banco / payout** | extrato, relatório de liquidação | o que virou dinheiro de verdade |

A ponta 3 é a que quase todo sistema pula — e é a que pega taxa errada, retenção, saldo bloqueado
pelo PSP e payout que falhou em silêncio. Se o produto tem saque ou split, **as três são
obrigatórias**; sem saque, 1×2 pode bastar.

## As quatro divergências

Toda divergência cai em um destes casos, e cada um tem tratamento distinto:

| Caso | Situação | Tratamento |
|---|---|---|
| **A. Só no provedor** | pagamento aprovado lá, nada aqui | webhook perdido ou crash: aplicar o efeito idempotente (mesmo `operation_id` do fluxo normal) |
| **B. Só no ledger** | lançamento aqui, nada lá | dinheiro inventado. Investigar antes de "corrigir" — quase sempre é bug de duplicação ou teste em produção |
| **C. Valor diferente** | 10.000 aqui, 9.750 lá | taxa não modelada, câmbio, retenção, arredondamento. Lançamento de ajuste em conta própria, **nunca** edição do original |

Some **com sinal** ao comparar: `SUM(CASE direction WHEN 'credit' THEN amount_cents ELSE
-amount_cents END)`, ou compare só a perna de fronteira. Somar `amount_cents` cru com dupla entrada
conta o dobro e transforma toda cobrança íntegra numa falsa divergência — a conciliação passa a
não detectar nada, que é o mesmo que não existir.
| **D. Estado diferente** | aqui aprovado, lá estornado | o provedor é a autoridade sobre o **fato externo**; aplique compensação |

## Fila de exceções — a parte que não pode ser um dashboard

Divergência vira **registro com dono, prazo e estado**, não um número numa tela:

```sql
reconciliation_exceptions(
  id, detected_at, kind,              -- A | B | C | D
  internal_ref, provider_ref, delta_cents,
  status,                             -- open | investigating | resolved | accepted_loss
  resolution_entry_id,                -- lançamento que resolveu, quando houver
  owner, resolved_at, note
)
```

O gate cobra três coisas:

1. **auto-resolução só do caso A** (reaplicar o efeito idempotente é seguro). B, C e D exigem
   decisão humana registrada — resolver automaticamente uma divergência de valor é apagar a prova
   de um bug;
2. **envelhecimento visível**: exceção aberta há mais de X (definido pelo projeto) alerta. Fila que
   ninguém olha é o mesmo que não ter fila;
3. **resolução por lançamento**, com `ref` para a exceção. Nunca por `UPDATE` no lançamento antigo.

Cadência mínima: diária para conciliação 1×2; por ciclo de payout para a ponta 3. Sistema com saque
irreversível merece janela menor que o tempo do saque — conciliar depois do dinheiro sair não
impede a perda.

## Settlement (liquidação)

Distinga três momentos que sistemas ruins tratam como um só:

1. **autorizado** — o provedor reservou o valor; nada é seu ainda;
2. **capturado/confirmado** — a cobrança existe; vira `pending` na carteira;
3. **liquidado** — o dinheiro caiu na sua conta (D+1, D+30, ciclo do PSP); só então vira
   `available` para saque.

Deixar sacar valor que ainda não liquidou é decisão de negócio legítima (antecipação), mas precisa
ser **explícita, com limite e com exposição modelada** — não um acidente de ter uma coluna de saldo
só. Se o código não distingue capturado de liquidado e o produto tem saque: `BLOCK`.

## Marketplace e split

O que o gate verifica, além do ledger:

- **cada parte tem conta própria** e o split gera pernas que somam o total exato (taxa inclusa);
- **taxa é lançamento**, não subtração implícita. Taxa do PSP, taxa da plataforma e imposto retido
  são contas distintas — senão a receita da plataforma é um número que ninguém consegue auditar;
- **arredondamento fecha**: `sum(partes) == total`, com regra de resto definida e testada;
- **pending/available por vendedor**: o vendedor não pode sacar antes do ciclo de liquidação, e o
  período de disputa/chargeback precisa estar refletido;
- **quem é o titular do dinheiro parado.** Se a plataforma segura dinheiro de terceiro, existe
  requisito de segregação e trilha — aponte isso como requisito de engenharia (conta segregada,
  extrato por vendedor, retenção de histórico) e deixe a decisão regulatória com quem responde
  por ela;
- **refund de venda dividida**: quem devolve a taxa? Se o vendedor já sacou, vira exposição —
  modele igual ao chargeback (`references/withdrawals-and-risk.md`).

## Invariantes deste bloco

1. Todo pagamento aprovado no provedor tem exatamente um conjunto de lançamentos aqui.
2. Todo lançamento de entrada tem contraparte no provedor.
3. `SUM(ledger)` por período = total liquidado + em trânsito + taxas + estornos, com delta
   explicado por exceções abertas.
4. Nenhuma exceção de valor foi resolvida sem lançamento de ajuste.
5. Nenhum saldo virou `available` antes do evento de liquidação correspondente (ou de uma regra
   de antecipação explícita e limitada).
