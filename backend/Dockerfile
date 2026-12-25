# Build kubelogin from the official tagged source with a patched Go toolchain.
# Go 1.26.12 addresses the standard-library findings reported for the upstream binary.
FROM golang:1.26.12-bookworm AS kubelogin-builder

ARG KUBELOGIN_VERSION=v0.2.23
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "${KUBELOGIN_VERSION}" https://github.com/Azure/kubelogin.git /src
WORKDIR /src
RUN go mod edit -require=golang.org/x/net@v0.64.0 \
    && go mod tidy \
    && test "$(go env GOVERSION)" = "go1.26.12" \
    && CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -buildvcs=false \
       -ldflags "-s -w -X main.gitTag=${KUBELOGIN_VERSION}" \
       -o /out/kubelogin . \
    && go version -m /out/kubelogin > /tmp/buildinfo \
    && grep -F "golang.org/x/net" /tmp/buildinfo \
    && grep -E 'golang\.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /tmp/buildinfo

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates gnupg unzip \
    && rm -rf /var/lib/apt/lists/*

# Azure CLI ships its own Python runtime under /opt/az. Patch every bundled
# site-packages directory; do not assume a fixed Python minor version.
RUN curl -fsSL https://aka.ms/InstallAzureCLIDeb | bash \
    && for site in /opt/az/lib/python*/site-packages; do \
         [ -d "$site" ] || continue; \
         find "$site" -mindepth 1 -maxdepth 1 \
           \( -name 'semver' -o -name 'semver-*.dist-info' \
              -o -name 'setuptools' -o -name 'setuptools-*.dist-info' \) \
           -exec rm -rf {} +; \
         python -m pip install --no-cache-dir --no-deps --upgrade \
           --target="$site" "semver==3.2.2" "setuptools>=78.1.1"; \
       done \
    && az version \
    && python -c "from email.parser import Parser; from pathlib import Path; root=Path('/opt/az'); ms=[Parser().parsestr(f.read_text()) for f in root.rglob('*.dist-info/METADATA')]; d=[(m.get('Name','').lower(),m.get('Version','')) for m in ms]; sem=[v for n,v in d if n=='semver']; st=[v for n,v in d if n=='setuptools']; assert sem and all(v=='3.2.2' for v in sem), sem; assert st and all(tuple(map(int,v.split('.'))) >= (78,1,1) for v in st), st"

ARG KUBECTL_MINOR=v1.32
RUN curl -fsSL "https://pkgs.k8s.io/core:/stable:/${KUBECTL_MINOR}/deb/Release.key" \
      | gpg --dearmor -o /usr/share/keyrings/kubernetes-apt-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${KUBECTL_MINOR}/deb/ /" \
      > /etc/apt/sources.list.d/kubernetes.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends kubectl \
    && kubectl version --client=true \
    && rm -rf /var/lib/apt/lists/*

COPY --from=kubelogin-builder /out/kubelogin /usr/local/bin/kubelogin
RUN kubelogin --version

COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel \
    && pip install -r requirements.txt \
    && pip check \
    && python -m pip uninstall -y pip \
    && rm -rf /opt/az/lib/python*/site-packages/pip \
              /opt/az/lib/python*/site-packages/pip-*.dist-info \
    && az version
COPY . .
RUN mkdir -p /app/data /app/logs /app/reports \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
