pipeline {
    agent any

    triggers { githubPush() }

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    parameters {
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '10', description: 'Time to verify the app and monitoring before cleanup')
        booleanParam(name: 'SKIP_CLEANUP', defaultValue: false, description: 'Keep everything running for the experiments')
    }

    environment {
        DOCKERHUB_USER = 'asadalishah1'
        SERVICES = 'frontend product-service order-service'
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def scmInfo = checkout scm
                    env.IMAGE_TAG = "${env.BUILD_NUMBER}-${scmInfo.GIT_COMMIT.take(7)}"
                    echo "Repository : ${scmInfo.GIT_URL}"
                    echo "Branch     : ${scmInfo.GIT_BRANCH}"
                    echo "Commit     : ${scmInfo.GIT_COMMIT}"
                }
                sh 'git log -1 --oneline && git status --short && echo "Checkout successful"'
                sh 'rm -rf reports && mkdir -p reports'
            }
        }

        stage('Code Build') {
            agent { docker { image 'python:3.12-slim'; reuseNode true } }
            steps {
                sh '''
                    export HOME="$WORKSPACE/.home"
                    for s in $SERVICES; do
                        echo "=== Building $s ==="
                        python -m venv ".venv/$s"
                        ".venv/$s/bin/pip" install -q -r "services/$s/requirements.txt" -r requirements-test.txt
                        ".venv/$s/bin/python" -m compileall -q "services/$s"
                    done
                '''
            }
        }

        stage('Unit Tests') {
            agent { docker { image 'python:3.12-slim'; reuseNode true } }
            steps {
                sh '''
                    failed=0
                    for s in $SERVICES; do
                        echo "=== Testing $s ==="
                        ".venv/$s/bin/python" -m pytest "services/$s/tests" -p no:cacheprovider \
                            --junitxml="reports/unit-$s.xml" || failed=1
                    done
                    exit $failed
                '''
            }
            post { always { junit 'reports/unit-*.xml' } }
        }

        stage('Docker Images') {
            steps {
                sh '''
                    for s in $SERVICES; do
                        docker build --build-arg APP_VERSION="$IMAGE_TAG" \
                            -t "$DOCKERHUB_USER/shop-$s:$IMAGE_TAG" \
                            -t "$DOCKERHUB_USER/shop-$s:latest" "services/$s"
                    done
                '''
                script {
                    docker.withRegistry('https://index.docker.io/v1/', 'dockerhub-creds') {
                        sh '''
                            for s in $SERVICES; do
                                docker push "$DOCKERHUB_USER/shop-$s:$IMAGE_TAG"
                                docker push "$DOCKERHUB_USER/shop-$s:latest"
                            done
                        '''
                    }
                }
            }
        }

        stage('Functional Tests (Selenium)') {
            steps {
                sh '''
                    export HOST_UID=$(id -u) HOST_GID=$(id -g)
                    docker compose -f docker-compose.test.yml up -d --no-build --wait frontend selenium
                    docker compose -f docker-compose.test.yml run --rm tests
                '''
            }
            post {
                always {
                    sh 'docker compose -f docker-compose.test.yml logs --no-color > reports/compose.log 2>&1 || true'
                    sh 'docker compose -f docker-compose.test.yml --profile test down -v --remove-orphans || true'
                    junit allowEmptyResults: true, testResults: 'reports/functional.xml'
                    archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/**'
                }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                withCredentials([string(credentialsId: 'shop-db-password', variable: 'DB_PASSWORD')]) {
                    sh 'bash scripts/deploy.sh "$IMAGE_TAG"'
                }
            }
        }

        stage('Monitoring (Prometheus + Grafana)') {
            steps {
                withCredentials([string(credentialsId: 'grafana-admin-password', variable: 'GRAFANA_PASSWORD')]) {
                    sh 'bash scripts/deploy-monitoring.sh'
                }
            }
        }

        stage('Cleanup') {
            when { expression { !params.SKIP_CLEANUP } }
            steps {
                echo "Waiting ${params.CLEANUP_DELAY_MINUTES} minutes so the application and dashboards can be verified"
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                sh 'bash scripts/cleanup.sh "$IMAGE_TAG"'
            }
        }
    }

    post {
        success { echo "Pipeline succeeded. Image tag: ${env.IMAGE_TAG}" }
        failure { echo 'Pipeline failed. Stages after the failing one were not executed.' }
    }
}
