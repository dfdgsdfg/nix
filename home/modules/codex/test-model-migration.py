"""Check client model migration without losing native controls or user state."""
import importlib.util
import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[3]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


codex = module('codex_merge', 'home/modules/codex/merge-config.py')
pi = module('pi_merge', 'home/modules/pi/merge-config.py')
source = '''model = "gpt-5.6-sol"
prompt = """
model = "gpt-5.6-luna"
"""
[agents]
default_subagent_model = 'model/gpt-5.6-luna' # keep comment
[profiles.custom]
model = "gpt-5.6-terra"
api_key = "gpt-5.6-luna"
'''
updated = codex.migrate_model_selections(source)
parsed = tomllib.loads(updated)
assert parsed['model'] == 'gpt-6.2-sol'
assert 'model = "gpt-5.6-luna"' in parsed['prompt']
assert parsed['agents']['default_subagent_model'] == 'model/gpt-6-luna'
assert parsed['profiles']['custom']['model'] == 'gpt-6.2-sol'
assert parsed['profiles']['custom']['api_key'] == 'gpt-5.6-luna'
assert '# keep comment' in updated
assert codex.migrate_model_selections(updated) == updated
models = json.loads((ROOT / 'home/modules/pi/models.json').read_text())['providers']['omni']['models']
assert not any('gpt-5.6' in m['id'] for m in models)
assert len({m['id'] for m in models}) == len(models)
luna = next(m for m in models if m['id'] == 'model/gpt-6-luna')
assert luna['samplingParams']['service_tier'] == 'priority'
assert luna['contextWindow'] == 272000
assert pi.SETTINGS_MANAGED['defaultModel'] == 'model/gpt-6.2-sol'
assert pi.SETTINGS_MANAGED['defaultThinkingLevel'] == 'high'
print('PASS: GPT-6 selections, saved models, prompts/credentials, tier, and idempotence')

for old in ('gpt-6-sol', 'model/gpt-6-sol'):
    text = 'model = "' + old + '"\n'
    migrated = codex.migrate_model_selections(text)
    assert tomllib.loads(migrated)['model'] == old.replace('gpt-6-sol', 'gpt-6.2-sol')
    assert codex.migrate_model_selections(migrated) == migrated
sol = next(m for m in models if m['id'] == 'model/gpt-6.2-sol')
assert sol['thinkingLevelMap']['off'] is None
print('PASS: Sol upgrade migration and reasoning controls')

managed = tomllib.loads(codex.merge(''))
assert managed['model'] == 'gpt-6.2-sol'
assert managed['model_reasoning_effort'] == managed['plan_mode_reasoning_effort'] == 'high'
assert managed['agents']['default_subagent_model'] == 'gpt-6-luna'
assert managed['agents']['default_subagent_reasoning_effort'] == 'high'
print('PASS: Codex Sol/high main and Luna 6 defaults')

# Remove the managed deprecated flag from existing profiles, preserving prompts
# and explicit native controls. Prefix parsing distinguishes TOML from prose.
for source in ('[features]\nmulti_agent = true\ncustom = true\n',
               '["features"]\n"multi_agent" = true # old flag\ncustom = true\n',
               'features.multi_agent = true\n'):
    updated = codex.migrate_deprecated_features(source)
    parsed = tomllib.loads(updated)
    assert 'multi_agent' not in parsed.get('features', {})
    assert parsed['agents']['enabled'] is True
    assert codex.migrate_deprecated_features(updated) == updated
legacy = '''prompt = """
multi_agent = true
"""
[agents]
enabled = true
[features]
multi_agent = false
custom = true
[profiles.user.features]
multi_agent = false
'''
parsed = tomllib.loads(codex.migrate_deprecated_features(legacy))
assert parsed['prompt'] == tomllib.loads(legacy)['prompt']
assert parsed['agents']['enabled'] is True
assert parsed['features'] == {'custom': True}
assert parsed['profiles']['user']['features']['multi_agent'] is False
assert tomllib.loads(codex.migrate_deprecated_features(
    '[features]\nmulti_agent = false\n'))['agents']['enabled'] is False
assert 'multi_agent' not in managed['features']
assert managed['agents']['enabled'] is True
assert codex.merge(codex.merge(legacy)) == codex.merge(legacy)
print('PASS: deprecated feature migration, explicit controls, prompts, and idempotence')

lite = next(m for m in models if m['id'] == 'model/gemini-3.5-flash-lite')
assert lite['reasoning'] is False
assert 'thinking' not in lite
assert 'thinkingLevelMap' not in lite
assert any(m['id'] == 'model/payg/gemini-3.5-flash-lite' for m in models)
print('PASS: Gemini Flash-Lite subscription and paid catalog entries')

for old, new in [('gpt-6.1-sol', 'gpt-6.2-sol'),
                 ('gpt-6-astra', 'gpt-6.3-astra'),
                 ('gpt-6.2-astra', 'gpt-6.3-astra')]:
    for prefix in ('', 'model/'):
        source = 'model = "' + prefix + old + '"\nmodel_reasoning_effort = "xhigh"\nservice_tier = "priority"\nprompt = "' + old + '"\n'
        migrated = tomllib.loads(codex.migrate_model_selections(source))
        assert migrated['model'] == prefix + new
        assert migrated['prompt'] == old
        assert migrated['model_reasoning_effort'] == 'xhigh'
        assert migrated['service_tier'] == 'priority'
assert managed['model_context_window'] == 272000
for identity in ('gpt-6.2-sol', 'gpt-6.3-astra'):
    entry = next(m for m in models if m['id'] == 'model/' + identity)
    assert entry['contextWindow'] == 272000
    assert entry['maxTokens'] == 32768
    assert 'ultra' not in entry['thinkingLevelMap']
assert [m for m in pi.SETTINGS_MANAGED['enabledModels'] if 'astra' in m] == ['omni/model/gpt-6.3-astra']
print('PASS: Sol 6.2 and Astra 6.3 preserve effort, tier, prompts and managed capacity')

hydrogen = next(m for m in models if m['id'] == 'model/payg/gemini-4-hydrogen')
assert hydrogen['thinkingLevelMap']['xhigh'] == 'xhigh'
assert hydrogen['thinkingLevelMap']['max'] is None
assert pi.SETTINGS_MANAGED['defaultModel'] == 'model/gpt-6.2-sol'
print('PASS: Gemini Hydrogen controls and Pi default model')
