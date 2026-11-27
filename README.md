# BZR Group — Desafio Técnico Python Júnior

O case apresenta inconsistências na importação de pagamentos e na comparação de precatórios entre tribunal e hub. A solução lê os arquivos recebidos, normaliza os dados, separa registros inválidos ou incertos e produz subtotais e uma conciliação rastreável, preservando as fontes.

## Abordagem de desenvolvimento

Iniciei a solução pela leitura dos arquivos JSON e pela lógica de identificação de duplicidades, utilizando funções, listas, dicionários e condicionais. Participei da escolha de bibliotecas nativas, incluindo `json` e `Decimal`, e da construção progressiva da lógica inicial. A implementação evoluiu com assistência de ChatGPT e Codex nas validações adicionais, nos testes e na documentação.

## Funcionalidades e tecnologias

**Funcionalidades:** tratamento de duplicatas e conflitos, validação de valores e datas, cálculo de prazos e comparação dos cadastros com relatório de auditoria.

**Tecnologias:** Python e bibliotecas nativas, incluindo `csv`, `json`, `decimal`, `datetime`, `pathlib` e `unittest`.

## Estrutura

```text
main.py                    # leitura, tratamento, conciliação e exportação
test_main.py               # testes com unittest
dados/                     # quatro arquivos originais de entrada
resultados/                # saídas reproduzíveis do programa
DIAGNOSTICO.md             # evidências, impactos, prevenção e dúvidas
prevencao.sql              # proposta de prevenção para PostgreSQL
schema.sql                 # esquema original fornecido
ENUNCIADO.md               # requisitos originais
DOCUMENTACAO_TRIBUNAL.md   # leiaute recebido
.gitignore
```

## Execução

Python **3.10 ou superior**, sem dependências externas. Execute no diretório que contém este README e `main.py`, a raiz do repositório:

```sh
python main.py
python -m unittest -v
```

Não é necessário instalar pacotes nem configurar banco de dados. A reexecução sobrescreve as saídas, sem acumular valores de execuções anteriores. Os arquivos de `dados/` são somente lidos.

## Saídas em `resultados/`

| Arquivo | Conteúdo |
|---|---|
| `pagamentos_tratados.csv` | Eventos aceitos, com CNJ e valores normalizados. |
| `base_tratada.csv` | Cadastro do tribunal como referência provisória, prazos e subtotais por processo. |
| `conciliacao.csv` | Comparação de cadastros, valores de face e prazos, incluindo processos ausentes. |
| `auditoria.json` | Fonte, registro ou CNJ, decisão, motivo e valores de origem/corrigidos. |

Ao abrir CSV em planilha, importe a coluna do processo como texto para preservar zeros iniciais.

## Resultados verificados

Resultados verificados pelo Codex e conferidos pessoalmente em um clone independente do GitHub em **27/11/2026**, com **Python 3.14.2**:

| Medida | Resultado |
|---|---:|
| Registros físicos em `pagamentos.json` | 13 |
| Identificadores únicos | 11 |
| Eventos aceitos | 6 |
| Cópias idênticas descartadas | 1 |
| Eventos inválidos | 3 |
| Identificadores em dúvida | 2 |
| Processos no cadastro do tribunal | 5 |
| Ocorrências de auditoria | 34 |
| Subtotal bruto parcial aceito | R$ 23.700,50 |
| Testes aprovados / falhas / erros | 19 / 0 / 0 |

Na validação pessoal, foram gerados os quatro arquivos de saída, conferidos os seis pagamentos aceitos e comparados os hashes SHA-256 dos resultados entre reexecuções, sem diferenças. Com apoio do Codex, os valores também foram conferidos separadamente em centavos inteiros, sem usar as funções do projeto, e a preservação das fontes foi verificada por SHA-256. As novas validações não acrescentam ocorrências nesta amostra, pois não há tipos inválidos em `atualizado_em` nem divergências entre as apresentações informadas nas duas fontes.

## Decisões e limites

- Dinheiro é tratado com `Decimal`, sem arredondar silenciosamente frações de centavo. CNJs são textos de 20 dígitos; a estrutura é validada, mas os dígitos verificadores não são conferidos neste case fictício.
- Duplicatas idênticas são descartadas. As duas versões divergentes de `ev-001` ficam fora da contabilização; a atualização mais recente não é escolhida sem contrato de substituição.
- O estorno `ev-007` fica em dúvida, sem subtração automática. **O subtotal não representa saldo histórico definitivo nem pagamento líquido após estornos.**
- O corte de 2 de abril é inclusivo, conforme o enunciado. UTC−3 é uma hipótese de comparação; prazos dependentes do fuso de negócio ficam vazios.
- A apresentação do hub é validada e comparada com `apresentacoes.json`. Diferenças de data ou representação de fuso são auditadas e deixam o prazo definitivo vazio, sem substituir as fontes.
- A leitura CP1252 e o separador `;` do tribunal correspondem aos bytes recebidos, apesar da documentação indicar UTF-8 e vírgula. Mudanças de leiaute exigem revisão.
- A repetibilidade comprovada é do processamento em arquivos. Não há importação em banco, gravação atômica das quatro saídas ou validação de todo possível leiaute externo.

Consulte [DIAGNOSTICO.md](DIAGNOSTICO.md) para evidências, impactos, perguntas e prevenção. [prevencao.sql](prevencao.sql) é uma proposta analisada estaticamente, **não executada em PostgreSQL**. Os dados são fictícios.

## Uso de inteligência artificial

Minha contribuição inicial envolveu a leitura de JSON, a identificação de duplicidades e a escolha de bibliotecas nativas, com construção progressiva da lógica. Utilizei ChatGPT e Codex como ferramentas de apoio à interpretação do desafio e à evolução da implementação, incluindo validações adicionais, revisão do código, documentação e testes automatizados.

Para verificar a solução produzida com auxílio de IA, realizei pessoalmente a clonagem do repositório publicado, a execução do programa Python e dos testes automatizados, além da conferência dos arquivos de saída.

Também executei novamente o processamento e comparei os hashes SHA-256 dos resultados, verificando a consistência das saídas entre execuções.

As verificações automatizadas realizadas com apoio do Codex incluíram a conferência financeira independente, a preservação dos arquivos originais e a validação dos cenários de maior risco.

As decisões relacionadas a versões divergentes, estornos e fusos horários foram mantidas explicitamente documentadas, evitando assumir regras de negócio não confirmadas.
