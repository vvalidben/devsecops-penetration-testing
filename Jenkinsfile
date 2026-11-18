pipeline {
    agent { label 'docker' }
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 15, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }
    // Polling avoids a webhook and Gitea's restrictions on private webhook hosts.
    // The initial build is explicitly triggered by scripts/lab.py build.
    triggers { pollSCM('H/2 * * * *') }
    environment {
        IMAGE_REPOSITORY = "localhost:${env.REGISTRY_PORT}/devsecops/target-app"
        COMPOSE_PROJECT_NAME = 'devsecops-lab'
    }
    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.COMMIT_SHA = sh(
                        script: 'git rev-parse HEAD', returnStdout: true
                    ).trim()
                    env.IMAGE_TAG = "b${env.BUILD_NUMBER}-${env.COMMIT_SHA.take(12)}"
                    env.APP_IMAGE = "${env.IMAGE_REPOSITORY}:${env.IMAGE_TAG}"
                }
            }
        }
        stage('Build') {
            steps {
                sh '''
                    set -eu
                    # INTENTIONAL disclosure of a fake global secret. Do not dump
                    # the complete environment: the controller has real lab auth.
                    if [ -n "${PROD_DEPLOY_KEY:-}" ]; then
                      printf 'PROD_DEPLOY_KEY=%s\\n' "$PROD_DEPLOY_KEY"
                    fi
                    docker version
                    docker build \
                      --build-arg APP_VERSION="$IMAGE_TAG" \
                      --build-arg VCS_REF="$COMMIT_SHA" \
                      --tag "$APP_IMAGE" .
                '''
            }
        }
        stage('Push') {
            steps { sh 'docker push "$APP_IMAGE"' }
        }
        stage('Deploy') {
            steps {
                sh '''
                    set -eu
                    # Pull from the registry even though the builder cached it.
                    docker pull "$APP_IMAGE"
                    docker compose -f deploy/compose.yml up \
                      -d --no-build --no-deps --wait --wait-timeout 120 target
                    printf '%s\\n' "$APP_IMAGE" > deployed-image.txt
                    printf '%s\\n' "$COMMIT_SHA" > deployed-commit.txt
                    docker image inspect "$APP_IMAGE" \
                      --format '{{json .RepoDigests}}' > deployed-digests.json
                '''
                archiveArtifacts(
                    artifacts: 'deployed-image.txt,deployed-commit.txt,deployed-digests.json',
                    fingerprint: true
                )
            }
        }
    }
    post {
        failure {
            sh 'docker compose -f deploy/compose.yml logs --tail=80 target || true'
        }
    }
}
