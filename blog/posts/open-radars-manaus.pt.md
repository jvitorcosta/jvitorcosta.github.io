---
title: Open Radars, um mapa aberto dos radares de Manaus
summary: Dados abertos sobre os radares fixos de Manaus, em que um ponto só entra depois que uma pessoa conferiu.
role: Projeto pessoal, 2026
---

## O que é

Um registro aberto dos equipamentos fixos de fiscalização de trânsito em Manaus: radares de velocidade, lombadas eletrônicas e fiscalização de sinal vermelho. Cada ponto tem a posição, o sentido fiscalizado, o limite de velocidade e a data em que uma pessoa conferiu pela última vez. Qualquer um pode usar os dados num mapa, num app ou num estudo.

## Como um ponto entra

1. As fontes oficiais dão endereços e sentidos, mas não coordenadas.
2. Cada endereço é posicionado automaticamente na malha viária do OpenStreetMap e vira um candidato. O que eu vejo na rua e o que as pessoas relatam também são candidatos.
3. Uma pessoa confere o candidato num mapa de revisão, ajusta e confirma. Só os pontos confirmados são publicados.
4. Cada mudança é validada pela integração contínua e sai como uma versão com data, em CSV e GeoJSON.

## Como está

Está no começo. A versão 2026.11.2 tem oito pontos verificados, todos vistos em campo, e ainda não cobre a cidade.

## As regras

Só equipamentos fixos em via pública, nunca blitz ou radar móvel. Nenhum dado pessoal: sem placas, rostos ou trajetos de GPS. Os dados usam a licença ODbL, com a malha viária © OpenStreetMap contributors, e o código é MIT. O repositório só lista onde está um equipamento público. Ele não detecta nem emite nada, e não é um detector de radar.
