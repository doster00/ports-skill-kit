# Transferir dados de jogo por SSH com tar e Zstandard

Em 12/12/2026, o Bō ocupou 3,9 GiB no cartão do RG43H. O tar sem compressão avançou lentamente pelo Wi-Fi. A segunda tentativa transmitiu tar em Zstandard nível 1 e extraiu do outro lado com `tar --zstd -xf -`. Transferiu a árvore completa sem gravar um arquivo compactado no PC nem no cartão.

O roteiro usado está em `<ports>/bo-teal-lotus/scripts/install-rg43h.py`. Ele usa OpenSSH com chave de host conhecida, Python 3.14+ (`compression.zstd`), tar no Windows e tar com Zstandard no console. Os dados vão para uma pasta de staging no mesmo cartão. O roteiro verifica o SHA-256 do ZIP e do FMOD e publica o launcher por último, depois de extrair o jogo. Adapte os caminhos do port e confirme o espaço livre antes de aplicar a outro jogo. Conteúdo pouco compressível pode ter ganho menor.
