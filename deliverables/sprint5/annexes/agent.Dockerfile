FROM docker:29.10.0-cli AS dockercli
FROM jenkins/inbound-agent:latest-jdk21
USER root
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=dockercli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
RUN mkdir -p /workspace /opt/quality && chown jenkins:jenkins /workspace
COPY security/ /opt/quality/
COPY deploy/compose.yml /opt/quality/deploy.yml
COPY jenkins/agent-entrypoint.sh /usr/local/bin/quality-agent
RUN chmod 755 /usr/local/bin/quality-agent
USER jenkins
ENTRYPOINT ["/usr/local/bin/quality-agent"]
