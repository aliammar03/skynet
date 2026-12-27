# comics-tools' image: the Python it runs on, with Pillow for looking at comics (eyes.py). doco-cd builds it on
# docker-dmz at each deploy (`docker compose up --build`; cached until this file or requirements.txt
# changes); the arena's worlds, which run comics-tools too, build the same one. The code isn't in it: it's
# mounted (compose.yaml).
FROM docker.io/library/python:3.15.3-alpine3.24@sha256:8dd93c7c85ffa0a934cdbc771f47a0ed90866abb0a0a06ecc3a158764db1d9f1
COPY requirements.txt /
RUN pip install --no-cache-dir --root-user-action=ignore --only-binary :all: --require-hashes -r /requirements.txt
