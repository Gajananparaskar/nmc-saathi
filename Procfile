web: gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 60 app:app
release: python3 data/generate_dataset.py && python3 model/train_model.py
