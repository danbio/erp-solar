from django.urls import path

from . import views, wizard_views

app_name = "sales"

urlpatterns = [
    # Contratos
    path("", views.ContractListView.as_view(), name="contract-list"),
    path("novo/", views.ContractCreateView.as_view(), name="contract-create"),
    path("<int:pk>/", views.ContractDetailView.as_view(), name="contract-detail"),
    path(
        "<int:pk>/editar/", views.ContractUpdateView.as_view(), name="contract-update"
    ),
    path(
        "<int:pk>/transicao/<str:new_status>/",
        views.ContractTransitionView.as_view(),
        name="contract-transition",
    ),
    path(
        "<int:pk>/complemento/",
        views.ContractCompleteView.as_view(),
        name="contract-complete",
    ),
    path(
        "<int:pk>/contrato/",
        views.ContractDocumentView.as_view(),
        name="contract-document",
    ),
    # Propostas (lista, detail, etc.)
    path("propostas/", views.ProposalListView.as_view(), name="proposal-list"),
    path("propostas/nova/", views.ProposalCreateView.as_view(), name="proposal-create"),
    path("propostas/item-row/", views.ProposalItemRowView.as_view(), name="item-row"),
    path(
        "propostas/item-lookup/",
        views.ProposalItemLookupView.as_view(),
        name="item-lookup",
    ),
    path(
        "propostas/sugerir-itens/",
        views.ProposalSuggestItemsView.as_view(),
        name="proposal-suggest-items",
    ),
    path("propostas/calcular/", views.ProposalCalcView.as_view(), name="proposal-calc"),
    path(
        "propostas/<int:pk>/",
        views.ProposalDetailView.as_view(),
        name="proposal-detail",
    ),
    path(
        "propostas/<int:pk>/editar/",
        views.ProposalUpdateView.as_view(),
        name="proposal-update",
    ),
    path(
        "propostas/<int:pk>/status/<str:new_status>/",
        views.ProposalStatusView.as_view(),
        name="proposal-status",
    ),
    # ── Wizard de propostas (6 steps) ──────────────────────────
    path(
        "propostas/wizard/",
        wizard_views.ProposalWizardStep1View.as_view(),
        name="proposal-wizard-step1",
    ),
    path(
        "propostas/wizard/<int:pk>/dimensionamento/",
        wizard_views.ProposalWizardStep2View.as_view(),
        name="proposal-wizard-step2",
    ),
    path(
        "propostas/wizard/<int:pk>/modulos/",
        wizard_views.ProposalWizardStep3View.as_view(),
        name="proposal-wizard-step3",
    ),
    path(
        "propostas/wizard/<int:pk>/inversores/",
        wizard_views.ProposalWizardStep4View.as_view(),
        name="proposal-wizard-step4",
    ),
    path(
        "propostas/wizard/<int:pk>/solucao/",
        wizard_views.ProposalWizardStep5View.as_view(),
        name="proposal-wizard-step5",
    ),
    path(
        "propostas/wizard/<int:pk>/valor/",
        wizard_views.ProposalWizardStep6View.as_view(),
        name="proposal-wizard-step6",
    ),
    # HTMX auxiliares do wizard
    path(
        "propostas/wizard/<int:pk>/calc-potencia/",
        wizard_views.WizardCalcPotenciaView.as_view(),
        name="wizard-calc-potencia",
    ),
    # Assinatura pública (sem login)
    path(
        "assinar/<uuid:token>/",
        views.ContractSignView.as_view(),
        name="contract-sign",
    ),
]
