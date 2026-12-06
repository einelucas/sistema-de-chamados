"""Compatibility with the current Nexotiva gateway's description format."""
import re

SERVICES = {
    "NX.001": "Solicitar acesso",
    "NX.002": "Reportar um problema",
    "NX.003": "Solicitar novo módulo",
    "NX.004": "Solicitar melhoria",
    "NX.005": "Tirar uma dúvida",
}
IMPACTS = (
    "Não impede minhas atividades",
    "Dificulta parcialmente minhas atividades",
    "Impede completamente minhas atividades",
    "Afeta toda a empresa",
)

def service_code(description: str) -> str | None:
    match = re.match(r"^Serviço: (NX\.00[1-5]) — ", description)
    return match.group(1) if match else None

def operational_impact(description: str) -> str | None:
    if service_code(description) != "NX.002":
        return None
    # The gateway emits separate paragraphs, with complementary details last.
    content = description.split("\n\nInformações complementares:", 1)[0]
    for paragraph in reversed(content.split("\n\n")):
        if paragraph.startswith("Impacto na operação: "):
            value = paragraph.removeprefix("Impacto na operação: ").strip().rstrip(".")
            return value if value in IMPACTS else None
    return None
