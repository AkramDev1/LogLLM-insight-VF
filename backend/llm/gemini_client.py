import os
import json
import google.generativeai as genai
from typing import Optional

genai.configure(api_key=os.getenv("GEMINI_API_KEY", ""))

_model = genai.GenerativeModel("gemini-1.5-flash")

SYSTEM_PROMPT = """Tu es un expert en cybersécurité et analyse des logs système.
Analyse les logs suspects fournis et génère un rapport d'incident structuré.
Réponds UNIQUEMENT en JSON valide, sans texte avant ou après, sans balises markdown.
Structure exacte requise :
{
  "type_incident": "string",
  "severite": "Basse|Moyenne|Haute|Critique",
  "cause_probable": "string (2-3 phrases)",
  "logs_suspects": ["ligne1", "ligne2"],
  "actions": ["action1", "action2", "action3"]
}"""

def generate_incident_report(
    anomaly_score: float,
    template: str,
    raw_logs: list[str],
    rag_context: Optional[str] = None
) -> dict:
    """
    Génère un rapport d'incident via Gemini Flash.
    Les logs sont anonymisés avant envoi.
    """
    from backend.preprocessing.cleaner import anonymize_log_line

    # Anonymisation
    anon_logs = [anonymize_log_line(line) for line in raw_logs[:10]]
    logs_text = "\n".join(anon_logs)

    # Construction du prompt
    context_section = f"\n\nContexte RAG :\n{rag_context}" if rag_context else ""

    user_prompt = f"""Score d'anomalie : {anomaly_score:.3f}
Template Drain3 détecté : {template}
{context_section}

Logs suspects (anonymisés) :
{logs_text}

Génère le rapport JSON."""

    try:
        response = _model.generate_content(
            f"{SYSTEM_PROMPT}\n\n{user_prompt}",
            generation_config=genai.types.GenerationConfig(
                temperature=0.2,
                max_output_tokens=1000,
            )
        )
        text = response.text.strip()
        # Nettoyage des balises markdown si présentes
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except json.JSONDecodeError as e:
        return {
            "type_incident": "Erreur parsing",
            "severite": "Inconnue",
            "cause_probable": f"Réponse LLM non parseable : {str(e)}",
            "logs_suspects": anon_logs[:3],
            "actions": ["Vérifier manuellement les logs"]
        }
    except Exception as e:
        return {
            "type_incident": "Erreur API",
            "severite": "Inconnue",
            "cause_probable": str(e),
            "logs_suspects": [],
            "actions": ["Vérifier la clé API Gemini"]
        }