$kongCode = @'
import json, urllib.request, subprocess

urls = [
    "https://login.microsoftonline.com/common/discovery/v2.0/keys",
    "https://login.microsoftonline.com/consumers/discovery/v2.0/keys",
]

secrets_blocks = []
seen_kids = set()

for url in urls:
    jwks = json.loads(urllib.request.urlopen(url).read().decode())
    for k in jwks.get("keys", []):
        kid = k.get("kid")
        x5c_list = k.get("x5c", [])
        if not kid or not x5c_list or kid in seen_kids:
            continue
        seen_kids.add(kid)
        cert = f"-----BEGIN CERTIFICATE-----\n{x5c_list[0]}\n-----END CERTIFICATE-----\n"
        pub_key = subprocess.check_output(["openssl", "x509", "-pubkey", "-noout"], input=cert.encode()).decode().strip()
        indented_key = "\n".join("          " + line for line in pub_key.splitlines())
        secrets_blocks.append(
            f'      - key: "{kid}"\n'
            f'        algorithm: RS256\n'
            f'        secret: "dummy"\n'
            f'        rsa_public_key: |\n'
            f'{indented_key}'
        )

secrets_yaml = "\n".join(secrets_blocks)

services_spec = [
    ("ms-appointments", "http://ms_appointments:8080", '["/api/atenciones"]', "false"),
    ("ms-appointments-alias", "http://ms_appointments:8080/api/atenciones", '["/api/appointments"]', "true"),
    ("ms-audit", "http://ms_audit:8081", '["/api/audit", "/api/auditoria"]', "false"),
    ("ms-catalog", "http://ms_catalog:8082", '["/api/catalog", "/api/catalogo"]', "false"),
    ("ms-notify", "http://ms_notify:8083", '["/api/notify"]', "false"),
    ("ms-report", "http://ms_report:8084", '["/api/report", "/api/reportes"]', "false"),
    ("ms-rabbitmq-admin", "http://ms_rabbitmq_admin:8085", '["/api/queues"]', "false"),
    ("ms-kafka-admin", "http://ms_kafka_admin:8086", '["/api/kafka"]', "false"),
]

services_blocks = []
for name, url, paths, strip in services_spec:
    services_blocks.append(
        f'  - name: {name}\n'
        f'    url: {url}\n'
        f'    routes:\n'
        f'      - name: route-{name}\n'
        f'        paths: {paths}\n'
        f'        strip_path: {strip}\n'
        f'        preserve_host: true\n'
        f'    plugins:\n'
        f'      - name: cors\n'
        f'      - name: jwt\n'
        f'        config:\n'
        f'          key_claim_name: "kid"\n'
        f'          claims_to_verify: ["exp"]\n'
        f'          run_on_preflight: false'
    )

kong_cfg = (
    '_format_version: "3.0"\n'
    'consumers:\n'
    '  - username: microsoft-entra-id\n'
    '    jwt_secrets:\n'
    f'{secrets_yaml}\n'
    'services:\n'
    + "\n".join(services_blocks) + "\n"
)

with open("kong/kong.yml", "w", encoding="utf-8") as f:
    f.write(kong_cfg)
print(f"kong.yml generado con {len(secrets_blocks)} claves RSA")
'@

[System.IO.File]::WriteAllText("C:\VidaSalud\kong\build_kong.py", $kongCode)
git -C C:\VidaSalud\kong status -s
git -C C:\VidaSalud\kong add build_kong.py
git -C C:\VidaSalud\kong commit -m "fix(kong): agregar preserve_host y llaves RSA de consumers"
git -C C:\VidaSalud\kong push