from unittest.mock import patch

from django.test import TestCase, override_settings
from google.genai import types

from .ai import AIError
from .models import Note
from .search import ask_all_notes, search_notes


def reply(part):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[part]))])


def call(query="olive", name="search_notes"):
    return reply(types.Part.from_function_call(name=name, args={"query": query}))


@override_settings(AI_PRACTICE_MODE=False)
class SearchTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Olive", body="Oil", tags="garden")

    @patch("notes.search.generate_response")
    def test_structured_answer_and_source_link(self, model):
        model.side_effect = [call(), reply(types.Part(text='{"answer":"Oil","ids":[1]}'))]
        page = self.client.post("/search/", {"question": "olive"})
        initial, final = model.call_args_list
        self.assertTrue(initial.args[1].tools)
        config = final.args[1]
        self.assertFalse(config.tools)
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertEqual(config.response_json_schema["properties"]["ids"]["items"]["type"], "integer")
        self.assertContains(page, "Oil")
        self.assertContains(page, '<a class="card" href="/1/">')
        self.assertEqual(self.client.get("/1/").context["note"], self.note)

    @patch("notes.search.generate_response")
    def test_invalid_final_answers_fail_closed(self, model):
        for text in ("", "Oil", '{"answer":"Oil","ids":["1"]}',
                     '{"answer":"Oil","ids":[1],"extra":true}', '{"answer":"Oil"'):
            with self.subTest(text=text):
                model.side_effect = [call(), reply(types.Part(text=text))]
                with self.assertRaisesMessage(AIError, "The answer could not be verified."):
                    ask_all_notes("olive")

    @patch("notes.search.generate_response")
    def test_repeated_calls_cannot_run_more_tools_after_retrieval(self, model):
        model.return_value = call()
        with patch("notes.search.search_notes", wraps=search_notes) as lookup:
            with self.assertRaises(AIError):
                ask_all_notes("olive")
            lookup.assert_called_once_with("olive")
        self.assertLessEqual(model.call_count, 4)

    @patch("notes.search.generate_response")
    def test_empty_search_can_retry_before_structured_answer(self, model):
        target = Note.objects.create(title="Workshop", body="The class is in May.")
        model.side_effect = [
            call("missing"), call("workshop"),
            reply(types.Part(text='{"answer":"May","ids":[%d]}' % target.pk)),
        ]
        result = ask_all_notes("When is the workshop?")
        self.assertEqual(result["answer"], "May")
        self.assertEqual([source["id"] for source in result["sources"]], [target.pk])
        self.assertEqual([bool(args.args[1].tools) for args in model.call_args_list],
                         [True, True, False])

    def test_ranking(self):
        for i in range(6):
            Note.objects.create(title=str(i), body="."*600+"olive")
        rows = search_notes("  OLIVE ")
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["id"], self.note.pk)
        self.assertIn("olive", rows[1]["excerpt"])
        self.assertEqual(search_notes("Garden")[0]["title"], "Olive")
        self.assertFalse(search_notes(" "))

    @patch("notes.search.generate_response")
    def test_grounded(self, model):
        model.side_effect = [call(), reply(types.Part(text='{"answer":"Oil","ids":[1]}'))]
        response = self.client.post("/search/", {"question": "olive"})
        self.assertContains(response, 'href="/1/"')
        self.assertContains(response, "Oil")
        self.assertEqual(model.call_args.args[0][-1].parts[0].function_response.name, "search_notes")

    @patch("notes.search.generate_response")
    def test_function_response_uses_gemini_user_role(self, model):
        first = call()
        first.function_calls[0].id = "search-1"
        final = reply(types.Part(text='{"answer":"Oil","ids":[1]}'))
        model.side_effect = [first, final]

        ask_all_notes("olive")

        history = model.call_args.args[0]
        self.assertEqual([turn.role for turn in history], ["user", "model", "user"])
        result = history[-1].parts[0].function_response
        self.assertEqual(result.id, "search-1")
        self.assertEqual(result.response["notes"][0]["id"], self.note.pk)

    @patch("notes.search.generate_response")
    def test_fake_source(self, model):
        model.side_effect = [call(), reply(types.Part(text='{"answer":"Oil","ids":[99]}'))]
        with self.assertRaises(AIError):
            ask_all_notes("olive")

    @patch("notes.search.generate_response")
    def test_invalid(self, model):
        for bad in [call(" "), call(2), call(name="delete")]:
            model.return_value = bad
            with self.assertRaises(AIError):
                ask_all_notes("olive")
        self.assertEqual(model.call_count, 3)

    @patch("notes.search.generate_response")
    def test_limit(self, model):
        model.return_value = call()
        with self.assertRaises(AIError):
            ask_all_notes("olive")
        self.assertEqual(model.call_count, 4)

    @patch("notes.search.generate_response", side_effect=AIError("Unavailable"))
    def test_errors(self, model):
        self.assertEqual(self.client.put("/search/").status_code, 405)
        self.assertContains(self.client.post("/search/", {"question": " "}), "500")
        model.assert_not_called()
        self.assertContains(self.client.post("/search/", {"question": "hi"}), "Unavailable")

    @override_settings(AI_PRACTICE_MODE=True)
    @patch("notes.ai.genai.Client")
    def test_practice(self, client):
        self.assertFalse(ask_all_notes("unknown")["sources"])
        self.assertEqual(ask_all_notes("olive")["sources"][0]["id"], self.note.pk)
        client.assert_not_called()
