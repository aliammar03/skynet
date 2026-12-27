# comics-tools' image: the Python it runs on, with Pillow for looking at comics (eyes.py). doco-cd builds it on
# docker-dmz at each deploy (`docker compose up --build`; cached until this file or requirements.txt
# changes); the arena's worlds, which run comics-tools too, build the same one. The code isn't in it: it's
# mounted (compose.yaml).
FROM docker.io/library/python:3.15.2-alpine3.24@sha256:20a82dbc2783112ddb91d1534603f802d222a3e63e593cd002eb2ac534e70211
COPY requirements.txt /
RUN pip install --no-cache-dir --root-user-action=ignore --only-binary :all: --require-hashes -r /requirements.txt
