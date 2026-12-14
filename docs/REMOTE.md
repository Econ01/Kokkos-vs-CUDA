# Optional Fedora remote utility

`scripts/remote_fedora.py` lets a macOS client synchronize and operate the Fedora checkout over SSH. Fedora remains the only build and benchmark target; macOS has no CMake preset and supplies no timings.

The utility supports fixed check, Git fast-forward synchronization, build, run, test, and result-fetch operations. It does not provide arbitrary remote shell execution.

## Configuration

Create key-based SSH access with an alias named `fedora`, then:

```bash
cp remote.example.json remote.local.json
```

Edit the ignored local file:

```json
{
  "host": "fedora",
  "remote_repo": "/absolute/path/to/Kokkos-vs-CUDA",
  "timeout": 300
}
```

Command-line `--host` and `--remote-repo` options or `KVC_SSH_HOST` and `KVC_REMOTE_REPO` override the file. Credentials, private keys, and machine-specific values remain outside Git.

## Common operations

```bash
# Read-only environment and revision comparison
python3 scripts/remote_fedora.py check

# After pushing the desired commit: clean checkouts, main branch, ff-only
python3 scripts/remote_fedora.py sync

# Clean local and remote checkouts must match
python3 scripts/remote_fedora.py build --preset fedora-cuda
python3 scripts/remote_fedora.py test --preset fedora-cuda --verbose

# Run an actual STREAM target directly
python3 scripts/remote_fedora.py run \
  --target stream_cuda_baseline --preset fedora-cuda
python3 scripts/remote_fedora.py run \
  --target stream_kokkos_baseline --preset fedora-cuda
python3 scripts/remote_fedora.py run \
  --target stream_baseline_benchmark --preset fedora-cuda

# Retrieve curated or disposable results without deleting local files
python3 scripts/remote_fedora.py fetch results/<run-id>
```

Use `--timeout 3600` before the operation for a longer build, or `--dry-run` to print commands without executing them. Fetch destinations must be empty and paths must remain beneath `results/` or `run/`.

The script uses `BatchMode=yes`, strict host-key checking, argument lists without local `shell=True`, and fast-forward-only Git synchronization. It never resets a checkout or uses destructive rsync deletion.

Run its local unit tests with:

```bash
python3 -m unittest discover -s tests -p 'test_remote_fedora.py' -v
```
