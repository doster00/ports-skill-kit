# Tailscale no dArkOS (RG43H e afins)

Acesso remoto ao console por SSH de qualquer lugar, para alguém (ou um agente de IA) ajudar.
Testado no RG43H (dArkOS RG43H 1.13, kernel 5.10.226) em 09/12/2026: login por QR no celular e SSH pela tailnet funcionando.

## Instalar
- Copie `Tailscale.sh` para `/roms/tools/` e a pasta `tailscale/` para `/roms/tools/tailscale/`.
- Ponha `tailscale` e `tailscaled` (pacote `tailscale_<versão>_arm64.tgz` de pkgs.tailscale.com/stable) em `/roms/tools/tailscale/bin/`.
- Tudo fica em `/roms` (sobrevive ao OTA). O serviço de boot (`/etc/systemd/system/tailscale-handheld.service`) é criado pelo menu.

## Usar (só console + celular)
Ferramentas → Tailscale → **Turn on / Log in** → aparece um QR → escaneie com o celular e faça login → "Connected!" com o IP 100.x.
Ative **Start on boot** para reconectar sozinho.

## Dar acesso a quem vai ajudar
- Quem ajuda está na **mesma conta**: basta o IP 100.x.
- Conta **diferente**: no painel do Tailscale, Share do aparelho para a conta de quem ajuda.
- Sem conta: mande o **link** de baixo do QR para quem ajuda abrir na conta dele (o console entra na tailnet dele).

## Para agentes de IA (sem terminal interativo)
- Primeira conexão: `ssh -o StrictHostKeyChecking=accept-new ark@100.x.y.z` (senão "Host key verification failed").
- O agente não digita senha: ponha a **chave pública** dele em `/home/ark/.ssh/authorized_keys`.
- Troque a senha padrão `ark` antes de expor o SSH.

## Detalhes técnicos
- O kernel do RG43H não tem `CONFIG_TUN` (nem módulo) → `tailscaled --tun=userspace-networking`. Conexões que chegam pela
  tailnet aparecem no sshd vindas de `127.0.0.1`; o console alcança outros nós só via proxy SOCKS5/HTTP (não necessário p/ suporte).
- A fonte do console (Lat7-Terminus) não tem os meios-blocos do `tailscale up --qr`: `qr.py` redesenha o QR com espaços de
  fundo branco/preto (2 colunas por módulo) usando a fonte 12x6.
- Menu em inglês porque a fonte do console não tem ã/ç.
