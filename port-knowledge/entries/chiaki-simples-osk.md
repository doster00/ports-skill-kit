# Chiaki Simples: leitura do teclado do dArkOS

No RG43H, o Chiaki Simples relatou 63 caracteres para um PIN de oito dígitos (10/12/2026). O wrapper `/usr/bin/osk` captura a última linha de stderr, que pode ser uma mensagem do Python em vez do valor digitado. O menu ainda ignorava o status do teclado.

Em `/roms/tools/chiaki-simples/chiaki-tui.sh`, `read_osk` usa o retorno de `OSK.main()` de `/opt/inttools/osk.py`. O texto confirmado sai pelo descritor 3, a interface vai ao tty1 e os erros vão a `logs/osk.log`. Os campos abandonam a tentativa se o teclado falhar ou for cancelado. Validados: sintaxe do Bash, criação do objeto OSK no aparelho e confirmação/cancelamento com retorno simulado. Digitação física e pareamento pendentes.

Original no RG43H: `chiaki-tui.sh.before-osk-output` (SHA-256 `d8bf356d37f501c0288b60bde2ebdbc5c24e9994f79d93ee4c12f61fd45cd566`). Para reverter, feche o Chiaki Simples e copie o backup sobre o script.
