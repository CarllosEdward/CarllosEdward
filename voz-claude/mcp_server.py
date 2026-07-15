"""MCP fino para iniciar/parar a escuta do agente (Fase 3, opcional - Arquitetura C).

Objetivo futuro: expor 'iniciar_escuta' / 'parar_escuta' como ferramentas MCP
para que, dentro de uma conversa ja iniciada, o proprio Claude possa ligar ou
desligar o push-to-talk/wake-word do agente definido em main.py.

Nao implementa deteccao de wake word aqui: MCP e' pull-based (so responde a
chamadas de ferramenta durante uma conversa ativa) e nao sustenta um loop de
escuta continua em segundo plano por conta propria. Ao registrar este
servidor em '%APPDATA%\\Claude\\claude_desktop_config.json', adicionar a
entrada sem sobrescrever os servidores MCP ja configurados (Obsidian,
NotebookLM).
"""
