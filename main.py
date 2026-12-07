import kagglehub

path = kagglehub.dataset_download(
    "nelgiriyewithana/new-york-housing-market"
)

print("Path to dataset files:", path)