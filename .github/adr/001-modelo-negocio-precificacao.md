# ADR-001: Modelo de negócio, precificação e dimensionamento solar

**Status:** Aceito  
**Data:** 2026-02-22  
**Decisores:** Equipe Optimus + Especialista em processos

---

## Contexto

O ERP precisa modelar o processo completo de geração de propostas para sistemas fotovoltaicos. Decisões fundamentais sobre modelo de negócio, precificação e dimensionamento precisavam ser tomadas antes da implementação.

### Referências analisadas

- Propostas reais enviadas via WhatsApp (2 clientes diferentes)
- PDF de proposta detalhada gerada pela Plataforma Solar Intelbras (PROJ25081407933)
- Feedback de especialista em processos comerciais solares

---

## Decisões

### 1. Modelo de negócio: revenda multi-fornecedor com pagamento separado

**Decisão:** O cliente paga **separadamente** — equipamentos direto ao fornecedor, serviços à Optimus.

**Contexto:** A Optimus é revenda de equipamentos solares (Intelbras, Soollar, e outros). O fornecedor processa o pagamento dos equipamentos via sua própria plataforma (boleto, cartão, financiamento bancário). A Optimus cobra separadamente pelos serviços (instalação, frete, projeto elétrico, monitoramento).

**Consequências:**

- A proposta ao cliente mostra valor único consolidado, mas o ERP rastreia internamente as duas parcelas (equipamentos vs. serviços).
- O model `Proposal` precisa de campos separados para custo de equipamentos e custo de serviços.
- Cada fornecedor (`Supplier`) terá cadastro próprio com possibilidade futura de sincronização via API.

### 2. Catálogo de produtos multi-fornecedor

**Decisão:** Criar app `catalog` com models `Supplier` e `Product`.

**Alternativa descartada:** Manter itens de proposta como texto livre (sem catálogo).

**Justificativa:**

- A empresa trabalha com múltiplos fornecedores e precisa comparar preços e disponibilidade.
- Sugestão automática de kit depende de catálogo estruturado com potência e preço.
- Futuro: integração com APIs dos fornecedores para atualização automática de preços.

**Consequências:**

- `ProposalItem` ganha FK opcional para `Product` (permite item manual como fallback).
- Nova app `catalog` é criada entre `crm` e `sales` na cadeia de dependências.

### 3. Configurações dinâmicas (`SolarConfig`)

**Decisão:** Criar model singleton editável via Django Admin com todos os parâmetros de dimensionamento, precificação e financiamento.

**Alternativa descartada:** Hardcode de constantes no código ou em `.env`.

**Justificativa:**

- Tarifas de energia, HSP, e margens mudam com frequência e o gestor precisa atualizar sem deploy.
- O especialista em processos enfatizou: "o sistema deve permitir que você atualize as variáveis de mercado sem precisar mexer no código".

**Parâmetros incluídos:**

- Tarifas: `tarifa_kwh`, `taxa_disponibilidade`
- Técnicos: `hsp`, `fator_perda`, `oversizing_inversor`
- Precificação: `markup_padrao`, `mao_de_obra_por_kwp`, `desconto_avista_pct`, `rwp_minimo`
- Financiamento: `carencia_dias`, `taxa_mensal_financiamento`, `taxa_mensal_cartao`, `max_parcelas`
- Proposta: `validade_dias`

### 4. Dimensionamento híbrido (automático + manual)

**Decisão:** Suportar dois caminhos na mesma tela:

1. **Automático:** gasto mensal (R$) → kWh → kWp → kit sugerido
2. **Manual:** kWp direto → geração estimada e payback

**Justificativa:**

- O especialista definiu: "O vendedor insere o gasto em R$ → O sistema consulta a tarifa → Calcula o consumo (kWh) → Sugere a potência (kWp)" e "O vendedor insere direto a potência".
- O "Dashboard de Simulação" deve atualizar em tempo real via HTMX ao alterar quantidade de módulos.

**Implementação:** `SolarSizingService` como service layer em `catalog/services.py`.

### 5. Trava de segurança (R$/Wp mínimo)

**Decisão:** Se o preço final resulta em R$/Wp abaixo do limite configurado, a proposta entra em status `awaiting_approval` e o vendedor fica bloqueado de enviar ou gerar resumo.

**Justificativa:** "Trava de Segurança: Se o preço final resultar em um R$/Wp abaixo do limite definido pelo gestor, a proposta fica com status 'Aguardando Aprovação'" — feedback do especialista.

**Consequências:**

- Novo status `AWAITING_APPROVAL` no model `Proposal`.
- Apenas `admin` e `manager` podem aprovar propostas bloqueadas.

### 6. Saídas da proposta: WhatsApp + PDF

**Decisão:** Implementar duas saídas:

1. **Resumo WhatsApp:** botão "Copiar resumo" que gera texto formatado idêntico ao padrão atual da empresa.
2. **PDF profissional:** documento completo com dados técnicos, payback e termo de aceite (fase posterior).

**Formato do resumo WhatsApp** (baseado nas propostas reais):

```
Pré Projeto: {cliente}
Geração Pretendida: {kwh} kWh/mês
{qtd} MÓDULOS {potencia}W {modelo} + 1 INVERSOR {modelo_inversor}
Valor do Gerador Fotovoltaico com mão de obra de instalação,
frete, projeto elétrico... de R${valor_cheio} por {valor_avista} à vista
Formas de pagamento:
Valor à vista: R${valor_avista}
Simulação de Financiamento...
{tabela_parcelas}
Entrada de R${entrada} + até 21 parcelas no cartão
{tabela_parcelas_cartao}
```

### 7. Formas de pagamento padrão

**Decisão:** Três modalidades fixas, com tabelas calculadas automaticamente:

1. À vista (com desconto configurável)
2. Financiamento bancário (BV): carência 90 dias, 12 a 60 parcelas
3. Entrada + cartão de crédito: até 21 parcelas com juros

---

## Prioridade de implementação

1. `Supplier` + `Product` (catálogo) — base para tudo
2. `SolarConfig` — parâmetros do motor de cálculo
3. Refatorar `Proposal`/`ProposalItem` — vincular ao catálogo + campos de serviço e geração
4. `SolarSizingService` — cálculos kWh↔kWp, sugestão de kit
5. Dashboard de simulação (HTMX) — tela interativa
6. Saída WhatsApp (copiar resumo) — entrega de valor imediata
7. Trava de margem + aprovação gerente — governança
8. PDF profissional — fase posterior
9. Integração APIs fornecedores — fase posterior
