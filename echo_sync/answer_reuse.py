"""Dependency-free eligibility shared by durable session reuse and optional donor cache."""
import hashlib
import json
import re
import unicodedata


def _question(text):
    return ' '.join(unicodedata.normalize('NFC',str(text or '')).casefold().split())


def answer_key(question,history,context,model,request,*,verification_required):
    """Conservative scope: standalone definition, unchanged prior context."""
    q=_question(question)
    if verification_required or not re.fullmatch(r'что такое\s+.{2,160}',q):return None
    if re.search(r'\b(?:это|этот|эта|эти|он|она|они|его|ее|их|там|выше|предыдущ\w*|данн\w*)\b',q):return None
    if not isinstance(history,(list,tuple)) or any(not isinstance(row,dict) or row.get('incomplete') for row in history):return None
    prior=list(history)
    # A literal consecutive repeat can reuse its own previous full answer.
    # Other intervening context/preferences remain part of the key.
    while prior and _question(prior[-1].get('question'))==q:prior.pop()
    try:
        payload={'schema':1,'instruction_revision':'echo-oral-v1','question':q,'model':str(model),
            'material_sha256':hashlib.sha256(str(context or '').encode('utf-8')).hexdigest(),
            'history':prior,'reasoning':request.get('reasoning') if isinstance(request.get('reasoning'),dict) else None}
        return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,allow_nan=False).encode('utf-8')).hexdigest()
    except (TypeError,ValueError):return None

