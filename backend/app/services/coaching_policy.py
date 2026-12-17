"""Intent recognition and small, explicit teaching actions for spoken interviews."""

import re
import unicodedata

# These are coverage examples, not an exhaustive command dictionary.
HELP_EXAMPLES = {
    "end": (
        "I need to go.",
        "I have to leave now.",
        "Let's stop the interview.",
        "Can we end this session?",
        "I want to finish the interview.",
        "Preciso ir, pode encerrar.",
    ),
    "role_correction": (
        "I'm not an engineer.",
        "I don't write the code.",
        "I'm not a developer, I design workflows.",
        "My role is to guide AI, not to implement the code.",
        "That's not what I do.",
        "Eu desenho o processo, não sou programador.",
    ),
    "repeat": (
        "Can you repeat that?",
        "Say that again, please.",
        "I didn't catch the question.",
        "What was the question?",
        "One more time, please.",
        "Sorry, I couldn't hear you.",
    ),
    "clarify": (
        "I don't understand.",
        "What do you mean?",
        "Can you explain the question?",
        "I'm not sure what you're asking.",
        "What are you asking me?",
        "I don't understand what our question is.",
    ),
    "example": (
        "Can you give me an example?",
        "Show me a sample answer.",
        "How would you answer this?",
        "What would a good answer sound like?",
        "Give me example please.",
        "Can you show me what you mean?",
    ),
    "simplify": (
        "That's too technical.",
        "Can you use simpler words?",
        "Please make the question easier.",
        "Too much technical, I don't understand.",
        "Can we start with something simpler?",
        "I don't know these technical terms.",
    ),
    "formulate": (
        "I don't know how to answer.",
        "How can I say this?",
        "I know in Portuguese, but not in English.",
        "Can you help me start?",
        "I can't find the words.",
        "How do you want me to answer?",
    ),
    "slow": (
        "Speak more slowly, please.",
        "Can you slow down?",
        "You're speaking too fast.",
        "A little slower, please.",
        "I can't follow at this speed.",
        "Please say it slowly.",
    ),
    "translate": (
        "Can you translate the question?",
        "What does that mean in Portuguese?",
        "Explain that in Portuguese, please.",
        "Como se diz isso em português?",
        "Pode traduzir essa parte?",
        "What is deadline in Portuguese?",
    ),
    "frustration": (
        "I'm lost.",
        "I don't know what I'm talking about.",
        "I don't understand why you're asking this.",
        "We're going in circles.",
        "I already explained that.",
        "You keep asking the same thing.",
    ),
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\b(don't|dont)\b", "do not", text)
    text = re.sub(r"\b(didn't|didnt)\b", "did not", text)
    text = re.sub(r"\b(can't|cant)\b", "cannot", text)
    return re.sub(r"[^\w\s]", " ", text).strip()


_PATTERNS = {
    "end": (
        r"\b(i (?:need|have|want) to (?:go|leave)|(?:let s|please|can we|could we|i want to) "
        r"(?:stop|end|finish|close) (?:this |the |our )?(?:interview|session)|"
        r"preciso (?:ir|sair)|(?:pode|quero|vamos) (?:encerrar|terminar|parar))\b"
    ),
    "role_correction": (
        r"\b(i (?:am|m) not (?:an? )?(?:engineer|developer|programmer|designer)|"
        r"i do not (?:write|create|implement) (?:the )?code|that s not what i do|"
        r"my role is .+ not (?:to )?(?:code|implement|develop)|"
        r"nao sou (?:engenheiro|programador|desenvolvedor))\b"
    ),
    "frustration": r"\b(i am lost|i m lost|going in circles|i already explained|you keep asking|i do not know what i m talking|i do not understand why you|nao entendo por que|estou perdido)\b",
    "translate": r"\b((?:can|could|would) you (?:please )?translate|please translate|^translate|^translation|translate .+ please|what .+ (?:in|em) portuguese|explain .+ in portuguese|(?:pode|poderia) .*(?:traduzir|traduz)|^traduz|como se diz)\b",
    "slow": r"\b(slow down|more slowly|a little slower|say it slowly|speaking too fast|cannot follow at this speed|mais devagar)\b",
    "simplify": r"\b(too technical|much technical|simpler words|question easier|something simpler|i do not know (?:these |the )?technical terms|mais simples|muito tecnico)\b",
    "example": r"\b((?:give|show) me (?:(?:an?|your|one|some) )?examples?|^give (?:(?:an?|one) )?examples?|(?:show|give) me (?:a )?(?:sample|model) answer|how would you answer|good answer sound like|show me what you mean|(?:de|dar) (?:um )?exemplo)\b",
    "formulate": r"\b(i do not know how to answer|how can i (?:say|answer)|help me (?:start|answer)|cannot find the words|how do you want (?:me )?to answer|not in english|nao sei (?:como )?responder)\b",
    "clarify": r"\b(i do not understand|i did not understand|what do you mean|explain (?:(?:for|to) me )?(?:the|this|that) question|not sure what you|what are you asking|nao entendi|nao entendo|pode explicar)\b",
    "repeat": r"\b((?:can|could|would) you (?:please )?(?:repeat|rephrase)|(?:repeat|rephrase) (?:that|it|the question)|say (?:it|that) again|one more time|what (?:was|is) the question|i did not (?:hear|catch)|couldn t hear you|repita|pode repetir)\b",
}


def classify_user_intent(message: str) -> str:
    """Recognize explicit learner requests, including a request after an answer.

    General questions remain model-classified; a third-person narrative must
    not be turned into a help request just because it contains a keyword.
    """
    text = re.sub(r"\s+", " ", normalize(message))
    if re.fullmatch(r"(?:sorry )?i (?:do not know|am not sure)(?: how to answer)?(?: please help)?", text):
        return "formulate"
    for intent, examples in HELP_EXAMPLES.items():
        if any(text == re.sub(r"\s+", " ", normalize(example)) for example in examples):
            return intent
    # Match each clause so a real answer followed by a help request is protected.
    clauses = re.split(r"[.!?;]|\bbut\b|\bmas\b", message, flags=re.IGNORECASE)
    for intent, pattern in _PATTERNS.items():
        for clause in clauses:
            part = re.sub(r"\s+", " ", normalize(clause))
            # Requests quoted inside a story and negated departures are not exits.
            if intent == "end" and re.search(
                r"\b(?:said|told|asked|yesterday|last (?:week|year)|do not (?:need|want|have)|"
                r"not (?:stop|end|finish)|if i|when i|used to|tomorrow|go (?:over|through|into|to work))\b",
                part,
            ):
                continue
            if re.search(r"\b(?:the )?(?:customer|client|candidate|colleague|he|she|they)\b", part[:55]):
                if not re.search(r"\b(?:but i|can you|could you|please)\b", part):
                    continue
            if re.search(pattern, part):
                return intent
    return "answer"


def question_goal(question: str) -> str | None:
    """Small explainable objective taxonomy; no claim of universal semantic matching."""
    text = normalize(question)
    goals = {
        "client_usability": (
            r"accessible|accessibility|usability|easy to (?:use|follow)|clear.*instructions|"
            r"instructions.*clear|technical literacy|digital (?:forms|experience)|train.*clients|"
            r"clients.*(?:understand|follow)|checklist.*(?:clear|easy)"
        ),
        "client_timeline": r"timeline|deadlines?|delays?|late.*responses?|expect.*responses?",
        "privacy": r"privacy|compliance|sensitive data|protect.*data",
        "quality": r"quality|errors?|validat|records.*accurate",
        "ownership": r"your (?:own |main )?(?:role|responsibilit|contribution)|personally (?:do|did|organize)",
        "impact": r"measur|time savings|results?|impact|improve.*time",
        "learning": r"learn|mistake|do.*differently",
        "motivation": r"interested|why.*role|why.*job",
        "collaboration": r"conflict|collaborat|another person|work.*team",
    }
    return next((goal for goal, pattern in goals.items() if re.search(pattern, text)), None)


def choose_coaching_action(intent: str, question: str, attempts: int, help_count: int = 0) -> str:
    """An action instruction, separate from model grading and counters."""
    instructions = {
        "clarify": "Explain what the current question asks in simple words, then ask ONE simpler equivalent question.",
        "example": "Give a short adaptable example using ONLY confirmed facts; otherwise use explicit placeholders. Invite a retry, not a new question.",
        "simplify": "Drop technical terms. Ask ONE plain-language equivalent of the current question about the candidate's own role.",
        "formulate": "Offer a short fill-in frame with explicit placeholders and invite the learner to complete it. Do not invent experience.",
        "translate": "Translate the current question or the requested term into Portuguese. Do not evaluate the candidate or ask a new topic.",
        "frustration": "Acknowledge the confusion without praise. Stop probing implementation. Explain the purpose in simple words and offer ONE easier question about the same objective.",
    }
    action = instructions.get(
        intent,
        "React only to supported facts. Correct at most one high-impact language issue. Ask at most one question.",
    )
    if intent != "answer":
        action += " This is HELP: no grading, no progress, no new candidate facts. Never repeat the same explanation that already failed."
    if intent != "translate" and (attempts >= 2 or help_count >= 2):
        action += (
            " The learner is stuck: use a short fill-in frame and let them try. Do not keep drilling technical details."
        )
    return f"Current question (reference data): {question}\nRequired teaching action: {action}"


def question_repeats(question: str, previous: list[str]) -> bool:
    """Conservative lexical/topic guard; the prompt handles wider semantic overlap."""
    aliases = {
        "clients": "client",
        "deadlines": "timeline",
        "deadline": "timeline",
        "timelines": "timeline",
        "delays": "delay",
        "notifications": "notification",
        "reminders": "notification",
        "reminder": "notification",
    }
    stop = set(
        "how did do you the a an to of and with for was were is it that your can could what ensure make sure".split()
    )

    def words(value: str) -> set[str]:
        return {aliases.get(word, word) for word in normalize(value).split() if word not in stop}

    current = words(question)
    if len(current) < 3:
        return False
    for old in previous:
        prior = words(old)
        if prior and len(current & prior) / len(current | prior) >= 0.55:
            return True
        if {"timeline", "client"} <= current & prior:
            return True
    return False
