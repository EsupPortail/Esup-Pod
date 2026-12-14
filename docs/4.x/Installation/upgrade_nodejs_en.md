---
layout: default
version: 4.x
lang: en
---

# Updating NodeJS

This procedure applies to **Debian/Ubuntu** systems where NodeJS is installed through **APT/NodeSource**. It updates the system package and the `/usr/bin/node` binary to the latest available release in the **24.x (LTS)** branch.

Administrative commands require an account with `sudo` privileges. Run the checks with the Esup-Pod deployment and runtime accounts on each affected server.

## Identify the current installation

```sh
dpkg-query -W nodejs
/usr/bin/node --version
type -a node npm corepack yarn
```

The `type -a` command helps identify parallel installations that could be used instead of the system NodeJS installation.

## Update the system package

Configure the 24.x repository using the [official NodeSource script](https://github.com/nodesource/distributions/blob/master/scripts/deb/setup_24.x). Only proceed if each command succeeds.

```sh
sudo apt-get update
sudo apt-get install ca-certificates curl gnupg

node_setup_dir=$(mktemp -d)
curl -fsSL https://deb.nodesource.com/setup_24.x -o "$node_setup_dir/setup_24.x" && sudo bash "$node_setup_dir/setup_24.x"

apt-cache policy nodejs
sudo apt-get --simulate --no-remove install nodejs
```

Check that the candidate version belongs to the **24.x** branch, comes from the NodeSource repository and that the simulation succeeds, then install the package:

```sh
sudo apt-get --no-remove install nodejs
/usr/bin/node --version
dpkg-query -W nodejs
rm -- "$node_setup_dir/setup_24.x"
rmdir -- "$node_setup_dir"
```

> The `--no-remove` option blocks the operation if it requires removing other packages. In that case, review the affected dependencies before proceeding.
{: .alert .alert-warning}

## Check user installations

If an older installation takes precedence in the `PATH` (`~/.local/share/nodejs`, `nvm`, `/usr/local`, etc.), adjust the account configuration to use `/usr/bin/node`.

After validating the system NodeJS installation, uninstall older versions using their original manager and remove command links that are no longer needed. This step is optional if no parallel installation has been identified.

## Enable Yarn and check the commands

This procedure uses **Yarn Classic 1.22.22**.

> Switching to [Yarn Modern](https://yarnpkg.com/migration/guide) requires migrating and validating the project, particularly dependency installation and static file generation.
{: .alert .alert-info}

Enable Yarn using [Corepack](https://github.com/nodejs/corepack#utility-commands), which is bundled with NodeJS 24:

```sh
sudo /usr/bin/corepack enable --install-directory /usr/bin yarn
```

### Fix broken Yarn links after the update

After updating NodeJS, the symbolic links `/usr/bin/yarn` or `/usr/bin/yarnpkg` may still point to files from the previous Corepack installation, for example under `/usr/share/nodejs/corepack/dist/`.
If the target no longer exists, `corepack enable` may fail with an error such as `ENOENT: no such file or directory, realpath '/usr/bin/yarnpkg'`.

Remove only symbolic links whose targets cannot be found, then enable Yarn again so that Corepack recreates them.

```bash
for link in /usr/bin/yarn /usr/bin/yarnpkg; do
    if [ -L "$link" ] && [ ! -e "$link" ]; then
        sudo unlink -- "$link"
    fi
done

sudo /usr/bin/corepack enable --install-directory /usr/bin yarn
```

Once Yarn has been enabled successfully, resume the procedure at the step for selecting Yarn Classic 1.22.22 and checking the commands, with each affected account.

### Select Yarn and check the commands

With each affected account, select **Yarn Classic 1.22.22** and check the commands:

```sh
hash -r
corepack install --global yarn@1.22.22
command -v node npm corepack yarn
node --version
npm --version
yarn --version
```

Expected results:

* `node` uses `/usr/bin/node` and reports a `v24.x` version.
* `npm`, `corepack` and `yarn` use the system commands under `/usr/bin`.
* Yarn reports `1.22.22`. If the project specifies a version in the `packageManager` field of its `package.json`, that version takes precedence in Corepack.

## Validate Esup-Pod

From the root of the Esup-Pod repository, using the project account, run the JavaScript tests if your version contains `pod/**/*.test.cjs` files:

```sh
node --test $(git ls-files 'pod/**/*.test.cjs')
```

If NodeJS services were already running, restart them so that they use the new binary. First adjust their configuration if it contains the path to an older installation, then run `sudo systemctl daemon-reload` if a systemd unit has been modified.

Containers have their own NodeJS installation: rebuild the affected images and recreate the containers.
