"""Produit test.jsonl et app/connaissances.md à partir de donnees.py.

À relancer après chaque modification des faits :  python finetune/generer.py
"""
import json
from pathlib import Path

from donnees import MES_FAITS, MES_REFUS, MON_SYSTEME

ICI = Path(__file__).parent

tests = [(q, rep) for _, rep, _, q in MES_FAITS] + [(q, rep) for rep, _, q in MES_REFUS]
with open(ICI / "test.jsonl", "w", encoding="utf-8") as f:
    for question, reponse in tests:
        messages = [{"role": "system", "content": MON_SYSTEME}, {"role": "user", "content": question},
                    {"role": "assistant", "content": reponse}]
        f.write(json.dumps({"messages": messages}, ensure_ascii=False) + "\n")

blocs = ["# Connaissances de CyberSûr",
         "> Fichier produit par finetune/generer.py. Un titre ## par thème, un paragraphe par information."]
for theme in dict.fromkeys(f[0] for f in MES_FAITS):
    blocs.append(f"## {theme}")
    blocs += [rep for t, rep, *_ in MES_FAITS if t == theme]
(ICI.parent / "app" / "connaissances.md").write_text("\n\n".join(blocs) + "\n", encoding="utf-8")
print(f"{len(MES_FAITS)} faits, {len(MES_REFUS)} refus, {len(tests)} questions de test")
