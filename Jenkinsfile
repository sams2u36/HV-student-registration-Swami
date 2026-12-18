pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 20, unit: 'MINUTES')
    }

    triggers { githubPush() }

    environment {
        AWS_REGION   = 'ap-south-1'
        ECR_REGISTRY = '683872723526.dkr.ecr.ap-south-1.amazonaws.com'
        ECR_REPO     = 'student-registration'
        CONTAINER    = 'student-app'
        APP_PORT     = '5000'
        NOTIFY_TO    = 'sams2u36@gmail.com'
    }

    stages {
        stage('Checkout') {
            steps {
                script { env.CURRENT_STAGE = 'checkout' }
                checkout scm
                script {
                    env.GIT_SHA     = sh(returnStdout: true, script: 'git rev-parse --short=8 HEAD').trim()
                    env.GIT_FULL    = sh(returnStdout: true, script: 'git rev-parse HEAD').trim()
                    env.BRANCH      = (env.GIT_BRANCH ?: 'main').replaceFirst('^origin/', '')
                    env.IMAGE_TAG   = env.GIT_SHA
                    env.IMAGE_URI   = "${env.ECR_REGISTRY}/${env.ECR_REPO}:${env.IMAGE_TAG}"
                    env.DEPLOY_TARGET = 'app-server (EC2)'
                }
            }
        }

        stage('Install dependencies') {
            steps {
                script { env.CURRENT_STAGE = 'install' }
                sh '''
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                '''
            }
        }

        stage('Test') {
            steps {
                script { env.CURRENT_STAGE = 'test' }
                withCredentials([
                    string(credentialsId: 'mongo-test-uri',  variable: 'MONGO_URI'),
                    string(credentialsId: 'flask-secret-key', variable: 'SECRET_KEY')
                ]) {
                    sh '. .venv/bin/activate && pytest -v'
                }
            }
        }

        stage('Build image') {
            steps {
                script { env.CURRENT_STAGE = 'build' }
                sh 'docker build -t $IMAGE_URI -t $ECR_REGISTRY/$ECR_REPO:latest .'
            }
        }

        stage('Push to ECR') {
            steps {
                script { env.CURRENT_STAGE = 'push' }
                sh '''
                    aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ECR_REGISTRY
                    docker push $IMAGE_URI
                    docker push $ECR_REGISTRY/$ECR_REPO:latest
                '''
            }
        }

        stage('Deploy to EC2') {
            steps {
                script { env.CURRENT_STAGE = 'deploy' }
                sshagent(credentials: ['app-ssh-key']) {
                    withCredentials([
                        string(credentialsId: 'app-host',         variable: 'APP_HOST'),
                        string(credentialsId: 'mongo-uri',        variable: 'PROD_MONGO_URI'),
                        string(credentialsId: 'flask-secret-key', variable: 'SECRET_KEY')
                    ]) {
                        script { env.DEPLOY_TARGET = "app-server (${APP_HOST})" }
                        sh('''
                            ssh -o StrictHostKeyChecking=accept-new ubuntu@$APP_HOST 'bash -s' <<REMOTE
                            set -e
                            export MONGO_URI='$PROD_MONGO_URI'
                            export SECRET_KEY='$SECRET_KEY'
                            aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ECR_REGISTRY
                            docker pull $IMAGE_URI
                            docker stop $CONTAINER || true
                            docker rm $CONTAINER || true
                            docker run -d --name $CONTAINER --restart unless-stopped -p $APP_PORT:5000 -e MONGO_URI -e SECRET_KEY $IMAGE_URI
                            docker image prune -f
                            REMOTE
                            '''.stripIndent())
                    }
                }
            }
        }

        stage('Verify deployment') {
            steps {
                script { env.CURRENT_STAGE = 'deploy (health check failed)' }
                sshagent(credentials: ['app-ssh-key']) {
                    withCredentials([string(credentialsId: 'app-host', variable: 'APP_HOST')]) {
                        sh('''
                            for i in $(seq 1 15); do
                              code=$(curl -s -o /dev/null -w '%{http_code}' http://$APP_HOST:$APP_PORT/health || true)
                              echo "Attempt $i: HTTP $code"
                              if [ "$code" = "200" ]; then exit 0; fi
                              sleep 4
                            done
                            echo "Health check failed. Container logs:"
                            ssh -o StrictHostKeyChecking=accept-new ubuntu@$APP_HOST "docker logs --tail 40 $CONTAINER" || true
                            exit 1
                        '''.stripIndent())
                    }
                }
            }
        }
    }

    post {
        success {
            emailext(
                to: env.NOTIFY_TO,
                subject: "✅ SUCCESS: ${env.JOB_NAME} #${env.BUILD_NUMBER} deployed (${env.GIT_SHA})",
                body: """Deployment succeeded.

Commit SHA : ${env.GIT_FULL}
Branch     : ${env.BRANCH}
Image tag  : ${env.IMAGE_TAG}
Image URI  : ${env.IMAGE_URI}
Deployed to: ${env.DEPLOY_TARGET}
Health     : /health returned 200

Pipeline run: ${env.BUILD_URL}
"""
            )
        }
        failure {
            emailext(
                to: env.NOTIFY_TO,
                subject: "❌ FAILED at ${(env.CURRENT_STAGE ?: 'unknown').toUpperCase()}: ${env.JOB_NAME} #${env.BUILD_NUMBER} (${env.GIT_SHA ?: 'n/a'})",
                body: """The pipeline FAILED. Nothing newer than the last good deploy was released.

Failed stage: ${env.CURRENT_STAGE ?: 'unknown'}
Commit SHA  : ${env.GIT_FULL ?: 'n/a'}
Branch      : ${env.BRANCH ?: 'n/a'}

Pipeline run: ${env.BUILD_URL}
Console log : ${env.BUILD_URL}console
(The full log is attached.)
""",
                attachLog: true
            )
        }
        always {
            sh 'docker image prune -f || true'
        }
    }
}
