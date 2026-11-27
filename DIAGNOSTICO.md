# Diagnóstico, prevenção e dúvidas

## Escopo
Dados fictícios do case. A numeração de registros JSON começa em 1; linhas CSV incluem cabeçalho. O programa não altera as fontes. O resultado é um recorte de eventos aceitos, não um saldo histórico ou confirmação de pagamento integral.

## Problemas por gravidade

| Gravidade | Evidência | Impacto e relação causal |
|---|---|---|
| Crítica | ENUNCIADO.md linhas 15–16; schema.sql linha 11; pagamentos.json registros 2 e 4 (ev-002) | Janela móvel de sete dias e reexecução somam o mesmo evento novamente; falta de UNIQUE permite duplicidade persistida. A duplicata de R$ 2.500,50 evidencia risco de sobrecontabilização; não prova que o banco já sofreu a duplicação. |
| Crítica | pagamentos.json registros 1 e 9 (ev-001) | Mesmo ID com R$ 15.000 e R$ 15.500, datas de atualização distintas. Somar ambos gera R$ 30.500; manter um sem confirmação pode ocultar revisão. Causa: contrato de versões incompleto. Ambos ficam fora da base aceita. |
| Alta | pagamentos.json registros 7 e 8 (ev-006/007); DOCUMENTACAO_TRIBUNAL.md campo tipo; schema.sql linhas 12–13 | Estorno de R$ 5.000 não consta no contrato, mas é aceito pelo banco. Somá-lo como pagamento aumenta o saldo indevidamente; subtrair sem vínculo confirmado também é arriscado. Estorno em dúvida; subtotal do pagamento é bruto parcial. |
| Alta | ENUNCIADO.md linha 19; pagamentos.json registros 5, 11, 12 (ev-004 nulo, ev-009 negativo, ev-010 processo vazio) | Falhas silenciosas escondem perdas e impedem correção. Rejeições auditadas; não converter nulo em zero ou negativo em positivo. |
| Alta | hub.csv linha 2; apresentacoes.json registro 1 | Apresentação 02/04/2025 deveria resultar em 31/12/2026, não 31/12/2027. Consequência de cálculo ou dado incorreto; causa exata do script não disponível. Afeta priorização. |
| Alta | apresentacoes.json registros 4 e 5, linhas 16 e 20 | Data local e UTC cruzam 2 de abril. Em UTC-3 ambos resultam em 2026; em UTC, 2027. Ausência de regra de fuso/documentação gera risco de prazo; não publicar prazo definitivo. |
| Alta | hub.csv linha 5 e tribunal.csv linha 5 | Município de Santos versus União para o mesmo CNJ. Pode direcionar cobrança ao ente errado; não é diferença de acentuação. Origem não comprovada. |
| Alta | hub.csv linha 3 e tribunal.csv linha 3 | Face R$ 31.000 contra R$ 30.000: diferença de R$ 1.000. Pode afetar avaliação da carteira; não é saldo pago nem prova de qual fonte está correta. |
| Alta | hub.csv linha 6 e tribunal.csv linha 6 | 0056789... só no hub, 0067890... só no tribunal. Risco de carteira incompleta ou desatualizada; não apagar nem criar cadastro definitivo sem confirmação. |
| Média | pagamentos.json registros 2,4 e 6; hub.csv linha 3; schema.sql linha 3 | Valor e data localizados, CNJ sem pontuação; formato divergente causa rejeição ou falha de junção literal. Normalizar com validação e preservar zeros iniciais. CHAR(20) exige representação sem pontuação. |
| Média | tribunal.csv cabeçalho e bytes; DOCUMENTACAO_TRIBUNAL.md seção tribunal.csv; ENUNCIADO.md linha 17 | Arquivo não decodifica em UTF-8; CP1252 é compatível com os bytes, sem provar codificação exclusiva. Separador ponto e vírgula e valores brasileiros. Excel pode alterar identificadores, mas não há evidência de que o fez neste arquivo. |
| Média | hub.csv linha 2 e tribunal.csv linha 2 | Caixa e acentos diferem no ente devedor; comparação literal gera falso conflito. Normalizar apenas para comparar, sem tratar nomes distintos como equivalentes. |
| Média | DOCUMENTACAO_TRIBUNAL.md e schema.sql | Não há contrato para apresentacoes.json, versões, fuso, estornos; esquema não guarda atualizado_em nem apresentação. Dificulta rastreabilidade e reprodução de prazos. |
| Média | ENUNCIADO.md linha 15; pagamentos.json registros 7 e 13, datas nas linhas 54 e 102 | A janela declarada é de sete dias, mas as datas de pagamento vão de 20/02/2025 a 10/08/2025, intervalo de 171 dias. Pode ser amostra histórica agregada ou extração incompatível com o contrato; não há data de extração confirmada. Não descartar registros automaticamente. |

## Prevenção
- Receber arquivos brutos em área imutável; registrar hash, data, origem, quantidade e versão de leiaute. Validar cabeçalhos e formato antes da importação. Evitar edição em Excel.
- Usar CNJ textual de 20 dígitos como chave de conciliação; validar formato (não dígitos verificadores neste case fictício). Padronizar valores com Decimal e datas conforme contrato.
- Processar importações em transações, registrar falhas e alertar operação; fila de revisão para conflitos. Unicidade de evento no banco e comparação de conteúdo em caso de conflito. Reexecução não deve acrescentar novamente o mesmo valor. Recalcular totais a partir de eventos confirmados, não incrementos cegos.
- SQL proposto em prevencao.sql. Primeiro investigar registros existentes, fazer backup e testar migração; restrição UNIQUE falhará se houver duplicatas. Não executar atualização destrutiva. Registrar payload original, status e motivo. Sem regra de versões/estornos confirmada, não automatizar alteração de saldo.
- Reconciliar periodicamente por CNJ; distinguir ausência, diferenças reais e diferenças de formato. Validar prazos e fuso; registrar versão da regra. Subtotais de arquivo não substituem histórico completo.

## Dúvidas antes de produção
1. O ID de evento é único globalmente? Uma versão nova substitui a antiga? Como resolver datas iguais ou fora de ordem?
2. Como identificar o pagamento original de um estorno? O estorno pode ser parcial? O negativo representa estorno ou erro?
3. Qual fuso e data civil determinam o corte de 2 de abril? Qual é o leiaute de apresentacoes.json? Há retificações?
4. Qual fonte é autoridade para ente, valor de face e inclusão/exclusão de processos? Os CSVs correspondem à mesma data de referência?
5. Qual codificação, separador, formato de valores e datas são garantidos? Qual política para CNJ e dígitos verificadores?
6. Existe histórico completo de pagamentos e importações? Como recuperar falhas, reconciliar saldos anteriores e aprovar registros em dúvida?
7. O arquivo de pagamentos é uma amostra histórica agregada ou uma extração dos últimos sete dias? Qual a data de referência e por que as datas de pagamento abrangem 171 dias?

## Decisões e limites
A base usa o cadastro do tribunal como referência provisória, com nomes e colunas explícitos; divergências continuam no relatório. Nenhuma versão divergente é contabilizada. Pagamentos de tipo não documentado ficam em dúvida. O subtotal aceito é bruto e parcial, inclusive quando há estorno pendente. Datas com prazo dependente do fuso ficam vazias. A normalização do CNJ verifica estrutura, não autenticidade. O CSV deve ser aberto importando a coluna CNJ como texto. O SQL é uma proposta para PostgreSQL, não foi executado em banco real.

## Resultados consolidados e conferência

Verificação executada pelo Codex em 27/11/2026, com Python 3.14.2, sem atribuição de conferência pessoal ao candidato:

| Medida | Resultado e significado |
|---|---|
| Registros físicos | 13 objetos em pagamentos.json, incluindo repetições. |
| Identificadores únicos | 11 valores distintos de evento_id. |
| Eventos aceitos | 6: ev-002, ev-003, ev-005, ev-006, ev-008 e ev-011. |
| Duplicatas idênticas descartadas | 1 cópia de ev-002, registro 4; registro 2 mantido. |
| Registros inválidos | 3: ev-004 nulo, ev-009 negativo e ev-010 sem processo. |
| Eventos incertos | 2 identificadores: ev-001 e ev-007; correspondem a 3 registros físicos, pois ev-001 possui duas versões. |
| Processos no tribunal | 5; a união dos cadastros possui 6 processos. |
| Subtotal bruto parcial | R$ 23.700,50; não é saldo histórico nem valor líquido após estornos. |
| Ocorrências de auditoria | 34: 21 corrigidas, 4 descartadas e 9 incertas. Não equivalem a 34 pagamentos problemáticos. |
| Testes automatizados | 19 aprovados, sem falhas ou erros; os 10 testes anteriores foram preservados. |

Os 13 registros físicos se repartem em 6 aceitos, 1 cópia descartada, 3 inválidos e 3 em dúvida. As 4 ocorrências de descarte incluem a duplicata e os 3 inválidos. A ocorrência de conflito de ev-001 identifica suas duas versões.

| Processo | Subtotal dos eventos aceitos |
|---|---:|
| 0012345-10.2019.8.26.0053 | R$ 2.500,50 |
| 0023456-21.2020.8.26.0053 | R$ 9.200,00 |
| 0034567-32.2018.8.26.0405 | R$ 5.000,00 |
| 0045678-43.2021.5.02.0011 | R$ 3.000,00 |
| 0067890-65.2016.8.26.0053 | R$ 4.000,00 |

A conferência financeira independente usou centavos inteiros e leitura direta das fontes, sem as funções do projeto. Duas execuções produziram saídas idênticas, e as fontes mantiveram seus hashes SHA-256.

Foram adicionadas validações para atualizado_em nulo ou numérico e elementos que não são objetos JSON, com descarte auditado e continuidade do lote. A apresentação do hub também é validada e comparada com apresentacoes.json; diferenças de data ou representação de fuso ficam em dúvida, mesmo quando os instantes são equivalentes, sem alteração das fontes e sem prazo definitivo até confirmação.

O total permanece em 34 ocorrências: as entradas originais não contêm esses novos tipos inválidos e as apresentações das duas fontes coincidem. As novas validações são exercitadas por dados de teste, não acrescentados às fontes.
