"""Steps of the build that do not need each other, run at the same time. A step that fails stops the build."""
import multiprocessing, sys

FORK = multiprocessing.get_context('fork')      # each process starts with everything that is loaded already

def start(**chains):
    """Each chain is a list of functions that run one after the other. The chains run beside each other, and beside whatever comes next.
    Gives a function that waits until all have ended. It returns what the last function of each chain gave: {name: result}."""
    def work(steps, tell):
        for step in steps: result = step()
        tell.send(result)
    started = {}
    for name, steps in chains.items():
        hear, tell = FORK.Pipe(duplex=False); p = FORK.Process(target=work, args=(steps, tell)); p.start(); tell.close(); started[name] = p, hear
    def wait():
        results, failed = {}, []
        for name, (p, hear) in started.items():
            try: results[name] = hear.recv()
            except EOFError: failed.append(name)      # it ended without a result
            p.join()
            if p.exitcode and name not in failed: failed.append(name)
        if failed: sys.exit(f"The build stopped at: {', '.join(failed)}. The reason is above.")
        return results
    return wait

def run(**chains): return start(**chains)()
