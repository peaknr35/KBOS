"""A current sentence that names the value it replaced ("I quit Initech and joined Hooli"): a question about now gets
it with the replaced value left out, a question about the past gets it whole, and the stored words never change.
Also: "my new <single-value fact> is …" is a change you stated. (The trust benchmark's "old value returned".)"""

from kbos.memory.retrieval.recall import EARLIER, without_replaced


def test_a_question_about_now_does_not_get_the_replaced_value_back(services):
    mem = services.memory
    mem.observe("I work for Initech.")
    new = mem.observe("I quit Initech and joined Hooli.")[0]
    assert new.action == "accept" and new.supersedes
    packet = mem.recall("who do I work for")
    assert "Hooli" in packet.text and "Initech" not in packet.text
    assert EARLIER in packet.text and "ask about the past" in packet.text      # it says something was left out
    assert mem.get(new.memory_id)["content"] == "I quit Initech and joined Hooli."   # the stored words are untouched
    assert packet.items[0]["content"] == "I quit Initech and joined Hooli."


def test_a_question_about_the_past_still_gets_the_whole_sentence(services):
    mem = services.memory
    mem.observe("I live in Turin.")
    mem.observe("I no longer live in Turin, I live in Bologna.")
    packet = mem.recall("where did I live before")
    assert packet.history and "I no longer live in Turin, I live in Bologna." in packet.text
    assert "OLD] I live in Turin." in packet.text


def test_every_value_in_a_chain_of_replacements_is_left_out(services):
    mem = services.memory
    mem.observe("I live in Turin.")
    mem.observe("I moved to Bologna.")
    mem.observe("After Turin and Bologna, I moved to Palermo.")
    text = mem.recall("where do I live").text
    assert "Palermo" in text and "Turin" not in text and "Bologna" not in text


def test_a_correction_that_names_the_old_value_is_masked_too(services):
    mem = services.memory
    old = mem.remember("I live in Turin", kind="fact").memory_id
    mem.correct(old, "I live in Bologna, not Turin")
    text = mem.recall("where do I live").text
    assert "Bologna" in text and "Turin" not in text


def test_masking_never_touches_the_current_value_or_other_words():
    assert without_replaced("I moved from York to New York.", "new york", ["york"]) == "I moved from York to New York."
    assert without_replaced("I live in Bologna.", "bologna", ["bologna"]) == "I live in Bologna."
    assert without_replaced("I live in Bologna.", "bologna", []) == "I live in Bologna."
    assert without_replaced("Corkscrews aside, I live in Galway.", "galway", ["cork"]) == "Corkscrews aside, I live in Galway."
    assert without_replaced("Not long reports any more: short reports.", "short report", ["long report"]) == \
        f"Not {EARLIER} any more: short reports."
    assert without_replaced("No more tabs.", "space", ["tab (against)", "", None]) == f"No more {EARLIER}."


def test_a_memory_that_replaced_nothing_is_returned_as_said(services):
    mem = services.memory
    mem.observe("I live in Turin.")
    assert "- [fact] I live in Turin. (since" in mem.recall("where do I live").text


def test_my_new_value_is_a_stated_change_for_a_single_value_fact(services):
    mem = services.memory
    mem.observe("My email is ana@first.example.")
    d = mem.observe("My new email is ana@second.example.")[0]
    assert d.action == "accept" and d.supersedes
    text = mem.recall("what is my email").text
    assert "ana@second.example" in text and "ana@first.example" not in text and "DISPUTED" not in text
    mem.observe("My goal is to run a marathon.")           # not single-value: "my new goal" adds, never replaces
    g = mem.observe("My new goal is to learn Italian.")[0]
    assert g.action == "accept" and not g.supersedes


def test_a_past_question_the_history_words_miss_still_gets_the_sentence_whole(services):
    mem = services.memory
    mem.observe("I work for Contoso.")
    mem.observe("I left Contoso and joined Fabrikam.")
    for question in ("did I ever work at Contoso", "what was my last job"):
        text = mem.recall(question).text
        assert "I left Contoso and joined Fabrikam." in text and EARLIER not in text, question
    assert "I left Contoso and joined Fabrikam." in mem.recall("do I still work at Contoso").text   # the question names it
    now = mem.recall("who do I work for").text
    assert "Fabrikam" in now and "Contoso" not in now


def test_the_old_value_in_somebody_elses_fact_is_not_masked(services):
    mem = services.memory
    mem.observe("I live in Cork.")
    new = mem.observe("I moved to Galway; my sister still lives in Cork.")[0]
    assert new.supersedes
    assert "I moved to Galway; my sister still lives in Cork." in mem.recall("where does my sister live").text
    assert "my sister still lives in Cork" in mem.recall("where do I live").text


def test_only_a_mention_tied_to_the_change_is_masked():
    go = "I left Go and joined Rustco, where I go every day."
    assert without_replaced(go, "rustco", ["go"]) == f"I left {EARLIER} and joined Rustco, where I go every day."
    assert without_replaced("I left Cork, and my sister left Cork too.", "galway", ["cork"]) == \
        f"I left {EARLIER}, and my sister left Cork too."
    assert without_replaced("My sister no longer lives in Cork; I live in Galway.", "galway", ["cork"]) == \
        "My sister no longer lives in Cork; I live in Galway."
    assert without_replaced("My employer is no longer Contoso, it is Fabrikam.", "fabrikam", ["contoso"]) == \
        f"My employer is no longer {EARLIER}, it is Fabrikam."
    assert without_replaced("My wife and I left Cork for Galway.", "galway", ["cork"]) == \
        f"My wife and I left {EARLIER} for Galway."
    assert without_replaced("I don't use tabs any more, spaces only.", "space", ["tab"]) == \
        f"I don't use {EARLIER} any more, spaces only."


def test_each_item_carries_the_wording_it_was_handed(services):
    mem = services.memory
    mem.observe("I work for Initech.")
    mem.observe("I quit Initech and joined Hooli.")
    item = mem.recall("who do I work for").items[0]
    assert item["said"] == f"I quit {EARLIER} and joined Hooli." and item["content"] == "I quit Initech and joined Hooli."
    past = mem.recall("where did I work before").items
    assert all(i["said"] == i["content"] for i in past)


def test_letting_go_verbs_tie_the_value_to_the_change():
    assert without_replaced("I sold the Saab and now drive a Fiat.", "fiat", ["saab"]) == f"I sold the {EARLIER} and now drive a Fiat."
    assert without_replaced("I cancelled Hulu and got Mubi.", "mubi", ["hulu"]) == f"I cancelled {EARLIER} and got Mubi."
