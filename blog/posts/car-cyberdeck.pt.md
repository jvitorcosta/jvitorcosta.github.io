---
title: Car Cyberdeck, a tecnologia que eu coloco no meu carro
summary: Firmware open source pra telas ESP32 e um app pro relógio Garmin no meu Honda City. Ele lê os dados do motor ao vivo em seis telas de painel, controla as luzes de LED de dentro e de fora por toque, voz, controle ou relógio, e mostra a música do Spotify como uma batalha Pokémon no estilo Game Boy.
role: Projeto pessoal, 2026
cover_alt: As duas telas e o celular à noite no painel do meu carro
---

## O que é

Um conjunto de telas touch ESP32 baratinhas e um appzinho no meu relógio Garmin que deixam meu carro mais legal de dirigir. Elas conversam entre si pelo hotspot do celular, sem servidor, e com o próprio carro por um adaptador OBD-II Bluetooth.

## Lendo o carro

O deck preto lê o carro ao vivo: velocidade, RPM, acelerador, carga do motor, temperatura da água, admissão e bateria. Ele desenha tudo em seis telas de painel que eu criei, de um layout de volante de corrida a um visual de monitor de filme, com cronômetro de 0 a 100 km/h, a viagem e quanto ela custou de gasolina, a média de km/l desde a ignição e a autonomia que resta no tanque. O nível do tanque vem do painel de instrumentos, por um pedido específico da Honda que o OBD-II padrão não cobre. O deck só escuta e nunca escreve no carro, e não deixa trocar de tela acima de 3 km/h.

## As luzes

![A tela amarela das luzes à noite](images/car-cyberdeck/yellow-deck-night.jpg)

Uma segunda tela comanda os controladores de LED de dentro e de fora por Bluetooth, com um painel estilo terminal. Eu controlo por toque, Siri, um controle de PS3 ou o relógio, e no modo música as luzes seguem a cor de cada música.

## A música

![A carcaça de Game Boy Advance no painel, mostrando uma música como batalha Pokémon](images/car-cyberdeck/companion.jpg)

Foi onde tudo começou: a música que tá tocando no Spotify como uma batalha Pokémon das antigas, no estilo Game Boy, com um Pokémon aleatório andando pela barra de HP e a letra sincronizada na caixa de diálogo, inclusive em japonês e chinês. Um modo karaokê mostra a letra em tela cheia, e o relógio consegue tocar qualquer playlist minha.

## A parte em que eu tomo cuidado

Ele vive num carro em movimento, ligado num hotspot de celular que cai toda hora, então precisa falhar de forma segura. Ele liga direto nas telas do painel sem esperar o WiFi, as atualizações chegam por WiFi, e se uma versão nova der crash logo no começo, o deck volta pra última versão boa. Watchdogs e back-offs evitam que ele trave quando uma conexão cai, e os comandos que mudam as luzes são assinados, então outros aparelhos no hotspot não conseguem assumir o controle. O que só dá pra conferir na rua entra numa lista de testes no carro.

**Stack:** C++17, Arduino, PlatformIO, ESP32 e ESP32-S3, Bluetooth LE, OBD-II, Garmin Connect IQ, testes unitários no host, CI, releases com tag
