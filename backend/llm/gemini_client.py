import os
import json
import ollama
from typing import Optional

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

def generate_report(score, template, raw_logs, rag_context=None, attack_type=None):
    try:
        from preprocessing.cleaner import anonymize_log_line
        anon = [anonymize_log_line(l) for l in raw_logs[:8]]
    except:
        anon = raw_logs[:8]

    logs_text = "\n".join(anon)

    # Stage 2 classification hint from the XGBoost classifier (if available)
    classif_line = (
        f"- Classification automatique (XGBoost) : {attack_type}. "
        f"Prends cette categorie comme point de depart de ton analyse."
        if attack_type else
        "- Classification automatique (XGBoost) : non disponible."
    )

    # Advanced Prompt Construction
    prompt = f"""
### ROLE
Tu es un Expert Senior en Cybersecurite et Analyste SOC Niveau 3 specialise dans la surveillance des systemes distribues (HDFS/Hadoop).

### CONTEXTE TECHNIQUE
- Score d'anomalie actuel : {score:.3f} (Echelle: 0 a 1. Un score > 0.7 est critique).
- Template de log detecte : "{template}"
{classif_line}
- Contexte additionnel (RAG) : {rag_context if rag_context else "Aucun contexte specifique fourni."}

### DONNEES DE LOGS (Echantillon)
{logs_text}

### MISSION D'ANALYSE
1. **Identifier la menace** : Determine si les logs indiquent une erreur systeme, une mauvaise configuration, ou une tentative d'intrusion (ex: Brute force, Deni de Service, Escalade de privileges, Corruption de blocs).
2. **Interpreter la severite** : Ajuste la severite en fonction du score ({score:.3f}) et du contenu des logs.
3. **Hypothese de cause** : Formule une explication technique concise sur l'origine du probleme.
4. **Plan d'action** : Propose des etapes de remediation precises et immediates.

### CONTRAINTES DE SORTIE
- Reponds EXCLUSIVEMENT au format JSON.
- Langue : Francais.
- Ne fais aucune introduction ni conclusion.

### STRUCTURE JSON ATTENDUE
{{
  "type_incident": "Nom precis de l'incident",
  "severite": "Basse | Moyenne | Haute | Critique",
  "cause_probable": "Explication technique detaillee en 2 phrases",
  "logs_suspects": ["Extrait 1 pertinent", "Extrait 2 pertinent"],
  "actions": [
    "Etape de diagnostic",
    "Etape de mitigation",
    "Etape de resolution"
  ]
}}
"""

    try:
        response = ollama.generate(
            model=OLLAMA_MODEL,
            prompt=prompt,
            format="json",
            options={
                "temperature": 0.2, # Garder une temperature basse pour la precision technique
                "num_predict": 350, # Suffisant pour le JSON structure, garde la latence basse
                "top_p": 0.9
            }
        )
        
        text = response['response'].strip()
        result = json.loads(text)

        # Post-process : Validation des champs
        required = ["type_incident", "severite", "cause_probable", "logs_suspects", "actions"]
        for field in required:
            if field not in result:
                result[field] = "Information non generee"

        return result

    except Exception as e:
        print(f"[OLLAMA] Erreur: {e}")
        return {
            "type_incident": "Erreur d'analyse automatique",
            "severite": "Haute",
            "cause_probable": f"L'analyse locale a echoue. Score: {score:.3f}",
            "logs_suspects": anon[:2],
            "actions": ["Consulter manuellement les logs", "Redemarrer le service Ollama"]
        }

# import os, json
# import google.generativeai as genai
# from typing import Optional

# api_key = os.getenv("GEMINI_API_KEY", "")
# if api_key:
#     genai.configure(api_key=api_key)
#     _model = genai.GenerativeModel("gemini-3-flash-preview")
# else:
#     _model = None
#     print("[GEMINI] ATTENTION: GEMINI_API_KEY non definie")

# def generate_report(score, template, raw_logs, rag_context=None):
#     if _model is None:
#         return {
#             "type_incident":  "Configuration manquante",
#             "severite":       "Haute",
#             "cause_probable": "Cle API Gemini non configuree dans .env",
#             "logs_suspects":  raw_logs[:3],
#             "actions":        ["Verifier le fichier .env", "Redemarrer le backend"]
#         }

#     try:
#         from preprocessing.cleaner import anonymize_log_line
#         anon = [anonymize_log_line(l) for l in raw_logs[:8]]
#     except:
#         anon = raw_logs[:8]

#     logs_text = "\n".join(anon)
#     ctx = f"Contexte:\n{rag_context}\n\n" if rag_context else ""

#     prompt = f"""Tu es un expert en cybersecurite. Analyse ces logs et reponds UNIQUEMENT en JSON valide.

# {ctx}Score anomalie: {score:.3f}
# Template detecte: {template}

# Logs suspects:
# {logs_text}

# Reponds avec ce JSON exact sans aucun texte avant ou apres:
# {{
#   "type_incident": "description courte du type attaque",
#   "severite": "Critique",
#   "cause_probable": "explication en 2-3 phrases",
#   "logs_suspects": ["log1", "log2"],
#   "actions": ["action1", "action2", "action3"]
# }}"""

#     try:
#         response = _model.generate_content(
#             prompt,
#             generation_config=genai.types.GenerationConfig(
#                 temperature=0.1,
#                 max_output_tokens=600,
#             )
#         )
#         text = response.text.strip()
#         # Nettoyer les balises markdown
#         if "```json" in text:
#             text = text.split("```json")[1].split("```")[0].strip()
#         elif "```" in text:
#             text = text.split("```")[1].split("```")[0].strip()

#         result = json.loads(text)

#         # Valider les champs requis
#         required = ["type_incident","severite","cause_probable","logs_suspects","actions"]
#         for field in required:
#             if field not in result:
#                 result[field] = "Non disponible"

#         return result

#     except json.JSONDecodeError as e:
#         print(f"[GEMINI] JSON parse error: {e} | text: {text[:200]}")
#         return {
#             "type_incident":  "Anomalie HDFS detectee",
#             "severite":       "Haute",
#             "cause_probable": f"Anomalie detectee avec score {score:.3f}. Template: {template[:100]}",
#             "logs_suspects":  anon[:3],
#             "actions":        ["Verifier les logs HDFS", "Controler DataNode", "Analyser replication blocs"]
#         }
#     except Exception as e:
#         print(f"[GEMINI] Erreur API: {e}")
#         return {
#             "type_incident":  "Anomalie systeme",
#             "severite":       "Haute",
#             "cause_probable": f"Score anormal detecte: {score:.3f}. Erreur LLM: {str(e)[:100]}",
#             "logs_suspects":  anon[:3],
#             "actions":        ["Investiguer manuellement", "Verifier connexion API", "Consulter logs backend"]
#         }


