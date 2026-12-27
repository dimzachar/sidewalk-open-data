"""Steps of the build that do not need each other, run at the same time. A step that fails stops the build."""
import multiprocessing, sys

FORK = multiprocessing.get_context('fork')      # each process starts with everything that is loaded already

def run(**chains):
    """Each chain is a list of functions that run one after the other. The chains run beside each other, and all have ended when this returns."""
    def work(steps):
        for step in steps: step()
    started = {name: FORK.Process(target=work, args=(steps,)) for name, steps in chains.items()}
    for p in started.values(): p.start()
    for p in started.values(): p.join()
    if failed := [name for name, p in started.items() if p.exitcode]: sys.exit(f"The build stopped at: {', '.join(failed)}. The reason is above.")
