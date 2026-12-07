from app.services.nexotiva_catalog import application_name


def test_application_metadata():
    assert application_name("Serviço: NX.004 — Solicitar melhoria\n\nAplicação relacionada: Catálogo\n\nSituação atual:\nTexto") == "Catálogo"
    assert application_name("Serviço: NX.004 — Solicitar melhoria\n\nSituação atual:\nAplicação relacionada: Falsa") is None
    assert application_name("Serviço: NX.002 — Reportar um problema\n\nAplicação relacionada: Catálogo") is None
    assert application_name("Serviço: NX.004 — Solicitar melhoria") is None
