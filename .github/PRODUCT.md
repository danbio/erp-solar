# Regras de Negócio — ERP Solar (Optimus)

## Glossário do domínio

| Termo em código        | Significado no negócio                                            |
| ---------------------- | ----------------------------------------------------------------- |
| `lead`                 | Pessoa ou empresa que demonstrou interesse em energia solar       |
| `lead_source`          | Canal de origem do lead (indicação, site, campanha, feira)        |
| `opportunity`          | Lead qualificado com potencial real de venda                      |
| `proposal`             | Proposta técnico-comercial enviada ao cliente                     |
| `contract`             | Contrato assinado vinculando cliente e empresa                    |
| `site_survey`          | Vistoria técnica presencial no local de instalação                |
| `engineering_project`  | Projeto de dimensionamento do sistema fotovoltaico                |
| `homologation`         | Processo de aprovação junto à concessionária de energia           |
| `invoice`              | Documento de cobrança (fatura/boleto) emitido para o cliente      |
| `payment_entry`        | Registro do pagamento da entrada obrigatória                      |
| `payment_entry_status` | Estado do pagamento: `pending`, `confirmed`, `failed`, `reversed` |
| `work_order`           | Ordem de serviço para execução da instalação                      |
| `ready_to_install`     | Status que habilita início da instalação (requer entrada paga)    |
| `commissioning`        | Comissionamento: testes e ativação do sistema após instalação     |
| `ticket`               | Chamado de suporte técnico ou solicitação do cliente              |
| `maintenance_plan`     | Plano de manutenção preventiva do sistema instalado               |
| `generation_reading`   | Leitura de geração de energia (kWh) para monitoramento            |
| `supplier`             | Fornecedor de equipamentos (Intelbras, Soollar, etc.)             |
| `product`              | Item do catálogo de produtos (painel, inversor, estrutura)        |
| `solar_config`         | Configurações dinâmicas do sistema (tarifa, HSP, markup, taxas)   |
| `sizing`               | Dimensionamento: cálculo de kWh → kWp → quantidade de módulos     |
| `rwp`                  | Reais por Watt-pico (R$/Wp) — métrica de precificação do setor    |
| `hsp`                  | Horas de Sol Pleno — irradiação média diária da região            |
| `payback`              | Tempo de retorno do investimento em meses                         |

---

## Modelo de negócio — Revenda multi-fornecedor

### Separação de pagamentos

A Optimus opera como **revenda de equipamentos solares**. O fluxo financeiro é dividido:

| Componente                                                        | Quem recebe                           | Como o cliente paga                                             |
| ----------------------------------------------------------------- | ------------------------------------- | --------------------------------------------------------------- |
| **Equipamentos** (painéis, inversor, estrutura, cabos)            | Fornecedor (Intelbras, Soollar, etc.) | Via plataforma do fornecedor (boleto, cartão, financiamento BV) |
| **Serviços** (instalação, frete, projeto elétrico, monitoramento) | Optimus                               | Entrada + parcelas no cartão, ou à vista                        |

> **Importante**: a proposta ao cliente apresenta um **valor único consolidado** (equipamentos + serviços), mas internamente o ERP rastreia as duas parcelas separadamente.

### Fornecedores

- A empresa trabalha com **múltiplos fornecedores** (Intelbras, Soollar, e outros).
- Cada fornecedor tem seu próprio catálogo de produtos e preços.
- **Futuro**: sincronização automática de catálogo via API dos fornecedores.
- O ERP é a ferramenta que **agrega todos os fornecedores** em uma experiência unificada para o vendedor.

---

## Personas e permissões

| Papel (`User.role`) | Descrição                | Acesso principal                                        |
| ------------------- | ------------------------ | ------------------------------------------------------- |
| `admin`             | Administrador do sistema | Acesso total, configuração, gestão de usuários          |
| `manager`           | Gerente de operações     | Dashboards, relatórios, aprovações, visão de todos apps |
| `sales`             | Consultor comercial      | CRM, vendas, propostas, contratos                       |
| `engineer`          | Engenheiro de projeto    | Engenharia, vistoria, dimensionamento, homologação      |
| `installer`         | Técnico instalador       | Ordens de serviço, checklists, comissionamento          |
| `support`           | Atendente de suporte     | Chamados, manutenção, leituras de geração               |

### Regras de acesso

- Cada papel vê apenas os módulos relevantes na navegação.
- `admin` e `manager` podem visualizar qualquer módulo.
- Ações destrutivas (excluir lead, cancelar contrato) exigem confirmação (`hx-confirm`).
- Transições de status críticas (ex: `Invoiced → ReadyToInstall`) exigem permissão explícita.

---

## Fluxo do negócio detalhado

### 1. Captação (CRM)

1. Lead é criado manualmente ou capturado automaticamente (futuro: webhook).
2. Comercial qualifica o lead: interesse real? Consumo mínimo? Localidade viável?
3. Lead qualificado → cria `Opportunity`.

**Campos obrigatórios do Lead:** nome, telefone, cidade, fonte de origem.
**Campos opcionais:** email, endereço, consumo médio mensal (kWh), observações.

### 2. Vendas

1. A partir da `Opportunity`, comercial gera `Proposal` com:
   - Potência do sistema (kWp)
   - Valor total
   - Condições de pagamento (entrada + parcelas)
   - Prazo estimado de instalação
2. Proposta enviada ao cliente → status `ProposalSent`.
3. Cliente aceita → gera `Contract` → status `Won`.
4. Contrato assinado vincula cliente, proposta e condições financeiras.

**Regra:** uma `Opportunity` pode ter várias `Proposals` (revisões). Apenas uma vira `Contract`.

### 2.1 Dimensionamento fotovoltaico

O sistema suporta **dois caminhos** na mesma tela (híbrido):

- **Caminho automático**: vendedor insere gasto mensal (R$) → sistema consulta tarifa → calcula consumo (kWh) → sugere potência (kWp) → sugere kit.
- **Caminho manual**: vendedor insere potência (kWp) diretamente → sistema calcula geração estimada e payback.

**Fórmulas:**

```
consumo_kwh = (gasto_mensal - taxa_disponibilidade) / tarifa_kwh
kwp_necessario = consumo_kwh / (HSP × 30 × (1 - fator_perda))
geracao_estimada = kWp × HSP × 30 × (1 - fator_perda)
economia_mensal = geracao_estimada × tarifa_kwh
payback_meses = valor_total / economia_mensal
```

**Parâmetros configuráveis** (via `SolarConfig`, editável pelo admin):

| Parâmetro              | Exemplo (Gurupi/TO) | Descrição                             |
| ---------------------- | ------------------- | ------------------------------------- |
| `tarifa_kwh`           | R$ 0,85             | Tarifa da distribuidora (Energisa TO) |
| `taxa_disponibilidade` | R$ 50,00            | Custo mínimo da conta de luz          |
| `hsp`                  | 5.2                 | Horas de Sol Pleno da região          |
| `fator_perda`          | 0.20                | Perdas do sistema (20%)               |
| `oversizing_inversor`  | 1.2                 | Fator de oversizing do inversor       |

**Sugestão automática de kit:**

1. Sistema seleciona painel ativo com maior potência → calcula quantidade: `ceil(kWp × 1000 / potencia_painel_w)`.
2. Calcula potência DC total → sugere inversor: `potência ≥ DC / oversizing_factor`.
3. Adiciona estrutura de fixação na proporção 1:1 com módulos.
4. Vendedor pode remover sugestão e personalizar livremente.

### 2.2 Precificação e composição de preço

**Estrutura de custos:**

```
custo_equipamentos = Σ(produto.preco_custo × quantidade)
custo_servicos = mao_de_obra + frete + projeto_eletrico + outros
valor_total = (custo_equipamentos × (1 + markup)) + custo_servicos
valor_avista = valor_total × (1 - desconto_avista_pct)
```

**Trava de segurança (R$/Wp mínimo):**

- Se `valor_avista / (kWp × 1000) < rwp_minimo`, a proposta entra em status `awaiting_approval`.
- Vendedor **não pode enviar** nem gerar resumo até aprovação do gerente.

**Catálogo de produtos:**

- Produtos cadastrados por fornecedor (`Supplier`), com preço de custo e venda sugerido.
- Vendedor seleciona itens do catálogo ou insere manualmente.
- Futuro: sincronização automática via API dos fornecedores.

**Parâmetros de precificação** (via `SolarConfig`):

| Parâmetro             | Exemplo    | Descrição                          |
| --------------------- | ---------- | ---------------------------------- |
| `markup_padrao`       | 0.30 (30%) | Margem padrão sobre equipamentos   |
| `mao_de_obra_por_kwp` | R$ 500/kWp | Custo de MO de instalação          |
| `desconto_avista_pct` | 0.07 (7%)  | Desconto para pagamento à vista    |
| `rwp_minimo`          | R$ 3,50/Wp | Piso de preço (trava de segurança) |

### 2.3 Formas de pagamento

A proposta apresenta **três modalidades** ao cliente:

1. **À vista**: valor com desconto (boleto/PIX).
2. **Financiamento bancário** (ex: BV): carência de 90 dias, 12 a 60 parcelas.
3. **Entrada + cartão de crédito**: entrada fixa + até 21 parcelas com juros.

**Tabelas de parcelas**: calculadas automaticamente com base nas taxas configuradas em `SolarConfig`.

### 2.4 Saídas da proposta

| Saída                      | Descrição                                                       | Implementação                        |
| -------------------------- | --------------------------------------------------------------- | ------------------------------------ |
| **Resumo WhatsApp**        | Texto formatado para copiar e enviar (modelo padrão da empresa) | Botão "Copiar resumo" na proposta    |
| **PDF profissional**       | Documento completo com dados técnicos, payback, termo de aceite | WeasyPrint (HTML→PDF server-side)    |
| **Link de aceite digital** | Cliente assina digitalmente via link público com token UUID     | Já implementado (`ContractSignView`) |

### 2.5 Fluxo de status da proposta

```
DRAFT ──► AWAITING_APPROVAL ──► (gerente aprova) ──► DRAFT
  │                                                     │
  └──────────────────────────────────────────────────────┘
  │
  └──► SENT ──► ACCEPTED ──► Cria Contract automaticamente
         │
         ├──► REJECTED
         └──► EXPIRED (automático via valid_until)
```

`AWAITING_APPROVAL`: ativado automaticamente quando R$/Wp < mínimo configurado.

### 3. Engenharia

1. Após `Won`, inicia `SiteSurvey` (vistoria técnica).
2. Engenheiro coleta: área disponível, tipo de telhado, orientação, sombreamento, padrão de energia.
3. Dados da vistoria alimentam `EngineeringProject` (dimensionamento final).
4. Engenheiro submete `HomologationRequest` à concessionária.
5. Status passa para `Engineering`.

**Regra:** vistoria reprova → notifica comercial para renegociar ou cancelar.

### 4. Faturamento (GATE FINANCEIRO)

1. Após documentação de engenharia mínima, emite-se `Invoice` para entrada.
2. Status: `Invoiced`.
3. Pagamento processado via gateway (Mercado Pago).
4. Webhook recebe notificação → atualiza `PaymentEntry`:
   - `pending` → aguardando confirmação
   - `confirmed` → entrada paga ✓
   - `failed` → pagamento negado
   - `reversed` → estorno/chargeback

### GATE OBRIGATÓRIO

```
╔══════════════════════════════════════════════════════════════╗
║  Invoiced → ReadyToInstall                                   ║
║                                                              ║
║  CONDIÇÃO: payment_entry_status == "confirmed"               ║
║                                                              ║
║  SEM CONFIRMAÇÃO:                                            ║
║  ❌ Não criar WorkOrder                                      ║
║  ❌ Não agendar instalação                                   ║
║  ❌ Não alocar equipe/materiais                              ║
║                                                              ║
║  COM CONFIRMAÇÃO:                                            ║
║  ✅ Criar WorkOrder                                          ║
║  ✅ Agendar instalação                                       ║
║  ✅ Alocar equipe e materiais                                ║
╚══════════════════════════════════════════════════════════════╝
```

### 5. Instalação

1. `WorkOrder` criada com: equipe, materiais, data agendada, endereço.
2. Técnicos executam instalação seguindo checklist (ex: fixação de estrutura, cabeamento, inversor, módulos).
3. Após execução, preenche-se `CommissioningReport`: testes elétricos, fotos, medições.
4. Status: `Installed`.

**Regra:** `WorkOrder` só existe se `payment_entry_status = confirmed`.

### 6. Pós-venda / O&M

1. Sistema instalado → ativa `OMActive`.
2. Cliente pode abrir `Ticket` para suporte técnico.
3. `MaintenancePlan` agenda manutenções preventivas periódicas.
4. `GenerationReading` monitora produção de energia (kWh/mês).

**SLAs de suporte:**

- Urgente (sistema parado): resposta em 4h, resolução em 24h.
- Normal (dúvida, ajuste): resposta em 24h, resolução em 72h.
- Manutenção preventiva: conforme plano (trimestral/semestral).

---

## Regras de integridade

1. **Lead não pode ser excluído** se tiver `Opportunity` vinculada → apenas inativar.
2. **Opportunity não pode ser excluída** se tiver `Contract` → apenas cancelar.
3. **Contract cancelado** deve registrar motivo e data no log de auditoria.
4. **Invoice não pode ser editada** após status `confirmed` no pagamento.
5. **WorkOrder não pode ser criada** sem `PaymentEntry.status = confirmed`.
6. **Webhook de pagamento** deve validar assinatura e usar chave de idempotência.
7. **Toda transição de status** registra: `quem`, `quando`, `de_status`, `para_status`, `motivo`.

---

## Métricas e KPIs (Dashboard)

| KPI                      | Cálculo                                          |
| ------------------------ | ------------------------------------------------ |
| Taxa de conversão        | (Contracts / Leads) × 100                        |
| Tempo médio de venda     | Média(data_contrato - data_lead)                 |
| Prazo de engenharia      | Média(data_ready_to_install - data_won)          |
| Prazo de instalação      | Média(data_installed - data_ready_to_install)    |
| Inadimplência de entrada | (PaymentEntry.failed + reversed) / total × 100   |
| SLA de suporte           | Tickets resolvidos dentro do prazo / total × 100 |
| Geração média mensal     | Média(GenerationReading.kwh) por sistema         |
