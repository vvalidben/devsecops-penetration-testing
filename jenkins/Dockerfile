FROM docker:29.10.0-cli AS dockercli
FROM jenkins/jenkins:2.580.2-jdk21

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=dockercli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt --latest=true \
    && docker --version && docker compose version
COPY init.groovy.d/ /usr/share/jenkins/ref/init.groovy.d/
USER jenkins

