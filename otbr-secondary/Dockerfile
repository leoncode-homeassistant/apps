FROM ghcr.io/home-assistant/app-openthread-border-router:3.5.0
ARG FORK_REV=3cc9cc6854c6d1dae7a9cfaec13a6aeff5351569
ADD https://codeload.github.com/leoncode-homeassistant/app-openthread-border-router/tar.gz/${FORK_REV} /tmp/otbr.tar.gz
COPY adapt.py /tmp/adapt.py
RUN echo "be63d31daa1330227dfdab1063d67c9174e2e027bf6cbadcc84ecfd69b84f7bd  /tmp/otbr.tar.gz" | sha256sum -c - && python3 /tmp/adapt.py && rm /tmp/adapt.py /tmp/otbr.tar.gz
