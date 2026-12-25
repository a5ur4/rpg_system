#!/bin/sh
# Entrada do contêiner do portão. A marca (data/externo/marca) é o que faz o servidor tratar
# o pedido como de fora: sem ela, o portão não sobe.
set -eu

marca=$(cat /etc/cripta/marca 2>/dev/null || true)
case $marca in
    '' | *[!0-9a-f]*) marca= ;;
esac
if [ ${#marca} -ne 64 ]; then
    echo "Sem a marca do portão (data/externo/marca). Use scripts/acesso-externo.sh ligar." >&2
    exit 1
fi

umask 077
# Para o servidor: a marca e o endereço de quem pede, por cima do que o navegador mandar.
cat >/tmp/portao-api.conf <<EOF
proxy_set_header Host \$http_host;
proxy_set_header X-Cripta-Portao "$marca";
proxy_set_header X-Cripta-Ip \$ip_real;
proxy_set_header X-Forwarded-For "";
EOF
# O site não precisa de nada disso, nem do convite nem de tokens.
cat >/tmp/portao-site.conf <<'EOF'
proxy_set_header Host $http_host;
proxy_set_header X-Cripta-Portao "";
proxy_set_header X-Cripta-Ip "";
proxy_set_header Cookie "";
proxy_set_header Authorization "";
EOF
export SAUDE="${SAUDE:-127.0.0.1:8081}"
envsubst '${API} ${SITE} ${ESCUTA} ${SAUDE}' </etc/portao/nginx.conf.template >/tmp/nginx.conf
exec nginx -e /dev/stderr -c /tmp/nginx.conf -g 'daemon off;'
