// INTENTIONAL Sprint 2 misconfigurations for the loopback-only local lab.
import hudson.model.ParametersDefinitionProperty
import hudson.model.StringParameterDefinition
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.GitSCM
import hudson.plugins.git.UserRemoteConfig
import hudson.slaves.EnvironmentVariablesNodeProperty
import jenkins.model.Jenkins
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob

def instance = Jenkins.get()
def globals = instance.getGlobalNodeProperties()
def variables = globals.get(EnvironmentVariablesNodeProperty.class)
if (variables == null) {
    variables = new EnvironmentVariablesNodeProperty()
    globals.add(variables)
}
// Plain environment entries have neither credential masking nor branch scope.
variables.getEnvVars().put('PROD_DEPLOY_KEY', 'SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY')

// Sprint 1's "logged-in users can do anything" strategy makes this nominal
// build operator a Jenkins administrator too. This password is a lab fixture.
instance.getSecurityRealm().createAccount('labbuilder', 'Sprint2_FakeBuilderPassword!')

def job = instance.getItem('sprint2-unverified')
if (job == null) {
    job = instance.createProject(WorkflowJob, 'sprint2-unverified')
}
job.addProperty(new ParametersDefinitionProperty(
    new StringParameterDefinition('BUILD_REF', 'refs/remotes/origin/main',
        'INTENTIONALLY UNRESTRICTED: any fetched branch or Gitea PR head ref')
))
def remote = new UserRemoteConfig(
    'http://gitea:3000/devsecops/target-app.git', 'origin',
    '+refs/heads/*:refs/remotes/origin/* +refs/pull/*/head:refs/remotes/origin/pr/*', null
)
def scm = new GitSCM([remote], [new BranchSpec('${BUILD_REF}')], false, [], null, null, [])
def definition = new CpsScmFlowDefinition(scm, 'Jenkinsfile')
// Parameter expansion must select the Jenkinsfile from the requested ref too.
definition.setLightweight(false)
job.setDefinition(definition)
job.setDescription('Sprint 2: unreviewed refs execute their Jenkinsfile with global fake secrets and Docker socket access.')
job.save()
instance.save()
println('Sprint 2 applied: fake global variable, overprivileged labbuilder, unrestricted ref job.')
