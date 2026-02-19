# Regras de Negócio — ERP Solar (Optimus)

## Glossário do domínio

| Termo em código          | Significado no negócio                                                |
| ------------------------ | --------------------------------------------------------------------- |
| `lead`                   | Pessoa ou empresa que demonstrou interesse em energia solar            |
| `lead_source`            | Canal de origem do lead (indicação, site, campanha, feira)             |
| `opportunity`            | Lead qualificado com potencial real de venda                          |
| `proposal`               | Proposta técnico-comercial enviada ao cliente                         |
| `contract`               | Contrato assinado vinculando cliente e empresa                        |
| `site_survey`            | Vistoria técnica presencial no local de instalação                    |
| `engineering_project`    | Projeto de dimensionamento do sistema fotovoltaico                    |
| `homologation`           | Processo de aprovação junto à concessionária de energia               |
| `invoice`                | Documento de cobrança (fatura/boleto) emitido para o cliente          |
| `payment_entry`          | Registro do pagamento da entrada obrigatória                          |
| `payment_entry_status`   | Estado do pagamento: `pending`, `confirmed`, `failed`, `reversed`     |
| `work_order`             | Ordem de serviço para execução da instalação                          |
| `ready_to_install`       | Status que habilita início da instalação (requer entrada paga)        |
| `commissioning`          | Comissionamento: testes e ativação do sistema após instalação         |
| `ticket`                 | Chamado de suporte técnico ou solicitação do cliente                   |
| `maintenance_plan`       | Plano de manutenção preventiva do sistema instalado                   |
| `generation_reading`     | Leitura de geração de energia (kWh) para monitoramento                |

---

## Personas e permissões

| Papel (`User.role`) | Descrição                     | Acesso principal                                      |
| -------------------- | ----------------------------- | ----------------------------------------------------- |
| `admin`              | Administrador do sistema      | Acesso total, configuração, gestão de usuários          |
| `manager`            | Gerente de operações          | Dashboards, relatórios, aprovações, visão de todos apps |
| `sales`              | Consultor comercial           | CRM, vendas, propostas, contratos                       |
| `engineer`           | Engenheiro de projeto         | Engenharia, vistoria, dimensionamento, homologação      |
| `installer`          | Técnico instalador            | Ordens de serviço, checklists, comissionamento          |
| `support`            | Atendente de suporte          | Chamados, manutenção, leituras de geração               |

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

| KPI                          | Cálculo                                        |
| ---------------------------- | ---------------------------------------------- |
| Taxa de conversão            | (Contracts / Leads) × 100                      |
| Tempo médio de venda         | Média(data_contrato - data_lead)               |
| Prazo de engenharia          | Média(data_ready_to_install - data_won)         |
| Prazo de instalação          | Média(data_installed - data_ready_to_install)   |
| Inadimplência de entrada     | (PaymentEntry.failed + reversed) / total × 100 |
| SLA de suporte               | Tickets resolvidos dentro do prazo / total × 100|
| Geração média mensal         | Média(GenerationReading.kwh) por sistema        |
