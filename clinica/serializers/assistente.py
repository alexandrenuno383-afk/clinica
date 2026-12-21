"""Entrada e resposta do assistente de agenda."""

from rest_framework import serializers


class PerguntaAssistenteSerializer(serializers.Serializer):
    pergunta = serializers.CharField(max_length=500, trim_whitespace=True)


class RespostaAssistenteSerializer(serializers.Serializer):
    resposta = serializers.CharField()
