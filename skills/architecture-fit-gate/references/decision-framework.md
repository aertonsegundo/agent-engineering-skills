# Framework de decisão

## 1. Inputs — pergunte só o que decide

Nunca despeje o questionário. Antes de perguntar, teste: **"se a resposta for A em vez de B, minha
recomendação muda?"** Se não muda, não pergunte.

| Input | Pergunte quando… | Default seguro se não vier |
|---|---|---|
| Estágio (MVP / produção inicial / escala) | quase sempre — muda tudo | assuma MVP e diga isso |
| Tamanho da equipe | a proposta cria fronteira de serviço, repo ou deploy | 1–3 pessoas |
| Experiência operacional | a proposta é self-hosted, distribuída ou stateful | nenhuma |
| Tráfego atual | a proposta é cache, réplica, fila ou escala horizontal | desconhecido → medir antes |
| Tráfego esperado (com data e origem) | alguém justifica por crescimento | ignore projeção sem origem |
| Volume de dados | escolha de banco, índice, busca, particionamento | pequeno |
| Criticidade dos dados | dinheiro, pagamento, estoque, saúde, registro legal | **sempre pergunte se houver suspeita** |
| Tempo real de verdade | pedirem WebSocket, streaming, Kafka | polling/refresh resolve |
| SLO / RTO / RPO | pedirem HA, multi-region, failover, réplica | não existe → não projete um |
| Orçamento | gerenciado × self-hosted, cloud × PaaS | baixo |
| Requisito regulatório | dado pessoal, financeiro, saúde, residência de dados | pergunte, não presuma |
| Capacidade de plantão/on-call | a proposta adiciona componente que acorda alguém | ninguém de plantão |
| Stack e infra **já existentes** | **sempre** — é a alternativa mais simples | pergunte |

Sempre que usar um default, **diga que é premissa sua** ("assumo MVP, equipe pequena, ninguém de
plantão — corrija se estiver errado"). Premissa declarada é honesta; premissa silenciosa vira fato
inventado. Se faltar input **crítico** (aquele em que decisões opostas dependem da resposta) e não
houver default seguro: devolva `INSUFFICIENT EVIDENCE` + a lista do que falta, no máximo 5 itens.
Não invente número.

## 2. Ficha de avaliação — por tecnologia proposta

**Problema comprovado.** Qual problema real, em uma frase, no vocabulário do projeto.
Se a frase só faz sentido no futuro, já é `DEFER UNTIL`.

**Evidência.** O que existe hoje:
- vale: métrica (APM, log, query lenta, fila crescendo), incidente ocorrido, requisito contratual/
  regulatório escrito, restrição física (janela de batch, limite de conexões, cota de API), custo medido,
  atrito de deploy/equipe observado, benchmark feito **neste** projeto;
- não vale: analogia com empresa grande, post/conferência, "é melhor prática", preferência pessoal,
  projeção sem origem, benchmark de terceiro em outra carga.

Sem evidência → `DEFER UNTIL` ou `INSUFFICIENT EVIDENCE`, nunca `ADD NOW`.

A evidência exigida é a **do problema**, não a da causa-raiz. Se um requisito de negócio comprovado
já derruba o degrau atual sozinho (o arranjo de hoje não faz o que foi pedido, não só faz devagar),
investigar a causa não bloqueia o `ADD NOW` — vira trabalho paralelo com timebox.

**Alternativa mais simples.** Percorra a escada e **nomeie** o degrau que resolveria:
não fazer nada → reusar componente existente → recurso nativo (índice, `LISTEN/NOTIFY`, `SELECT FOR
UPDATE SKIP LOCKED`, cron do runtime, cache em memória do processo, coluna JSONB, full-text nativo)
→ solução local/embutida (SQLite, arquivo, biblioteca in-process) → infraestrutura nova.
Só passe para a próxima quando disser **por que** a anterior falha, com evidência.

**Opção proposta.** Nome e escopo exatos (inclusive versão gerenciada × self-hosted).

**Complexidade adicionada.** Marque as dimensões atingidas — cada marca é um custo permanente:
infraestrutura · código · operação (deploy, backup, upgrade) · observabilidade (métrica, alerta,
dashboard novos) · segurança (superfície, segredo, rede, patch) · conhecimento (quem sabe operar;
o que acontece se essa pessoa sair) · custo · manutenção. Um componente stateful custa muito mais
que um stateless: diga isso.

**Benefício comprovado.** Ele existe **hoje** ou é hipotético? Se hipotético, diga o tamanho do
ganho estimado e o que o tornaria real.

**Gatilho de adoção.** Uma condição mensurável, do projeto: métrica + limiar + janela + onde medir.
Se você não consegue escrever o gatilho, o problema ainda não está entendido.

**Caminho de migração.** Começar simples e evoluir depois custa quanto? Aponte a costura que
preserva a opção (interface de fila com uma implementação em tabela; módulo com fronteira clara
antes de virar serviço; repositório único antes de dois bancos). Se a decisão for de fato
irreversível, isso pesa **a favor** de decidir agora — e você deve dizer.

## 3. As seis classificações

| Classe | Use quando | Deve conter |
|---|---|---|
| `KEEP` | já está em produção, o problema original persiste, o custo segue pago | a evidência que o mantém |
| `ADD NOW` | evidência atual + alternativa simples descartada com motivo + equipe consegue operar | o que passa a existir e quem opera |
| `DEFER UNTIL` | o padrão. Benefício hipotético ou problema ainda não observado | a solução mínima de agora **e** o gatilho |
| `REJECT` | a proposta não deve nascer: erra independente de escala (perde dado, quebra garantia, não tem volta) | por que não há gatilho, e o que fazer em vez disso |
| `REMOVE` | existe, mas o benefício sumiu, nunca apareceu ou é menor que o custo | plano de remoção e risco |
| `INSUFFICIENT EVIDENCE` | falta input crítico, ou é preciso medir antes | o que medir/perguntar e como |

`REJECT` é raro e exige justificativa forte — não é o "não" preguiçoso. Na dúvida entre `REJECT` e
`DEFER UNTIL`, use `DEFER UNTIL`: se existe cenário em que a proposta passaria a fazer sentido,
escreva o gatilho em vez de fechar a porta. **Exceção:** quando a proposta rebaixa um não
negociável (segurança, integridade de dados, regulatório), o não negociável vence o desempate —
é `REJECT`, porque escala não conserta perda de dado nem requisito legal.

`DEFER UNTIL` **nunca** é "não" definitivo: sempre entrega a solução mínima de hoje mais o gatilho.

## 4. Casos em que o gate aprova rápido

Não gaste rodada de perguntas quando a evidência já é estrutural:
- requisito regulatório ou contratual escrito;
- integridade de dados crítica (não perder evento de pagamento, não cobrar em duplicidade) —
  aqui exija a **garantia** (transacional, idempotência, outbox), não necessariamente a
  infraestrutura grande;
- segurança (segredo, autenticação, criptografia, isolamento);
- SLO/RTO/RPO acordados por escrito;
- acessibilidade;
- gargalo já medido em produção.

Nesses casos, busque a **menor solução que cumpre o requisito inteiro** — o gate corta
complexidade, nunca requisito.
