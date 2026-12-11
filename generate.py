from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def generate(directory, proto_dir, paths):
    subprocess.run([sys.executable, '-m', 'grpc_tools.protoc', '-I', str(proto_dir),
                    '--python_out=.', '--pyi_out=.', '--grpc_python_out=.',
                    *map(str, paths)], cwd=directory, check=True)


def main():
    proto = ROOT / 'protos'
    generate(ROOT, proto, sorted(proto.rglob('*.proto')))
    ms = ROOT / 'microservices'
    for service in ('recommendations', 'marketplace'):
        generate(ms / service, ms / 'protos', [ms / 'protos/recommendations.proto'])
    print('Protobuf and gRPC modules generated successfully.')


if __name__ == '__main__':
    main()
