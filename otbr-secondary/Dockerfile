FROM ghcr.io/home-assistant/app-openthread-border-router:3.5.0
COPY adapt.py /tmp/adapt.py
RUN python3 /tmp/adapt.py && rm /tmp/adapt.py
COPY rootfs/ /
