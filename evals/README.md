# Evaluation protocol / Protocolo de avaliação

The cases in [cases.json](cases.json) are synthetic, not customer or production data.

1. Start a clean session of the target model with only the selected skill installed.
2. Give the case prompt verbatim. Retain the exact model/version and output.
3. Score 1 if the expected behavior is satisfied and the failure condition is absent; otherwise 0. Mark ambiguous cases separately rather than forcing a pass.
4. Record the model, run date, skill commit, case ID, score and rationale.
5. Repeat without the skill for a baseline comparison; report each condition separately.

The original skill-specific regression notes are preserved under each skill's `tests/`. This new cross-skill rubric has **not** yet been executed against a model. Static verification and installer tests do not establish model accuracy.

Em português: execute os mesmos prompts em sessão limpa, registre modelo e versão, compare com/sem a skill e só publique resultados realmente observados. Não use exemplos com dados de terceiros ou segredos.
