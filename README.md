# Controle ZDP — Philips + Fire TV Stick

Controle web local com fundo temático ZDP e comandos enviados ao Fire TV Stick por ADB/Wi‑Fi.

## Requisitos
- Celular Android com Termux instalado (recomendado instalar pelo F-Droid ou GitHub oficial do Termux).
- Fire TV Stick e celular na mesma rede Wi‑Fi.
- Depuração ADB ativada no Fire TV Stick.
- Autorização ADB confirmada na tela da TV, se solicitada.

## Instalação no Android
1. Extraia `controle-zdp.zip` no celular.
2. Abra o Termux e vá até a pasta extraída. Exemplo, se estiver em Download:
   ```sh
   termux-setup-storage
   cd ~/storage/downloads/controle_zdp
   ```
   Se o gerenciador extrair em outra pasta, ajuste o caminho.
3. Instale Python e ADB:
   ```sh
   pkg update
   pkg install python android-tools
   ```
4. Inicie o controle:
   ```sh
   python app.py
   ```
5. No Chrome do próprio celular, abra:
   `http://127.0.0.1:8765`
6. Toque na engrenagem e informe o IP do Fire TV Stick. Encontre em:
   **Fire TV → Configurações → Meu Fire TV → Sobre → Rede**.
7. Se a TV perguntar se permite depuração USB/ADB, escolha **Permitir** (opcionalmente marque sempre permitir).

## Observações importantes
- O app usa ADB na porta TCP 5555. Em alguns modelos/versões do Fire OS, o método de depuração sem fio pode variar ou exigir pareamento; este projeto implementa o modo ADB tradicional.
- Os botões de navegação, voltar, início, volume, mudo e play/pause enviam keyevents ADB.
- Para abrir apps, o servidor consulta os pacotes instalados na TV (`pm list packages`) e escolhe o que corresponde ao nome pedido. Assim funciona com Fire TV, Android TV e outras marcas, sem depender de nomes de pacote fixos. Você pode falar, por exemplo, “abrir netflix”, “abra youtube”, “inicie prime video” ou qualquer outro app instalado. Se o app não existir na TV, o aviso informa isso.
- O botão de energia envia `KEYCODE_POWER`; TVs/Fire Sticks podem ignorar esse comando. Ligar/desligar a TV depende de HDMI‑CEC e do suporte do aparelho.
- O Fire TV Stick não usa canais de TV como um televisor tradicional; por isso os comandos de canal foram substituídos por navegação de streaming.
- O botão **Pluto TV** abre `https://pluto.tv/br/watch/live-tv/` na TV via ADB; se o link não abrir, ele procura o app da Pluto TV instalado e o inicia.
- A orbe pulsante é o assistente de voz: toque nela e fale em português (ex.: “voltar”, “volume mais”, “abrir netflix”, “abra youtube”, “pluto tv”, “digitar youtube”). O Chrome do celular faz o reconhecimento (`pt-BR`) e o app interpreta e executa o comando na TV. Antes de executar qualquer comando reconhecido, a orbe fala **“Claro, meu operador”**, em seguida anuncia a ação (por exemplo, **“Abrindo Netflix”**) e só então envia o comando. Não há frase extra ao final. É necessário permitir o uso do microfone quando o navegador pedir.
- O IP do Fire TV está fixado em `192.168.3.10` (`DEFAULT_IP` em `app.py`). O app tenta conectar automaticamente ao iniciar e ao abrir a página; o campo de configuração já vem preenchido com esse IP.
- O botão **📋** na barra superior (e também dentro da configuração) lê um IP copiado da área de transferência e conecta automaticamente. Se o navegador não permitir a leitura, ele usa o IP fixo. Para colar em vez de usar o IP fixo, copie o endereço antes de tocar no botão.
- O servidor escuta apenas em `127.0.0.1` (somente no próprio celular), não fica exposto à rede local.
- Mantenha o Termux aberto enquanto usa o controle. Para parar, volte ao Termux e pressione `Ctrl+C`.

## Deploy no Vercel
O repositório está preparado para publicar a interface como site estático em `https://zdp-two.vercel.app/`:

- `vercel.json` força o preset **Other**, sem build, com `outputDirectory: public`.
- A pasta `public/` contém somente `index.html` e `fundo-zdp.png`.
- Não é preciso configurar variáveis de ambiente.

Importante: o Vercel **não acessa a TV da sua rede local**. No endereço do Vercel a interface abre em “modo site”: os botões de app (Netflix, YouTube, Prime Video, Disney+ e Pluto TV) e os comandos de voz “abrir ...” abrem os aplicativos **no próprio celular** via `intent://`, sem precisar do Termux. Se o app não estiver instalado, o Chrome abre o site do serviço como fallback. Para enviar comandos à TV, abra `http://127.0.0.1:8765` no Chrome do celular com o `app.py` rodando no Termux. Se o deploy falhar, confira no painel do Vercel se o Framework Preset está como “Other” e o Output Directory como `public` — o `vercel.json` já define isso.

## Estrutura
- `app.py`: servidor local e ponte ADB (uso no Termux).
- `public/index.html`: interface do controle (usada também no Vercel).
- `public/fundo-zdp.png`: imagem de fundo temática.
- `vercel.json`: configuração do deploy estático no Vercel.
