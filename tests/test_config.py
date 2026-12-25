from environment_variables import Config

def test_db_name_default(monkeypatch):
    monkeypatch.setenv('POSTGRES_PASSWORD', 'pw')
    monkeypatch.delenv('POSTGRES_DB', raising=False)
    assert Config().db_conn().endswith('/postgres')

def test_db(monkeypatch):
    monkeypatch.setenv('POSTGRES_PASSWORD', 'retail_test')
    monkeypatch.setenv('POSTGRES_DB', 'retail_test')
    assert Config().db_conn().endswith('/retail_test')

def test_password(monkeypatch):
    monkeypatch.setenv('POSTGRES_PASSWORD', 'p@ss/word')
    assert 'p%40ss%2Fword' in Config().db_conn()
    assert 'p@ss/word' not in Config().db_conn()
        
def test_host(monkeypatch):
    monkeypatch.setenv('POSTGRES_HOST', 'testhost')
    assert 'testhost' in Config().db_conn()
    monkeypatch.delenv('POSTGRES_HOST', raising=False)
    assert 'localhost' in Config().db_conn()