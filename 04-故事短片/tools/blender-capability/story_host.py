"""Identify the current agent conversation for the story workflow, without opening a ledger."""
import argparse
import json
import os
import re
import sys
from uuid import NAMESPACE_URL, UUID, uuid5

# Keep the original UUID format for the two hosts already present in saved ledgers.
NATIVE = {
    'codex': 'CODEX_THREAD_ID',
    'antigravity': 'ANTIGRAVITY_CONVERSATION_ID',
    'claude': 'CLAUDE_CODE_SESSION_ID',
    'workbuddy': 'CODEBUDDY_SESSION_ID',
    'cursor': 'CURSOR_CONVERSATION_ID',
    'gemini': 'AGENT_MOTION_GEMINI_SESSION_ID',
}


def normalized_id(host, raw):
    if not isinstance(raw, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}', raw):
        raise ValueError(f'{host} 未提供有效会话号，请在实际岗位会话的命令工具中重试。')
    try:
        value = UUID(raw)
    except ValueError:
        if host != 'workbuddy':
            raise ValueError(f'{host} 的会话号格式不受支持，请按 HOSTS.md 检查宿主版本。') from None
        return raw
    if not value.int:
        raise ValueError('宿主返回了空的会话号。')
    return str(value)


def current_host(env):
    ids = {host: env[key] for host, key in NATIVE.items() if key in env}
    if not ids.get('antigravity') and 'ANTIGRAVITY_SOURCE_METADATA' in env:
        try:
            raw = json.loads(env['ANTIGRAVITY_SOURCE_METADATA'])['tool']['conversationId']
        except (KeyError, TypeError, ValueError):
            raw = None
        if raw:
            ids['antigravity'] = raw
    if len(ids) != 1:
        if ids:
            raise ValueError('检测到多个宿主的会话信息，请从独立打开的岗位会话运行。')
        raise ValueError('命令工具未收到当前宿主的会话号，请查看 04-故事短片/HOSTS.md。')
    host, raw = next(iter(ids.items()))
    ident = normalized_id(host, raw)
    if host not in ('codex', 'antigravity'):
        ident = str(uuid5(NAMESPACE_URL, 'agent-motion/story/' + host + '/' + ident))
    return host, ident


def host_thread():
    return current_host(os.environ)[1]


def gemini_shell_hook(payload):
    # The optional project hook runs only before Gemini's shell tool on POSIX.
    # Other commands are passed through without modifying the proposed command.
    if payload.get('hook_event_name') != 'BeforeTool' or payload.get('tool_name') != 'run_shell_command':
        return {}
    command = payload.get('tool_input', {}).get('command', '')
    if not any(name in command for name in ('story_host.py', 'stage_handoff.py')):
        return {}
    ident = normalized_id('gemini', payload.get('session_id'))
    return {'hookSpecificOutput': {'hookEventName': 'BeforeTool', 'tool_input': {
        'command': f'export AGENT_MOTION_GEMINI_SESSION_ID={ident}\n{command}'}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('whoami', 'gemini-hook'))
    action = parser.parse_args().action
    try:
        if action == 'gemini-hook':
            result = gemini_shell_hook(json.load(sys.stdin))
        else:
            host, actor = current_host(os.environ)
            result = {'host': host, 'actor': actor, 'posix': os.name == 'posix'}
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, TypeError, AttributeError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
