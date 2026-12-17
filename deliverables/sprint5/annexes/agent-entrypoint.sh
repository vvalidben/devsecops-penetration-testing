#!/bin/sh
set -eu
export JENKINS_SECRET="$(cat /run/secrets/agent_secret)"
export JENKINS_AGENT_NAME=quality-agent-v4
export JENKINS_AGENT_WORKDIR=/workspace/agent
export JENKINS_WEB_SOCKET=true
exec /usr/local/bin/jenkins-agent
