FROM jenkins/jenkins:2.580.2-jdk21
USER root
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates openssl apache2-utils \
    && rm -rf /var/lib/apt/lists/*
COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt --latest=true
COPY init.groovy.d/ /usr/share/jenkins/ref/init.groovy.d/
USER jenkins
