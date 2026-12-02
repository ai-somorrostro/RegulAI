import unittest
from fastapi.testclient import TestClient

from app import api, ui_chat


class UiChatTests(unittest.TestCase):
    def test_root_serves_html_chat(self):
        client = TestClient(api.app)
        response = client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/html', response.headers['content-type'])
        body = response.text
        self.assertIn('RegulAI', body)
        self.assertIn('/preguntar', body)
        self.assertIn('/comparar', body)
        self.assertIn('/health', body)
        self.assertIn('Fuentes y citas verificadas', body)
        self.assertIn('Traza del agente', body)

    def test_standalone_ui_injects_api_base(self):
        html = ui_chat.render_chat_html(api_base='http://127.0.0.1:8088')
        self.assertIn('"http://127.0.0.1:8088"', html)
        standalone = TestClient(ui_chat.create_standalone_app())
        res = standalone.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('RegulAI', res.text)


if __name__ == '__main__':
    unittest.main()
