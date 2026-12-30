# Wisecow on Kubernetes

Open Wisecow in a browser and a cow drawn with text gives you a short fortune. The [original app](https://github.com/nyrahul/wisecow/tree/32b220c9deecb46d621f6c849599d838b39ad488) uses two command-line tools. `fortune` picks the message and `cowsay` draws the cow.

This project packages the app with Docker, runs two copies on Kubernetes and tests whether the page works. It also includes two Python scripts for checking a website and reading access logs.

## Run the app

Use Docker with Linux containers and Python 3.10 or later. Open a terminal in the folder that contains the [Dockerfile](Dockerfile). On Windows, use `python` for `python3` and `curl.exe` for `curl` in PowerShell.

```sh
docker build -t wisecow:local .
docker run --rm -p 127.0.0.1:4499:4499 wisecow:local
```

The first command builds an image with the app and its tools. The second starts a container and connects port 4499 on your computer to port 4499 in the container.

Open [http://127.0.0.1:4499/](http://127.0.0.1:4499/). Leave the container running and use a second terminal for the checks below.

## Check the page and read the logs

**Is the website up?** The [health checker](scripts/health_check.py) follows redirects and reports the final HTTP status.

```sh
python3 scripts/health_check.py http://127.0.0.1:4499/ --timeout 5
```

A working page returns `UP HTTP 200`. A final 2xx status gives exit code 0. An error such as `DOWN HTTP 503`, a timeout or a failed connection gives exit code 1. This lets another program use the result.

**Which pages get the most requests?** The [log analyzer](scripts/log_analyzer.py) reads Apache or Nginx logs one line at a time. It counts 404 errors and lists the busiest paths and client IP addresses.

```sh
python3 scripts/log_analyzer.py tests/fixtures/access.log --top 3
```

The [sample log](tests/fixtures/access.log) contains six valid requests, two 404 errors and one unreadable line. The busiest path is `/` with three requests. The script counts `/?lang=en` as a visit to `/` because it groups requests by the part before the question mark.

## Test the project

```sh
python3 -B -m unittest discover -s tests -v
python3 tests/smoke.py
```

The [nine script tests](tests/test_scripts.py) use sample data and a small local web server. The [four app tests](tests/smoke.py) check the cow on the page, headers for HEAD and the 405 response for POST. The last test uses four workers to send eight requests in total.

Checking the page content matters. An empty page could still return HTTP 200. The app tests look for the cow's eyes and horns inside the formatted text.

## Run two copies on Kubernetes

Each copy runs in a pod. The [Deployment](k8s/deployment.yaml) keeps two pods running. The [Service](k8s/service.yaml) gives them one address and routes traffic to pods that pass a readiness check. If a pod is removed, Kubernetes starts another one and the Service picks it up when it is ready.

For a local cluster, install [k3d](https://k3d.io/) and kubectl. These commands create a cluster and copy the Docker image into it.

```sh
k3d cluster create wisecow
k3d image import wisecow:local -c wisecow
kubectl config current-context
```

Check that the current context is `k3d-wisecow`. The next commands create a namespace to group the project resources, apply the configuration and show the running pods.

```sh
kubectl create namespace wisecow --dry-run=client -o yaml | kubectl apply -f -
kubectl -n wisecow apply -k k8s
kubectl -n wisecow rollout status deployment/wisecow --timeout=180s
kubectl -n wisecow get pods,svc,endpointslices
kubectl -n wisecow port-forward service/wisecow 14499:4499
```

Look for two ready pods and two addresses in the EndpointSlice. The last command lets you reach the app through the Service. In another terminal, run `python3 scripts/health_check.py http://127.0.0.1:14499/`. Expect `UP HTTP 200`.

## How updates work

[GitHub Actions](.github/workflows/ci.yml) checks the Python scripts and Kubernetes files, builds the image and tests the running app. On a successful push it uploads the tested image to GitHub Container Registry. The image tag is the Git commit ID, so each build can be traced back to its code.

The two challenge tasks are covered below. HTTPS can run locally. Automatic deployment needs a cluster that GitHub Actions can reach.

<details>
<summary>Set up HTTPS with a local test certificate</summary>

The [Ingress](k8s/ingress.yaml) tells Traefik to accept HTTPS requests for `wisecow.local` and send them to the Wisecow Service on port 4499. Traefik handles the encrypted connection. Inside the cluster, the Service uses HTTP.

Use OpenSSL 1.1.1 or later to create a two-day test certificate. Keep the private key out of Git. The cluster stores the certificate and key in a Kubernetes Secret.

```sh
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -keyout wisecow.key -out wisecow.crt -subj "/CN=wisecow.local" -addext "subjectAltName=DNS:wisecow.local"
kubectl -n wisecow create secret tls wisecow-tls --cert=wisecow.crt --key=wisecow.key --dry-run=client -o yaml | kubectl apply -f -
kubectl -n wisecow apply -f k8s/ingress.yaml
kubectl -n kube-system port-forward service/traefik 18443:443
```

In another terminal, use the certificate to check the hostname and retrieve the page.

```sh
curl --noproxy "*" --cacert wisecow.crt --resolve wisecow.local:18443:127.0.0.1 https://wisecow.local:18443/
```

For a public website, update both host fields in the Ingress and use a certificate issued for that domain.

</details>

<details>
<summary>Enable automatic deployment from the main branch</summary>

1. Create the `wisecow` namespace on a cluster that the GitHub runner can reach. Make the image package public or give the cluster permission to pull it using a registry secret.
2. In the GitHub `production` environment, save the cluster connection file as a secret named `KUBE_CONFIG`. Use a deployment account with permission to apply and watch the resources in this namespace.
3. Set the repository variable `DEPLOY_ENABLED` to `true`. To include HTTPS, set up Traefik and the `wisecow-tls` Secret, then set `ENABLE_TLS` to `true`.

GitHub checks that the build still matches the latest commit on `main`. It deploys the image by its digest, a unique identifier for the exact image that passed the tests. Kubernetes starts replacement pods and waits for them to become ready before retiring the old ones.

Check progress with `kubectl -n wisecow rollout status deployment/wisecow`. To return to the previous revision, run `kubectl -n wisecow rollout undo deployment/wisecow`.

</details>

## Test results

Local checks on 30 December 2026 used Docker 28.4.0, K3s v1.34.3+k3s1, Traefik 3.5.1 and Python 3.13.4.

| What was checked | Result |
| --- | --- |
| Container | The app ran as user 10001 with a read-only filesystem and all Linux capabilities dropped. |
| Web page | All four tests passed in Docker and again through the Kubernetes Service. Four workers sent eight requests and received eight complete pages. |
| Python scripts | All nine tests passed, including redirects, 404 and 503 errors, timeouts, dropped connections and invalid log lines. |
| Pod recovery | Kubernetes replaced a removed pod. Both pods became ready and the HTTPS page returned 200. |
| HTTPS | The certificate matched `wisecow.local` over TLS 1.3. Plain HTTP and a different host returned 404. |
| Image update | The local registry returned the same digest as the built image. Both pods became ready after switching from the tag to that digest. |
| GitHub Actions | The workflow passed actionlint 1.7.9. The Actions tab shows build and publishing results for each push. Deployment runs only when enabled. |

After testing, stop the local terminal sessions with Ctrl+C. To remove the dedicated k3d cluster, run `k3d cluster delete wisecow`.

## Source and changes

[Wisecow](https://github.com/nyrahul/wisecow) uses the [Apache License 2.0](LICENSE). The adapted [Bash script](wisecow.sh) uses `socat` to handle each connection separately. This allows the browser and Kubernetes to check the app at the same time. The script also escapes special characters so the browser displays the cow correctly.
