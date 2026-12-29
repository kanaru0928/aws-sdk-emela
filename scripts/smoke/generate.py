"""Build typed Emela calls from Smithy smoke tests and the generated SDK's public declarations."""
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path


class Unsupported(Exception):
    pass


def quote(value):
    if not isinstance(value, str) or '#{' in value:
        raise Unsupported("unsupported string literal")
    return json.dumps(value, ensure_ascii=False)


def normalize(name):
    return name.replace('_', '').lower()


def split_fields(parts):
    # Commas inside Map[K, V] are not field separators.
    return re.split(r',\s*(?=[a-z]\w*:\s)', parts.strip().rstrip(',')) if parts.strip() else []


class Client:
    def __init__(self, service, module, shapes):
        self.defaults = {
            normalize(shape.split('#')[-1]): {
                normalize(name): member['traits']['smithy.api#default']
                for name, member in record.get('members', {}).items()
                if 'smithy.api#default' in member.get('traits', {})
            }
            for shape, record in shapes.items()
        }
        self.module = module
        src = Path(service, 'src')
        lib = (src / 'lib.emel').read_text()
        types = (src / 'types.emel').read_text()
        self.imports = set()
        self.effect, declarations = re.search(r'pub effect (\w+) \{(.*?)\n}', lib, re.S).groups()
        self.operations = {}
        for block in declarations.split('suspend fn ')[1:]:
            method, input_type = re.match(r'(\w+)\(\s*(?:input: Types\.(\w+))?', block).groups()
            errors = re.findall(r'Types\.(\w+)', block.partition('fails')[2])
            self.operations[normalize(method)] = (method, input_type, errors)
        self.types = {}
        for name, parts in re.findall(r'pub type (\w+)\(([^)]*)\)', types):
            self.types[name] = dict(field.split(': ', 1) for field in split_fields(parts))
        self.errors = dict(re.findall(r'pub error (\w+)(\(?)', types))
        self.enums = dict(re.findall(r'pub enum (\w+) \{(.*?)\n}', types, re.S))

    def render(self, kind, value):
        if kind.startswith('Option['):
            return 'None' if value is None else f'Some({self.render(kind[7:-1], value)})'
        if value is None:
            raise Unsupported(f'missing required {kind}')
        if kind.startswith('List['):
            return '[' + ', '.join(self.render(kind[5:-1], item) for item in value) + ']'
        if kind.startswith('Map[String, '):
            self.imports.add('Std.Map')
            items = [f'({quote(k)}, {self.render(kind[12:-1], v)})' for k, v in value.items()]
            return 'Map.from_list([' + ', '.join(items) + '])'
        if kind == 'String':
            return quote(value)
        if kind == 'Bool':
            return 'True' if value else 'False'
        if kind == 'Float':
            return format(Decimal(str(float(value))), "f")
        if kind == 'Int':
            return str(int(value))
        if kind == 'Int64':
            return f'Int64.from_int({int(value)})'
        if kind == 'Instant':
            self.imports.add('Std.Instant')
            if isinstance(value, (int, float)):
                value = datetime.fromtimestamp(value, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            return f'Instant.parse({quote(value)})'
        if kind == 'Dynamic':
            self.imports.add('Std.Json')
            return f'Json.parse({quote(json.dumps(value))})'
        if kind == 'Bytes':
            self.imports.add('Std.Bytes')
            return f'Bytes.hex("{value.encode().hex()}")'
        if kind in self.enums:
            variants = self.enums[kind]
            if isinstance(value, str) and 'Unknown(String)' in variants:
                # Generated enum encoders preserve the exact wire text in this variant.
                return f'Types.{kind}.Unknown({quote(value)})'
            if isinstance(value, dict) and len(value) == 1:
                key, raw = next(iter(value.items()))
                for variant, payload in re.findall(r'(\w+)\(([^)]+)\)', variants):
                    if normalize(variant) in (normalize(key), normalize(kind + key)):
                        return f'Types.{kind}.{variant}({self.render(payload, raw)})'
            raise Unsupported(f'unhandled {kind} variant')
        fields = self.types[kind]
        if not isinstance(value, dict) and list(fields) == ['value']:
            value = {'value': value}
        params = {normalize(k): v for k, v in value.items()}
        defaults = self.defaults.get(normalize(kind), {})
        args = []
        for key, field_type in fields.items():
            param = normalize(key)
            if key.endswith('_value') and param not in params:
                param = normalize(key[:-6])
            default = None if field_type.startswith('Option[') else defaults.get(param)
            argument = self.render(field_type, params.pop(param, default))
            args.append(f'{key}: {argument}')
        if params:
            raise Unsupported(f'unknown {kind} fields: {list(params)}')
        return f'Types.{kind}(' + ', '.join(args) + ')'

    def case(self, index, op, test):
        method, input_type, errors = self.operations[normalize(op)]
        params = test.get('params', {})
        if params and not input_type:
            raise Unsupported('operation accepts no parameters')
        arg = self.render(input_type, params) if input_type else ''
        region = quote(test.get('vendorParams', {}).get('region', 'us-east-1'))
        arms = []
        for err in errors:
            pattern = err + ('(..)' if self.errors[err] else '')
            arms.append(f'Types.{pattern} -> "error:{err}"')
        return f'''  {{
    config = {self.module}.make_config({region}, provider)
    result = with {self.effect}Client(config:) {{
      client <- {self.effect}
      {{
        _ = client.{method}({arg})
        "success"
      }} escape {{
        {chr(10).join(arms)}
        ClientError(_, SmithyEmelaRuntime.UnknownServiceError(_, code)) -> "error:#{{code.or("unknown")}}"
        ClientError(_, SmithyEmelaRuntime.Input) -> "input"
        ClientError(_, SmithyEmelaRuntime.Auth) -> "auth"
        ClientError(_, SmithyEmelaRuntime.Decode(_)) -> "decode"
        ClientError(_, SmithyEmelaRuntime.Transport) -> "transport"
      }}
    }}
    console.print_line("SMOKE {index} #{{result}}")
  }}'''

    def source(self, cases):
        imports = '\n'.join('import ' + name for name in sorted(self.imports))
        return f'''import AwsRuntime
import {self.module}.{{{self.effect}, {self.effect}Client}}
import {self.module}.Types
import Client.Node.{{SystemHttp}}
import SmithyEmelaRuntime.{{ClientError}}
import Std.Clock.{{SystemClock}}
import Std.Console.{{SystemConsole, Console}}
import Std.Env.{{SystemEnv, Env}}
{imports}

fn main() {{
  with SystemEnv, SystemConsole, SystemClock, SystemHttp(max_request: 16777216, max_response: 16777216) {{
    env <- Env
    assert env.get("EMELA_EMULATOR_READY") == Some("1")
    console <- Console
    provider = AwsRuntime.default_provider()
{chr(10).join(cases)}
  }}
}}
'''
