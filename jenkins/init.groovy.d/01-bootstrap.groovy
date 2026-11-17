import hudson.model.Node
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.GitSCM
import hudson.plugins.git.UserRemoteConfig
import hudson.security.FullControlOnceLoggedInAuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import hudson.security.csrf.DefaultCrumbIssuer
import jenkins.model.Jenkins
import jenkins.model.JenkinsLocationConfiguration
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob

def instance = Jenkins.get()
def password = System.getenv('JENKINS_ADMIN_PASSWORD')
if (!password || password.length() < 20) {
    throw new IllegalStateException('Generate .env with scripts/lab.py init first')
}

// Reset the local lab account to the configured password on every startup.
def realm = new HudsonPrivateSecurityRealm(false)
realm.createAccount('labadmin', password)
instance.setSecurityRealm(realm)
def strategy = new FullControlOnceLoggedInAuthorizationStrategy()
strategy.setAllowAnonymousRead(false)
instance.setAuthorizationStrategy(strategy)
instance.setCrumbIssuer(new DefaultCrumbIssuer(true))
instance.setNumExecutors(1)
instance.setLabelString('docker')
instance.setMode(Node.Mode.NORMAL)
instance.setSlaveAgentPort(-1)
JenkinsLocationConfiguration.get().setUrl(System.getenv('JENKINS_PUBLIC_URL') ?: 'http://localhost:8080/')

// Initialize only once, so later sprints can change this job without being reset.
if (instance.getItem('sprint1-baseline') == null) {
    def job = instance.createProject(WorkflowJob, 'sprint1-baseline')
    def remote = new UserRemoteConfig(
        'http://gitea:3000/devsecops/target-app.git', null, null, null
    )
    def scm = new GitSCM(
        [remote], [new BranchSpec('*/main')], false, [], null, null, []
    )
    def definition = new CpsScmFlowDefinition(scm, 'Jenkinsfile')
    definition.setLightweight(true)
    job.setDefinition(definition)
    job.setDescription('Sprint 1: build, push and deploy; no security scan stages.')
    job.save()
}
instance.save()
println('Sprint 1 lab account and docker executor configured; baseline job ready.')

