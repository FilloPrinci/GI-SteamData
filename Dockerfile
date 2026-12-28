# L'immagine di base contiene PyLucene già compilato: evita di compilare JCC a mano.
FROM docker.io/coady/pylucene:10.0.0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV PYTHONPATH=/app
CMD ["bash"]
