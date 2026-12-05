import json

with open("chatbot/database-knowledge-base/query_knowledge/intent_to_tables.json", "r") as f:
    intents = json.load(f)

print(f"Total documented intents: {len(intents)}")
for it in intents:
    iid = it.get("intent_id", "")
    name = it.get("intent", "")
    tables = it.get("tables", [])
    print(f"{iid:8} | {name:40} | tables: {tables}")
