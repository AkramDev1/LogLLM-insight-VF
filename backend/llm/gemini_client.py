import os, json
import google.generativeai as genai
from typing import Optional

api_key = os.getenv("GEMINI_API_KEY", "")
if api_key:
    genai.configure(api_key=api_key)
    _model = genai.GenerativeModel("gemini-pro")
else:
    _model = None
    print("[GEMINI] ATTENTION: GEMINI_API_KEY non definie")

def generate_report(score, template, raw_logs, rag_context=None):
    if _model is None:
        return {
            "type_incident":  "Configuration manquante",
            "severite":       "Haute",
            "cause_probable": "Cle API Gemini non configuree dans .env",
            "logs_suspects":  raw_logs[:3],
            "actions":        ["Verifier le fichier .env", "Redemarrer le backend"]
        }

    try:
        from preprocessing.cleaner import anonymize_log_line
        anon = [anonymize_log_line(l) for l in raw_logs[:8]]
    except:
        anon = raw_logs[:8]

    logs_text = "\n".join(anon)
    ctx = f"Contexte:\n{rag_context}\n\n" if rag_context else ""

    prompt = f"""Tu es un expert en cybersecurite. Analyse ces logs et reponds UNIQUEMENT en JSON valide.

{ctx}Score anomalie: {score:.3f}
Template detecte: {template}

Logs suspects:
{logs_text}

Reponds avec ce JSON exact sans aucun texte avant ou apres:
{{
  "type_incident": "description courte du type attaque",
  "severite": "Critique",
  "cause_probable": "explication en 2-3 phrases",
  "logs_suspects": ["log1", "log2"],
  "actions": ["action1", "action2", "action3"]
}}"""

    try:
        response = _model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,
                max_output_tokens=600,
            )
        )
        text = response.text.strip()
        # Nettoyer les balises markdown
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        result = json.loads(text)

        # Valider les champs requis
        required = ["type_incident","severite","cause_probable","logs_suspects","actions"]
        for field in required:
            if field not in result:
                result[field] = "Non disponible"

        return result

    except json.JSONDecodeError as e:
        print(f"[GEMINI] JSON parse error: {e} | text: {text[:200]}")
        return {
            "type_incident":  "Anomalie HDFS detectee",
            "severite":       "Haute",
            "cause_probable": f"Anomalie detectee avec score {score:.3f}. Template: {template[:100]}",
            "logs_suspects":  anon[:3],
            "actions":        ["Verifier les logs HDFS", "Controler DataNode", "Analyser replication blocs"]
        }
    except Exception as e:
        print(f"[GEMINI] Erreur API: {e}")
        return {
            "type_incident":  "Anomalie systeme",
            "severite":       "Haute",
            "cause_probable": f"Score anormal detecte: {score:.3f}. Erreur LLM: {str(e)[:100]}",
            "logs_suspects":  anon[:3],
            "actions":        ["Investiguer manuellement", "Verifier connexion API", "Consulter logs backend"]
        }


