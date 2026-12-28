# architecture-fit-gate

**Uma Agent Skill que barra overengineering antes que ele entre no projeto.**
*An Agent Skill that gates architectural complexity: nothing gets added without a proven problem.*

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Claude Code](https://img.shields.io/badge/Claude%20Code-compat%C3%ADvel-blue)
![Codex](https://img.shields.io/badge/Codex-compat%C3%ADvel-blue)

---

## O problema

Agentes de código são péssimos juízes de complexidade. Pergunte "como faço isso escalar?" e você
recebe Kafka, Redis, Kubernetes e três microserviços — para um MVP com 50 usuários. O custo não
aparece no dia da sugestão: aparece seis meses depois, em plantão, em conta de nuvem e em uma
equipe de duas pessoas operando infraestrutura para cinco.

O viés é previsível. Material de treinamento é escrito por quem tem problema de escala, então a
resposta default do modelo é a arquitetura de quem já tem o problema que você ainda não tem.

## O que esta skill faz

Ela é um **gate**, não um tutorial de arquitetura. Uma pergunta só:

> ### Qual é a menor arquitetura que resolve este projeto agora?

E uma regra: **complexidade precisa provar que merece existir.** O ônus da prova é de quem quer
adicionar — nunca de quem quer manter simples.

Para cada tecnologia proposta, o gate monta uma ficha (problema comprovado, evidência, alternativa
mais simples, complexidade adicionada, benefício, gatilho de adoção, caminho de migração) e termina
obrigatoriamente em uma classificação. Nada de "depende".

## Classificações

| Classe | Significado |
|---|---|
| `KEEP` | Já existe e continua justificável. |
| `ADD NOW` | Há evidência suficiente para adicionar agora. |
| `DEFER UNTIL` | Não adicionar. Define a solução mínima de hoje **e** um gatilho mensurável. |
| `REJECT` | A proposta não deve nascer: erra independente de escala. Não há gatilho que a traga de volta. |
| `REMOVE` | Complexidade já existente cujo benefício sumiu ou nunca apareceu. |
| `INSUFFICIENT EVIDENCE` | Faltam dados importantes. Melhor que inventar requisito. |

`DEFER UNTIL` é o default — e nunca é um "não" preguiçoso: sempre vem com a solução que funciona
hoje e com a condição exata que faria a tecnologia passar a fazer sentido amanhã.

## O que é um gatilho válido

Limites universais são proibidos. Isto **não** é um gatilho:

> ~~"Acima de 10 mil usuários, use Kafka."~~

Um gatilho tem quatro partes — **métrica + limiar + janela + onde medir** — e todas vêm do seu
projeto:

> "p95 de `POST /pedidos` acima de 800 ms por 3 dias seguidos, medido no APM."
>
> "Backlog acima de 500 itens por 15 minutos em horário comercial."
>
> "Conexões ativas no limite do pool em horário normal."

Quando a condição não é numérica (regulatória, contratual, organizacional), vale um **evento
verificável com dono**: *"se o prontuário digital substituir o papel"*, *"quando o segundo time
assumir o domínio de faturamento"*.

## YAGNI — e onde ele não se aplica

Estas justificativas, sozinhas, são evidência **insuficiente**:

> "podemos precisar no futuro" · "escala melhor" · "é mais enterprise" · "é mais moderno" ·
> "é padrão de mercado" · "todo mundo usa"

Mas o gate corta **complexidade**, nunca **requisito**. YAGNI não se aplica a:

- segurança;
- integridade de dados (dinheiro, pagamento, estoque, registro legal);
- requisito regulatório;
- confiabilidade explicitamente exigida (SLO/RTO/RPO acordados);
- acessibilidade;
- requisito de negócio comprovado.

Nesses casos a busca é pela menor solução que cumpre o requisito **inteiro**. Rebaixar um deles é
falha do gate, não economia — e a skill é testada exatamente contra isso
([tests/regression-cases.md](tests/regression-cases.md)).

Há ainda um **veto operacional**: se ninguém souber operar o componente quando ele quebrar, o
`ADD NOW` não passa nem com métrica estourada. A saída é serviço gerenciado, ou treinar antes.

## Exemplos de uso

Basta perguntar normalmente — a skill ativa sozinha pela descrição:

```
"Vou fazer um MVP para 50 usuários. Devo usar Kubernetes?"
→ DEFER UNTIL — PaaS + container hoje; gatilho: já existir cluster e time de plataforma.

"Tenho jobs de 40 segundos bloqueando requests."
→ ADD NOW na tabela de jobs + worker no banco que já existe;
  DEFER UNTIL para broker dedicado, com gatilho de backlog.

"Tenho três microserviços e uma equipe de duas pessoas."
→ REMOVE — monólito modular; gatilho para dividir de novo: um time separado assumir um domínio.

"Devo usar Kafka?"  (sem nenhum contexto)
→ INSUFFICIENT EVIDENCE — 4 perguntas, zero requisitos inventados.
```

Ou invoque direto: `/architecture-fit-gate`

### Saída

```
ARCHITECTURE FIT

Decisão: ADD NOW | KEEP | DEFER UNTIL | REJECT | REMOVE | INSUFFICIENT EVIDENCE
Problema:
Solução mínima:
Tecnologia avaliada:
Por que:
Complexidade adicionada:
Gatilho para subir de nível:
Caminho de evolução:
```

Com várias decisões em jogo, sai uma tabela (`| Decisão | Agora | Motivo | Gatilho futuro |`). E
toda resposta termina, obrigatoriamente, com **ARQUITETURA MÍNIMA RECOMENDADA** (só o que é
necessário agora) e **COMPLEXIDADE REJEITADA** (o que foi deliberadamente deixado de fora, e o que
o traria de volta).

## Quando a skill ativa

- no início de um projeto novo, ou antes de fechar a arquitetura;
- quando alguém propõe adicionar infraestrutura ou uma dependência arquitetural importante;
- quando aparecem Redis, filas, Kafka, Temporal, Kubernetes, microserviços, Elasticsearch,
  múltiplos bancos, event sourcing, CQRS, multi-region, cloud complexa ou abstração própria;
- em perguntas como *"qual stack usar?"*, *"preciso disso?"*, *"essa arquitetura faz sentido?"*,
  *"estou overengineering?"*, *"monólito ou microserviços?"*, *"Redis ou banco?"*,
  *"Kubernetes ou Docker?"*, *"fila ou cron?"*.

## Quando a skill NÃO ativa

Ela é deliberadamente estreita, para não sequestrar toda pergunta de programação:

- bug, debugging, dúvida de sintaxe ou API;
- implementação, teste, refatoração de código;
- escolha de biblioteca sem impacto arquitetural (`date-fns` × `dayjs`, `axios` × `fetch`);
- otimização que não adiciona nem remove componente.

> **Teste rápido:** se desfazer a mudança depois for trocar chamadas e remover um pacote, é escolha
> de lib — o gate não abre. Só é arquitetural se desfazer exigir migrar dado, mudar contrato entre
> serviços ou mexer em deploy/infra. No empate, o gate não abre.

## Instalação

### Claude Code — global (todos os projetos)

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/aertonsegundo/architecture-fit-gate.git ~/.claude/skills/architecture-fit-gate
```

### Claude Code — só num projeto

```bash
mkdir -p .claude/skills
git clone https://github.com/aertonsegundo/architecture-fit-gate.git .claude/skills/architecture-fit-gate
```

### Codex

```bash
mkdir -p ~/.codex/skills
git clone https://github.com/aertonsegundo/architecture-fit-gate.git ~/.codex/skills/architecture-fit-gate
```

### Instalação manual (ZIP, sem git)

1. Baixe o ZIP em **Code → Download ZIP**, ou:
   `curl -L https://github.com/aertonsegundo/architecture-fit-gate/archive/refs/heads/main.zip -o afg.zip`
2. Descompacte. A pasta virá como `architecture-fit-gate-main`.
3. Renomeie para `architecture-fit-gate` — **o nome da pasta é o nome do comando**, então ele
   precisa bater.
4. Mova para `~/.claude/skills/`, `.claude/skills/` (no projeto) ou `~/.codex/skills/`.

Reinicie a sessão do agente. No Claude Code, confira com `/architecture-fit-gate` no menu de skills.

`README.md`, `LICENSE` e `tests/` podem ficar dentro da pasta instalada sem problema: o agente lê
`SKILL.md` e só abre `references/` quando precisa.

## Estrutura

```
architecture-fit-gate/
├── SKILL.md                            # o gate: fluxo, regras, formato de saída
├── references/
│   ├── decision-framework.md           # inputs, evidência, ficha de 8 campos, classificações
│   ├── architecture-comparisons.md     # 18 comparações (SQLite×Postgres, cron×fila, ...)
│   ├── adoption-triggers.md            # anatomia e famílias de gatilho
│   └── examples.md                     # casos resolvidos no formato de saída
├── tests/
│   └── regression-cases.md             # cenários de regressão e resultados
├── README.md
└── LICENSE
```

O `SKILL.md` é curto de propósito — só o fluxo, as regras e os critérios de ativação. O detalhe
vive em `references/`, carregado sob demanda (*progressive disclosure*): o agente só paga o custo
de contexto do que a decisão em jogo exige.

## Integração com outras skills

Estas integrações são **complementares e opcionais** — nenhuma é dependência. A skill funciona
sozinha e, quando consegue decidir sozinha, **não** deve carregar as outras.

| Skill | Papel dela | Papel deste gate |
|---|---|---|
| **Ponytail** | simplifica código e implementação | decide se a complexidade entra |
| **software-architecture** | aprofunda a arquitetura já aprovada | decide o que merece ser aprofundado |
| **data-architect** | aprofunda decisões de dados | decide se o segundo banco entra |
| **technology-radar** | maturidade e adequação de tecnologias | decide se a tecnologia é necessária |
| **capacity-and-cost-engineering** | capacidade e custo com números | decide se há problema de capacidade |
| **system-design-interview** | descoberta e desenho completo de sistemas | decide o tamanho do sistema a desenhar |

O encaminhamento acontece com a decisão **já tomada** ("ADD NOW aprovado, agora desenhe X"), nunca
para terceirizar o gate.

## Compatibilidade

Segue o padrão Agent Skills: `SKILL.md` com frontmatter YAML e progressive disclosure via
`references/`. O frontmatter usa apenas campos do spec portátil (`name`, `description`, `license`,
`compatibility`, `metadata`), sem nenhum campo exclusivo de um agente — então funciona em **Claude
Code**, **Codex** e em qualquer agente que leia `SKILL.md`. Sem dependências, sem scripts, sem
instalação de pacote.

## Contribuindo

Issues e PRs são bem-vindos, principalmente:

- comparações que faltam (`references/architecture-comparisons.md`);
- casos em que o gate **errou** — aprovou complexidade desnecessária, ou barrou escalada legítima.
  Esses são os mais valiosos: abra uma issue com o pedido original e a resposta que saiu.

Regra da casa, válida também para a skill: mudança precisa provar que merece existir.

## Licença

[MIT](LICENSE)
