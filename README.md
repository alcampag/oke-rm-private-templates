# OKE RM Private Template

Install the published [unified OKE RM stack](https://github.com/oracle-devrel/technology-engineering/tree/main/oci-and-db/cloud-native/devops-and-containers/oke/oke-rm)
as a reusable private template in your OCI tenancy. The installer does not create
stacks, clusters, network resources, or IAM policies.

[Install the private template in OCI Cloud Shell](https://cloud.oracle.com/?region=home&cs_repo_url=https%3A%2F%2Fgithub.com%2Falcampag%2Foke-rm-private-templates.git&cs_branch=main&cs_initscript_path=install-private-templates.sh&cs_readme_path=README.md&cs_open_ce=false)

## Quick Start

1. Open the button above and review the repository before authorizing cloning.
2. The link keeps Code Editor closed (`cs_open_ce=false`). If automatic execution
   does not start, run this command in Cloud Shell from the cloned repository:

   ```bash
   bash install-private-templates.sh
   ```

3. Review the summary and type `yes` to create the template.
4. In Resource Manager, create a stack and select a private template from the chosen compartment.

Oracle disables automatic script execution for untrusted GitHub repositories,
even when `cs_initscript_path` is supplied. Setting `cs_open_ce=false` changes
the interface opened, not this execution restriction.
The manual command is the supported fallback; see the
[Cloud Shell button documentation](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/code_editor_using_using_git_from_code_editor_one_click_clone.htm).

## Inputs And Defaults

| Input | Default |
| --- | --- |
| Region | Current Cloud Shell region, or OCI CLI profile region |
| Template compartment | Current tenancy OCID (root compartment); editable |
| Release version | Latest stable OKE RM release that ships `oke-rm.zip` |
| Template name | `oke-rm` |
| Confirmation | No |

The installer supports unified releases starting with 2.0.0. It downloads the
published `oke-rm.zip` and records its release version in the template description
and tags.
If the tenancy or region cannot be detected, enter it when prompted.
Kubernetes and deployment settings are configured later when creating a stack.

## Permissions And Safety

Use an identity authorized to list and create Resource Manager private templates in the
selected compartment and region. Root-compartment placement requires corresponding
permissions; choose a child compartment otherwise. Permissions are not created by this script.
Internet access to GitHub is required, as are OCI CLI and Python 3 (available in Cloud Shell).

Matching active templates created by this installer for the same version are skipped.
A name collision, different version, or customized ownership tags causes an error rather
than an overwrite. For a newer release, choose different names or manage the existing
template explicitly. Display names are not unique in OCI, so ambiguous matches also fail.
Tags record provenance, not a cryptographic guarantee that nobody has edited a template.

Check access and validate the download without creating a template:

```bash
bash install-private-templates.sh --dry-run
```

## Local Validation

```bash
bash -n install-private-templates.sh
python3 -m unittest discover -s tests
```
