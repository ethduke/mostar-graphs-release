"""Generate graph6 or compact JSON, score either format or verify packaged data."""
import argparse
from dataclasses import asdict
import json
import sys

import networkx as nx
from . import NativeUnavailable, GenerationError, StationGraph, census, generate, measure_with_method, verify


def main():
    parser = argparse.ArgumentParser(prog="mostar-graphs", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="one graph6 (4) or compact JSON (11) record")
    gen.add_argument("n", type=int)
    gen.add_argument("p", type=int)
    gen.add_argument("--diameter", type=int, choices=(4, 11), default=4)
    gen.add_argument("--seed", type=int, default=0)
    gen.add_argument("--attempts", type=int, default=32)
    small = commands.add_parser("census", help="filter the order 2–10 graph6 catalogue")
    small.add_argument("n", type=int, choices=range(2, 11))
    small.add_argument("--index", type=int)
    small.add_argument("--diameter", type=int)
    score = commands.add_parser("score", help="one JSON result per input line")
    score.add_argument("file", nargs="?", type=argparse.FileType("rb"), default=sys.stdin.buffer)
    score.add_argument("--method", choices=("auto", "ordered", "short", "cached", "bfs", "native"), default="auto")
    score.add_argument("--show-method", action="store_true", help="include actual method in JSON")
    check = commands.add_parser("verify", help="check the bundled benchmark")
    check.add_argument("--cores", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "verify":
            verify(args.cores)
        elif args.command == "score":
            for line in args.file:
                if line.strip():
                    graph = (StationGraph.from_json(line) if line.lstrip().startswith(b"{")
                             else nx.from_graph6_bytes(line.strip()))
                    stats, used = measure_with_method(graph, method=args.method)
                    record = asdict(stats)
                    if args.show_method:
                        record["method"] = used
                    print(json.dumps(record))
        elif args.command == "generate" and args.diameter == 11:
            print(generate(args.n, args.p, diameter=11, seed=args.seed, attempts=args.attempts).to_json())
        else:
            graphs = (census(args.n, args.index, args.diameter) if args.command == "census"
                      else [generate(args.n, args.p, seed=args.seed, attempts=args.attempts)])
            for G in graphs:
                sys.stdout.buffer.write(nx.to_graph6_bytes(G, header=False))
    except (NativeUnavailable, OSError, ValueError, IndexError, KeyError, TypeError, GenerationError, nx.NetworkXException) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
