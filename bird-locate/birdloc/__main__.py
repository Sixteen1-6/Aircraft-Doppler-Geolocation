from birdloc.cli import main

# The guard matters: the identifier starts worker processes that re-import the main module.
if __name__ == "__main__":
    raise SystemExit(main())
