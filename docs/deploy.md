# Deploy to your own Space

The deploy workflow uses Hugging Face [Trusted Publishers](https://huggingface.co/docs/hub/trusted-publishers).
Hugging Face accepts the upload because it comes from this workflow in your repository. No token is stored.

1. Create a Space with the static SDK. The workflow does not create it.
2. In the Space's settings, add a trusted publisher with the provider GitHub Actions, your repository as
   `owner/name`, the branch `main` and the workflow `deploy.yml`.
3. In the GitHub repository, open Settings, then Secrets and variables, then Actions, then Variables. Add
   the variable `SPACE` with the name of the Space, as `owner/name`.
4. Protect `main` so that changes need a pull request and a passing check. Allow merge commits or squash
   merging, and turn off rebase merging. A released version keeps the content it had when it first reached
   `main`, and a rebase would put a pull request's drafts there too.

The next merge to `main` replaces the files of the Space with the folder `space/`. Files in the Space that
are not in that folder are deleted.

To go back to an older prompt, run `python promptcd.py promote production VERSION` and
`python promptcd.py build`, and merge the change.
