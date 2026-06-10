# You may need to add your working directory to the Python path. To do so, uncomment the following lines of code
# import sys
# sys.path.append("/Path/to/directory/besser-agentic-framework") # Replace with your directory path

import json
import logging
import operator

from baf.core.agent import Agent
from baf.library.transition.events.base_events import *
from baf.nlp.llm.llm_huggingface import LLMHuggingFace
from baf.nlp.llm.llm_huggingface_api import LLMHuggingFaceAPI
from baf.nlp.llm.llm_openai_api import LLMOpenAI
from baf.nlp.llm.llm_replicate_api import LLMReplicate
from baf.core.session import Session
from baf.nlp.intent_classifier.intent_classifier_configuration import LLMIntentClassifierConfiguration, SimpleIntentClassifierConfiguration
from baf.nlp.speech2text.openai_speech2text import OpenAISpeech2Text
from baf.nlp.text2speech.openai_text2speech import OpenAIText2Speech

# Configure the logging module
logging.basicConfig(level=logging.INFO, format='{levelname} - {asctime}: {message}', style='{')


# Create the bot
agent = Agent('LibraryAgent')
# Load bot properties stored in a dedicated file
agent.load_properties('config.yaml')





platform = agent.use_websocket_platform(use_ui=False)
# LLM instantiation based on config['llm']




ic_config = SimpleIntentClassifierConfiguration(
    framework='pytorch',
    num_epochs=50,
    embedding_dim=128,
    hidden_dim=128,
    input_max_num_tokens=15,
    discard_oov_sentences=True,
    check_exact_prediction_match=True,
    activation_last_layer='sigmoid',
    lr=0.001
)

agent.set_default_ic_config(ic_config)

# Default LLM when no config or model provides one
reply_llm = LLMOpenAI(
    agent=agent,
    name='gpt-5-nano',
    parameters={}
)


##############################
# INTENTS
##############################
greeting = agent.new_intent('greeting', [
    'hello',
    'hi',
    'hey',
    'good morning',
    ])
borrow_request = agent.new_intent('borrow_request', [
    'borrow this book for me',
    'can you borrow a book',
    'please borrow a resource',
    ])
author_email_request = agent.new_intent('author_email_request', [
    'show me the author email',
    'what is the author email',
    'give me the email of the author',
    ])
create_book_request = agent.new_intent('create_book_request', [
    'create a book with name "low-code book", page "345", release: "2026"',
    'create a book with title "domain driven design", page "560", release: "2025"',
    'create book name "clean architecture" page "432" release "2024"',
    ])



##############################
# CUSTOM CONDITIONS
##############################


##############################
# STATES
##############################


Idle = agent.new_state('Idle', initial=True)
Greeting = agent.new_state('Greeting')
BorrowInfo = agent.new_state('BorrowInfo')
RestrictedInfo = agent.new_state('RestrictedInfo')
CreateBook = agent.new_state('CreateBook')



# Idle
def idle_body(session: Session):
    reply_text = 'LibraryAgent is ready. You can say hello, ask me to borrow a book, ask for an author\'s email, or ask me to create a book.'
    session.reply(reply_text)
Idle.set_body(idle_body)
Idle.when_intent_matched(greeting).go_to(Greeting)
Idle.when_intent_matched(borrow_request).go_to(BorrowInfo)
Idle.when_intent_matched(author_email_request).go_to(RestrictedInfo)
Idle.when_intent_matched(create_book_request).go_to(CreateBook)
# Greeting
def greeting_body(session: Session):
    reply_text = 'Hello, I am LibraryAgent. In this demo, borrowing can be delegated for Faculty users, but restricted data is still blocked by policy.'
    session.reply(reply_text)
Greeting.set_body(greeting_body)
Greeting.go_to(Idle)
# BorrowInfo
def borrow_body(session: Session):
    reply_text = 'I can request a delegated borrow action. Use the backend endpoint /agent-policies/evaluate/ with Faculty, agent_library, borrow_action, and CREATE to verify the policy decision.'
    session.reply(reply_text)
BorrowInfo.set_body(borrow_body)
BorrowInfo.go_to(Idle)
# RestrictedInfo
def restricted_body(session: Session):
    reply_text = 'Author email is protected for Student users. The agent does not bypass that policy, so the request remains denied.'
    session.reply(reply_text)
RestrictedInfo.set_body(restricted_body)
RestrictedInfo.go_to(Idle)
# CreateBook
def create_book_body(session: Session) -> None:
    import re
    import requests

    raw_message = getattr(getattr(session, "event", None), "message", "") or ""
    message = raw_message.strip()
    user_role = "STUDENT"

    role_match = re.match(r"^\[role=(?P<role>[^\]]+)\]\s*(?P<message>.*)$", message, flags=re.IGNORECASE)
    if role_match:
        user_role = role_match.group("role").strip().upper()
        message = role_match.group("message").strip()

    title_match = re.search(r"(?:name|title)\s*(?:is|=|:)?\s*[\"'](?P<title>[^\"']+)[\"']", message, flags=re.IGNORECASE)
    pages_match = re.search(r"\bpage(?:s)?\b\s*(?:is|=|:)?\s*[\"']?(?P<pages>\d+)[\"']?", message, flags=re.IGNORECASE)
    release_match = re.search(r"\brelease\b\s*(?:is|=|:)?\s*[\"']?(?P<release>\d{4}(?:-\d{2}-\d{2})?)[\"']?", message, flags=re.IGNORECASE)

    if not title_match or not pages_match or not release_match:
        session.reply(
            'Use: Create a book with name "Low-Code Book", page "345", release: "2026".'
        )
        return

    release_value = release_match.group("release")
    normalized_release = release_value if "-" in release_value else f"{release_value}-01-01"

    base_url = "http://127.0.0.1:8000"
    headers = {"X-Role": user_role}

    try:
        policy_response = requests.post(
            f"{base_url}/agent-policies/evaluate/",
            json={
                "user_role": user_role,
                "agent_id": "agent_library",
                "resource": "book_create_action",
                "permission": "CREATE",
                "delegation_approved": True,
                "autonomous_mode": False,
            },
            timeout=10,
        )
        policy_response.raise_for_status()
        policy_decision = policy_response.json()
        if not policy_decision.get("allowed"):
            reason = policy_decision.get("reason", "policy_denied")
            session.reply(f"I cannot create that book because the delegated policy decision was denied: {reason}.")
            return

        libraries_response = requests.get(f"{base_url}/library/", headers=headers, timeout=10)
        libraries_response.raise_for_status()
        libraries = libraries_response.json()

        authors_response = requests.get(f"{base_url}/author/", headers=headers, timeout=10)
        authors_response.raise_for_status()
        authors = authors_response.json()

        if not libraries or not authors:
            session.reply(
                "I need at least one library and one author before I can create a book. Run seed_sample_data.ps1 first."
            )
            return

        create_response = requests.post(
            f"{base_url}/book/",
            headers=headers,
            json={
                "title": title_match.group("title"),
                "pages": int(pages_match.group("pages")),
                "release": normalized_release,
                "locatedIn": libraries[0]["id"],
                "writtenBy": [authors[0]["id"]],
            },
            timeout=10,
        )
        create_response.raise_for_status()
        created_book = create_response.json()
        book_payload = created_book.get("book", created_book)
        session.reply(
            f'Created book "{book_payload["title"]}" with id {book_payload["id"]} in library {libraries[0]["name"]} using author {authors[0]["name"]}. '
            f'The request ran as {user_role} after agent-policy approval.'
        )
    except requests.HTTPError as exc:
        detail = exc.response.text if exc.response is not None else str(exc)
        session.reply(f"Book creation failed: {detail}")
    except Exception as exc:
        session.reply(f"Book creation failed: {exc}")

create_book_body = create_book_body

CreateBook.set_body(create_book_body)
CreateBook.go_to(Idle)




# RUN APPLICATION

if __name__ == '__main__':
    agent.run()