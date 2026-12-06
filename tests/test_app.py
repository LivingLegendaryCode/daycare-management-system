import tempfile
import unittest
from pathlib import Path
from werkzeug.security import generate_password_hash
from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({'TESTING': True, 'DATABASE_ENGINE': 'sqlite', 'SQLITE_PATH': str(Path(self.temp.name) / 'test.sqlite3'), 'ADMIN_PASSWORD_HASH': generate_password_hash('test-only-password'), 'SECRET_KEY': 'test-only-key'})
        self.app.test_cli_runner().invoke(args=['init-db'])
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def login(self):
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['login_csrf']
        result = self.client.post('/login', data={'csrf': token, 'username': 'admin', 'password': 'test-only-password'})
        self.assertEqual(result.status_code, 302)
        with self.client.session_transaction() as state:
            self.headers = {'X-CSRF-Token': state['csrf']}

    def test_authentication_and_csrf(self):
        self.assertEqual(self.client.get('/api/children').status_code, 401)
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['login_csrf']
        self.assertEqual(self.client.post('/login', data={'csrf': token, 'username': 'admin', 'password': 'wrong'}).status_code, 401)
        self.login()
        self.assertEqual(self.client.post('/api/facilities', json={'name': 'Test'}).status_code, 403)
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.post('/logout', headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get('/api/facilities').status_code, 401)

    def test_crud_relationships_and_validation(self):
        self.login()
        def add(resource, data):
            result = self.client.post('/api/' + resource, json=data, headers=self.headers)
            self.assertEqual(result.status_code, 201, result.json)
            return result.json['id']
        facility = add('facilities', {'name': "Demo '); DROP TABLE facility; --"})
        classroom = add('classrooms', {'name': 'Room A', 'facility_id': facility})
        teacher = add('teachers', {'firstname': 'Demo', 'lastname': 'Teacher', 'classroom_id': classroom})
        child = add('children', {'firstname': 'Demo', 'lastname': 'Child', 'age': 4, 'classroom_id': classroom})
        for resource in ['facilities', 'classrooms', 'teachers', 'children']:
            self.assertEqual(len(self.client.get('/api/' + resource).json), 1)
        self.assertEqual(self.client.delete(f'/api/classrooms/{classroom}', headers=self.headers).status_code, 409)
        self.assertEqual(self.client.delete(f'/api/facilities/{facility}', headers=self.headers).status_code, 409)
        self.assertEqual(self.client.post('/api/children', json={'firstname':'A','lastname':'B','age':-1,'classroom_id':classroom}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post('/api/classrooms', json={'name':'Missing','facility_id':9999}, headers=self.headers).status_code, 400)
        records = [('children',child,{'firstname':'New','lastname':'Child','age':5,'classroom_id':classroom}), ('teachers',teacher,{'firstname':'New','lastname':'Teacher','classroom_id':classroom}), ('classrooms',classroom,{'name':'New room','facility_id':facility}), ('facilities',facility,{'name':'New facility'})]
        for resource, record_id, data in records:
            self.assertEqual(self.client.put(f'/api/{resource}/{record_id}', json=data, headers=self.headers).status_code, 200)
        for resource, record_id, _ in records:
            self.assertEqual(self.client.delete(f'/api/{resource}/{record_id}', headers=self.headers).status_code, 200)
        self.assertEqual(self.client.delete('/api/children/999', headers=self.headers).status_code, 404)


if __name__ == '__main__':
    unittest.main()
