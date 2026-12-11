# Put the project on GitHub

Extract the ZIP, open the extracted `bestbuy-cloud` folder in VS Code and review it. Create an empty GitHub repository (no generated README), then open a terminal in the project root. If it is not already a Git repository:

```bash
git init -b main
git add .gitignore .dockerignore common api worker tests
git commit -m "Add store API, fulfillment worker and local integration tests"
git add 'Deployment Files' analytics scripts .github
git commit -m "Add AKS configuration, analytics query and CI/CD workflows"
git add README.md docs
git commit -m "Document architecture, deployment, cost and verification plan"
git remote add origin https://github.com/YOUR-USERNAME/bestbuy-cloud.git
git push -u origin main
```

These are suggested initial commits for reviewing/importing the generated project, not evidence of an earlier development timeline. Continue making actual commits as you deploy, troubleshoot, update pricing and add evidence. The first push can trigger workflows before secrets are ready; run both manually after configuring credentials and creating the Azure resources. Do not upload credentials, local databases or real customer data.
