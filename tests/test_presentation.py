from streamlit.testing.v1 import AppTest

def test_filename_context_escapes_markup():
    app = AppTest.from_function(_filename_context).run()
    markup = app.markdown[0].value
    assert "&lt;img" in markup
    assert "<img" not in markup
    assert "&quot;" in markup

def _filename_context():
    from views.components import dataset
    dataset('sample"><img src=x>.csv', "10 rows × 2 columns")
