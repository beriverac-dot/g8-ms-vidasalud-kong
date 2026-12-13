import json, urllib.request, subprocess

jwks = json.loads(urllib.request.urlopen("https://login.microsoftonline.com/common/discovery/v2.0/keys").read().decode())
secrets_blocks = []

for k in jwks.get("keys", []):
    kid = k.get("kid")
    x5c_list = k.get("x5c", [])
    if not kid or not x5c_list:
        continue
    cert = f"-----BEGIN CERTIFICATE-----\n{x5c_list[0]}\n-----END CERTIFICATE-----\n"
    pub_key = subprocess.check_output(["openssl", "x509", "-pubkey", "-noout"], input=cert.encode()).decode().strip()
    indented_key = "\n".join("          " + line for line in pub_key.splitlines())
    secrets_blocks.append(f'''      - key: "{kid}"
        algorithm: RS256
        secret: "dummy"
        rsa_public_key: |
{indented_key}''')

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

services_yaml = ""
for name, url, paths, strip in services_spec:
    services_yaml += f'''  - name: {name}
    url: {url}
    routes:
      - name: route-{name}
        paths: {paths}
        strip_path: {strip}
    plugins:
      - name: cors
      - name: jwt
        config:
          key_claim_name: "kid"
          claims_to_verify: ["exp"]
          run_on_preflight: false
'''

kong_cfg = f'''_format_version: "3.0"
consumers:
  - username: microsoft-entra-id
    jwt_secrets:
{secrets_yaml}
services:
{services_yaml}'''

with open("kong/kong.yml", "w", encoding="utf-8") as f:
    f.write(kong_cfg)
print(f"kong.yml generado con {len(secrets_blocks)} claves RSA por kid")
