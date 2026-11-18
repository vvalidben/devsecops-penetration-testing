import groovy.json.JsonSlurper
import hudson.model.*
import hudson.security.*
import hudson.security.csrf.DefaultCrumbIssuer
import hudson.slaves.*
import jenkins.model.*
import com.cloudbees.hudson.plugins.folder.Folder
import com.cloudbees.plugins.credentials.*
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl
import org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl
import hudson.util.Secret
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob

def instance = Jenkins.get()
def realm = new HudsonPrivateSecurityRealm(false)
realm.createAccount('labadmin', new File('/run/secrets/admin_password').text.trim())
realm.createAccount('labdeveloper', new File('/run/secrets/developer_password').text.trim())
instance.setSecurityRealm(realm)
def legacyUser = User.getById('labbuilder', false)
if (legacyUser != null) { legacyUser.delete() }
def strategy = new ProjectMatrixAuthorizationStrategy()
strategy.add(Jenkins.ADMINISTER, 'labadmin')
strategy.add(Jenkins.READ, 'labdeveloper')
strategy.add(Item.READ, 'labdeveloper')
strategy.add(View.READ, 'labdeveloper')
instance.setAuthorizationStrategy(strategy)
instance.setCrumbIssuer(new DefaultCrumbIssuer(true))
instance.setNumExecutors(0)
instance.setSlaveAgentPort(-1)
JenkinsLocationConfiguration.get().setUrl(System.getenv('JENKINS_PUBLIC_URL'))
instance.getGlobalNodeProperties().getAll(EnvironmentVariablesNodeProperty.class).each {
    it.getEnvVars().remove('PROD_DEPLOY_KEY')
}
['sprint1-baseline', 'sprint2-unverified'].each {
    def old = instance.getItem(it)
    if (old != null) { old.setDisabled(true); old.save() }
}
def launcher = new JNLPLauncher()
launcher.setWebSocket(true)
def oldAgent = instance.getNode('quality-agent')
if (oldAgent != null) { instance.removeNode(oldAgent) }
def node = instance.getNode('quality-agent-v4')
if (node == null) {
    node = new DumbSlave('quality-agent-v4', '/workspace', launcher)
    instance.addNode(node)
}
node.setNumExecutors(1)
node.setLabelString('quality')
node.setMode(Node.Mode.EXCLUSIVE)
node.save()
def pipeline = new File('/opt/quality/Jenkinsfile').text
['release', 'checks'].each { name ->
    def folder = instance.getItem(name)
    if (folder == null) { folder = instance.createProject(Folder.class, name) }
    def jobName = name == 'release' ? 'sprint4-main' : 'sprint4-checks'
    def job = folder.getItem(jobName)
    if (job == null) { job = folder.createProject(WorkflowJob.class, jobName) }
    job.setDefinition(new CpsFlowDefinition(pipeline, true))
    job.addProperty(new ParametersDefinitionProperty(new StringParameterDefinition('SOURCE_REF', 'main')))
    if (name == 'checks') {
        def permissions = new AuthorizationMatrixProperty([:])
        permissions.add(Item.BUILD, 'labdeveloper')
        permissions.add(Item.CANCEL, 'labdeveloper')
        job.addProperty(permissions)
    }
    job.setDescription('Administrator-owned quality pipeline. Branch-provided Jenkinsfiles are not executed.')
    if (name == 'release') {
        job.addProperty(new org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty([
            new hudson.triggers.SCMTrigger('H/2 * * * *')
        ]))
    }
    job.save()
    if (name == 'release') {
        def values = new JsonSlurper().parse(new File('/run/secrets/credentials.json'))
        def store = folder.getProperties().get(com.cloudbees.hudson.plugins.folder.properties.FolderCredentialsProvider.FolderCredentialsProperty.class)
        // Use the folder's CredentialsProvider store (GLOBAL means this folder and its descendants).
        def credentialStore = CredentialsProvider.lookupStores(folder).find { it.getContext() == folder }
        if (credentialStore == null) {
            folder.getProperties().add(new com.cloudbees.hudson.plugins.folder.properties.FolderCredentialsProvider.FolderCredentialsProperty([]))
            credentialStore = CredentialsProvider.lookupStores(folder).find { it.getContext() == folder }
        }
        def entries = [
            new StringCredentialsImpl(CredentialsScope.GLOBAL, 'prod-deploy-key', 'Release job only', Secret.fromString(values.deploy_key)),
            new UsernamePasswordCredentialsImpl(CredentialsScope.GLOBAL, 'registry-writer', 'Dedicated local app registry', values.registry_user, values.registry_password)
        ]
        entries.each { entry ->
            def old = credentialStore.getCredentials(Domain.global()).find { it.id == entry.id }
            if (old == null) { credentialStore.addCredentials(Domain.global(), entry) }
            // Bootstrap only: preserve later rotations made in Jenkins Credentials.
        }
    }
    folder.save()
}
instance.save()
println('Sprint 4: controller executors=0, dedicated agent, restricted jobs and folder-scoped credentials configured.')
