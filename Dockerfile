FROM debian:13-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends make >/dev/null
RUN uname -m > /arch
CMD ["cat", "/arch"]
