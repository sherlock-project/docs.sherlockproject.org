---
title: Installation
icon: download
---

<div class="tabs" markdown="1">

<div class="tab" data-title="PyPI (pip)" markdown="1">

<div class="callout info" markdown="1">
This is an officially supported package, maintained by a member of the Sherlock Project itself.
</div>

[pipx](https://pipx.pypa.io/) is often recommended over pip, having more predictable behavior.
```bash
pipx install sherlock-project
```

<div class="callout note" markdown="1">
For those who prefer classic pip, it's very similar. Userspace is recommended.

```bash
pip install --user sherlock-project
```
</div>

That's it! You can now run sherlock from anywhere.

```bash
sherlock --version
```

</div>

<div class="tab" data-title="Brew" markdown="1">

<div class="callout info" markdown="1">
This package is not officially supported, but it's maintained by a trusted packager.
</div>

```bash
brew install sherlock
```

That's it! You can now run sherlock from anywhere.

```bash
sherlock --version
```

</div>

<div class="tab" data-title="Apt" markdown="1">

<div class="callout info" markdown="1">
This package is not officially supported, but it's maintained under the trusted purview of the Debian Security Tools Packaging Team. The ParrotOS image is maintained by the ParrotOS team.

We may begin to officially support this package in the future.
</div>

Supported distributions are __Kali__ and __ParrotOS__. Work is underway to support Debian, Ubuntu, and others.
```bash
sudo apt install sherlock
```

That's it! You can now run sherlock from anywhere.

```bash
sherlock --version
```

</div>

<div class="tab" data-title="Dnf" markdown="1">

<div class="callout info" markdown="1">
This is an officially supported package, maintained by a member of the Sherlock Project itself.

Sherlock has out-of-the-box support for Fedora. Enterprise Linux support through EPEL is __planned__.
Enterprise Linux distributions are RHEL, CentOS, Alma, Rocky, Oracle, and Scientific.
</div>

```bash
sudo dnf install sherlock-project
```

That's it! You can now run sherlock from anywhere.

```bash
sherlock --version
```

</div>

<div class="tab" data-title="BlackArch" markdown="1">

<div class="callout info" markdown="1">
This package is not officially supported, but still closely follows our release cycle.
</div>

```bash
sudo pacman -S sherlock
```

That's it! You can now run sherlock from anywhere.

```bash
sherlock --version
```

</div>

<div class="tab" data-title="Docker" markdown="1">

<div class="callout info" markdown="1">
This is an officially supported image, maintained by a member of the Sherlock Project itself.
</div>

```bash
docker pull sherlock/sherlock
```

<div class="callout note" markdown="1">
Sherlock doesn't yet have context detection. It's recommended that Docker containers be ran with option `-o /opt/sherlock/results/{user123}.txt` (replace `{user123}`) when an output file is desired at the mounted volume (as seen in the compose). This has no effect on stdout, which functions as expected out of the box.
</div>

```bash
# One-off searches
docker run --rm -t sherlock/sherlock user123

# If you need to save the output file... (modify as needed)
# Output file will land in ${pwd}/results
docker run --rm -t -v "$PWD/results:/opt/sherlock/results" sherlock/sherlock -o /opt/sherlock/results/text.txt user123
```

```bash
# At any time, you may update the image via this command
docker pull sherlock/sherlock
```

## Using compose

```yml
version: "3"
services:
sherlock:
container_name: sherlock
image: sherlock/sherlock
volumes:
  - ./sherlock/:/opt/sherlock/results/
```

```bash
docker compose run sherlock user123
```

## Build image from source (useful for contributors)

```bash
# Assumes ${pwd} is repository root
docker build -t sherlock .
docker run --rm -t sherlock user123
```

</div>

<div class="tab" data-title="GitHub" markdown="1">

<div class="callout info" markdown="1">
While this method uses the official repository, it's not an officially supported installation method. This method is recommended for contributors, packagers, and other users who need access to the source code.
</div>

```bash
git clone https://github.com/sherlock-project/sherlock.git
cd sherlock
virtualenv .
source bin/activate
```

## Build live package from source (useful for contributors)

Building an editable (or live) package links the entry point to your current directory, rather than to the standard install location. This is often useful when working with the code base, as changes are reflected immediately without reinstallation.

Note that the version number will be 0.0.0 for pipx local builds unless manually changed in the pyproject file (it will prompt the user for an update).

```bash
pipx install -e .
```

## Run package from source (without installing)

If you'd rather not install directly to your system, you can import the module at runtime with -m.

```bash
python3 -m sherlock_project user123 user789
```

</div>

</div>
