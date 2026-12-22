import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_context import api
from lifetime import PageLifetime


class LifetimeTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.pages=PageLifetime(clock=lambda: self.now)
        mock=patch.object(api,'pages',self.pages)
        mock.start()
        self.addCleanup(mock.stop)
        self.client=TestClient(api.app)

    def test_last_disconnect_starts_countdown(self):
        headers={'Origin':'http://testserver'}
        with self.client.websocket_connect('/api/page',headers=headers):
            with self.client.websocket_connect('/api/page',headers=headers):
                self.assertEqual(self.pages.poll(),(2,None))
            self.now=500
            self.assertEqual(self.pages.poll(),(1,None))
        self.now+=29
        self.client.get('/api/health').raise_for_status()
        self.assertEqual(self.pages.poll(),(0,1))
        self.now+=1
        self.assertEqual(self.pages.poll(),(0,0))
        self.assertFalse(self.pages.enter())

    def test_reopen_and_reload(self):
        self.pages.opening(60)
        self.now=3
        self.pages.enter()
        self.pages.leave()
        self.now+=29
        self.client.get('/api/health',headers={'X-CareerLens-Open':'1'}).raise_for_status()
        self.assertEqual(self.pages.poll(),(0,30))
        self.now+=3
        self.pages.enter()
        self.now+=100
        self.assertEqual(self.pages.poll(),(1,None))

    def test_reject_foreign_origin(self):
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect('/api/page',headers={'Origin':'http://foreign.invalid'}):
                self.fail('Foreign connection accepted')
        self.assertEqual(self.pages.poll(),(0,None))
