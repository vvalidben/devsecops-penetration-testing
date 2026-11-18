pipeline {
    agent { label 'quality' }
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }
    parameters { string(name: 'SOURCE_REF', defaultValue: 'main', description: 'Branch checked by the administrator-owned pipeline') }
    environment {
        GITLEAKS_IMAGE = 'ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f'
        SEMGREP_IMAGE = 'semgrep/semgrep@sha256:67518c174185a2043fdbed16c70631b79209499b3671178e7194379b48295a0d'
        TRIVY_IMAGE = 'aquasec/trivy@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb'
        REGISTRY = 'registry:5000'
    }
    stages {
        stage('Checkout') {
            steps {
                script {
                    if (!(params.SOURCE_REF ==~ /[A-Za-z0-9][A-Za-z0-9_\/-]{0,100}/)) { error('Invalid branch name') }
                    if (env.JOB_NAME == 'release/sprint4-main' && params.SOURCE_REF != 'main') { error('Release job accepts main only') }
                }
                deleteDir()
                checkout([$class: 'GitSCM', branches: [[name: "*/${params.SOURCE_REF}"]],
                    userRemoteConfigs: [[url: 'http://gitea:3000/devsecops/target-app.git', refspec: '+refs/heads/*:refs/remotes/origin/*']]])
                script {
                    env.COMMIT_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    env.IMAGE_TAG = "s4-b${env.BUILD_NUMBER}-${env.COMMIT_SHA.take(12)}"
                    env.APP_IMAGE = "${env.REGISTRY}/devsecops/target-app:${env.IMAGE_TAG}"
                }
                sh '''
                    set -eu
                    mkdir source reports
                    git archive HEAD | tar -x -C source
                    printf '%s\n' "$COMMIT_SHA" > reports/source-commit.txt
                '''
            }
        }
        stage('1 - Secret detection') {
            steps {
                sh '''
                    set -eu
                    docker run --rm --cpus 2 --memory 512m \
                      -v "$WORKSPACE/source:/src:ro" -v "$WORKSPACE/reports:/out" \
                      -v /opt/quality:/rules:ro "$GITLEAKS_IMAGE" \
                      detect --no-git --source /src --config /rules/gitleaks.toml \
                      --redact --exit-code 1 --report-format json --report-path /out/gitleaks.json
                    echo 'PASS: secret detection'
                '''
            }
        }
        stage('2 - SAST') {
            steps {
                sh '''
                    set -eu
                    docker run --rm --cpus 2 --memory 1g \
                      -e SEMGREP_SEND_METRICS=off -e SEMGREP_ENABLE_VERSION_CHECK=0 \
                      -v "$WORKSPACE/source:/src:ro" -v "$WORKSPACE/reports:/out" \
                      -v /opt/quality:/rules:ro -w /src "$SEMGREP_IMAGE" \
                      semgrep scan --config p/python --config p/javascript --config /rules/semgrep.yml --error --strict --severity ERROR \
                      --metrics off --disable-version-check --json --output /out/semgrep.json app.py Dockerfile static templates
                    echo 'PASS: SAST'
                '''
            }
        }
        stage('3 - Build and vulnerability gates') {
            steps {
                sh '''
                    set -eu
                    docker run --rm --cpus 2 --memory 1g \
                      -v "$WORKSPACE/source:/src:ro" -v "$WORKSPACE/reports:/out" \
                      -v quality_trivy_cache:/root/.cache/trivy "$TRIVY_IMAGE" \
                      fs --exit-code 1 --severity HIGH,CRITICAL --scanners vuln \
                      --format json --output /out/trivy-dependencies.json /src/requirements.txt
                    docker build --pull --build-arg APP_VERSION="$IMAGE_TAG" --build-arg VCS_REF="$COMMIT_SHA" \
                      --tag "$APP_IMAGE" "$WORKSPACE/source"
                    docker run --rm --read-only --user 10001:10001 --cap-drop ALL \
                      --security-opt no-new-privileges --memory 512m --network none \
                      --tmpfs /data:uid=10001,gid=10001 --tmpfs /tmp:uid=10001,gid=10001 \
                      -v "$WORKSPACE/source/tests:/tests:ro" "$APP_IMAGE" \
                      python -m unittest discover -s /tests -p test_app.py -v > reports/unit-tests.txt 2>&1
                    cat reports/unit-tests.txt
                    echo 'PASS: application workflow tests'
                    docker image save --output "$WORKSPACE/image.tar" "$APP_IMAGE"
                    docker run --rm --cpus 2 --memory 1g \
                      -v "$WORKSPACE:/work:ro" -v "$WORKSPACE/reports:/out" \
                      -v quality_trivy_cache:/root/.cache/trivy "$TRIVY_IMAGE" \
                      image --input /work/image.tar --exit-code 1 --severity HIGH,CRITICAL \
                      --scanners vuln --format json --output /out/trivy-image.json
                    echo 'PASS: dependency and image vulnerability gates'
                '''
            }
        }
        stage('4 - Controlled deployment') {
            when { expression { env.JOB_NAME == 'release/sprint4-main' && params.SOURCE_REF == 'main' } }
            steps {
                withCredentials([
                    string(credentialsId: 'prod-deploy-key', variable: 'PROD_DEPLOY_KEY'),
                    usernamePassword(credentialsId: 'registry-writer', usernameVariable: 'REGISTRY_USER', passwordVariable: 'REGISTRY_PASSWORD')
                ]) {
                    sh '''
                        set +x
                        set -eu
                        test -n "$PROD_DEPLOY_KEY"
                        export DOCKER_CONFIG="$(mktemp -d)"
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        printf '%s' "$REGISTRY_PASSWORD" | docker login "$REGISTRY" --username "$REGISTRY_USER" --password-stdin
                        docker push "$APP_IMAGE"
                        APP_IMAGE="$(docker image inspect "$APP_IMAGE" --format '{{index .RepoDigests 0}}')"
                        export APP_IMAGE
                        docker compose -p devsecops-target -f /opt/quality/deploy.yml up -d --no-build --wait --wait-timeout 120
                        printf '%s\n' "$APP_IMAGE" > reports/deployed-image.txt
                        printf '%s\n' "$COMMIT_SHA" > reports/deployed-commit.txt
                        echo 'PASS: scanned digest deployed healthy'
                    '''
                }
            }
        }
    }
    post {
        always { archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true, fingerprint: true }
    }
}
