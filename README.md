# Unit Economics e Ficha Técnica (BOM): Estética Automotiva

Banco relacional em SQLite e painel em Streamlit para apurar DRE unitária, custo fracionado de insumos por Ficha Técnica (*Bill of Materials*, BOM) e margem por hora produtiva em uma operação de 8 serviços e 42 insumos.

## Estrutura do projeto

- `setup_db.py`: cria o banco SQLite (`unit_economics.db`) com `PRAGMA foreign_keys = ON`, restrições `CHECK` e carga inicial de parâmetros, insumos, serviços e fichas técnicas.
- `app_dre.py`: calcula a DRE unitária e a margem por hora (`calcular_unit_economics`) e renderiza os gráficos em Plotly e a tabela consolidada no Streamlit.
- `test_unit_economics.py`: validação automatizada de integridade referencial, auto-criação do banco e fechamento contábil.
- `requirements.txt`: dependências (`streamlit`, `pandas`, `plotly`).

## Modelagem de dados (`unit_economics.db`)

Quatro tabelas sustentam o cálculo sem duplicidade de regras:

1. **`insumos_estetica`**: 42 itens com preço da embalagem e rendimento (`tamanho_embalagem` em ml, grama ou unidade inteira).
2. **`catalogo_servicos`**: 8 serviços com preço de venda e tempo estimado em horas (`tempo_estimado_horas`).
3. **`ficha_tecnica_servico`**: relação N:N com chave primária composta `(id_servico, id_produto)` e quantidade exata consumida por serviço.
4. **`parametros`**: premissas operacionais desacopladas do código (Simples Nacional Anexo III com DAS de 6%, salário fixo de R$ 1.800, 191 h contratadas/mês, 75% de ocupação esperada, encargos CLT fator `1.33`, comissão de 10% sobre margem antes da mão de obra e DSR fator `1.17`).

## Lógica de cálculo

Para cada serviço:

- **Insumos (CPV direto):** `SUM((preco_embalagem / tamanho_embalagem) * quantidade_utilizada)`
- **Imposto (DAS):** `preco_venda * das_pct` (6%)
- **Mão de obra fixa rateada:** `(salario_fixo * encargos_fator / (horas_contratadas_mes * ocupacao_esperada)) * tempo_estimado_horas`
- **Comissão + reflexos:** `comissao_pct * (preco_venda - DAS - insumos) * dsr_fator * encargos_fator`
- **Margem líquida:** `preco_venda - DAS - insumos - (mo_fixa + mo_comissao)`
- **Margem por hora:** `margem_liquida / tempo_estimado_horas`

Como a mão de obra fixa entra rateada pela ocupação esperada (75%), a métrica final representa margem de capacidade produtiva, e não margem de contribuição pura.

## Resultados do cenário base

| Serviço | Preço | Margem (%) | Margem (R$) | Margem / Hora |
| :--- | ---: | ---: | ---: | ---: |
| Lavagem Técnica Detalhada | R$ 180 | 26,7% | R$ 48 | R$ 24/h |
| Polimento Técnico + Vitrificação Pintura | R$ 2.800 | 37,6% | R$ 1.054 | R$ 75/h |
| Instalação PPF Frontal | R$ 4.500 | 59,1% | R$ 2.661 | R$ 166/h |

Nos 8 serviços cadastrados, apenas a **Lavagem Técnica Detalhada** fica abaixo da meta mínima configurada de 30%.

## Como executar

```bash
pip install -r requirements.txt
streamlit run app_dre.py
```

O arquivo `unit_economics.db` é gerado automaticamente na primeira execução caso não exista no diretório.

## Validação

```bash
python test_unit_economics.py
```
