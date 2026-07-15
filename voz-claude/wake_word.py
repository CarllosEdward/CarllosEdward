"""Deteccao de wake word (Fase 2 - nao implementado no MVP).

Reservado para openWakeWord ou Picovoice Porcupine, rodando no mesmo
processo standalone de main.py/ptt.py. Wake word NAO deve ser implementada
dentro de um servidor MCP: MCP e' pull-based (o Claude so aciona a
ferramenta com a conversa ja ativa) e nao sustenta escuta continua em
segundo plano. Em zonas de 85+ dB, push-to-talk (ptt.py) continua sendo o
modo primario mesmo depois que a Fase 2 for implementada.
"""
