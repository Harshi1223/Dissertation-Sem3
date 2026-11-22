# AWS settings used by the project (example, no secrets)

Copy these values into your own account. Nothing here is a credential; keys and access keys are never stored in the repository.

| Setting | Value used |
|---|---|
| Region | us-east-1 (all runs) |
| S3 bucket | smartpick-ext-4731ef21 (create your own, bucket names are global) |
| Controller instance | one EC2 instance, t3.large by default; other types by stopping, resizing and starting |
| Base AMI | ami-0c230065b91270bc6 |
| Pre-baked controller AMI | ami-08049081755f6d4e1 (image of the configured controller) |
| Subnet | subnet-0ccd45602cbcb882e |
| Security group | sg-0cc99991e0a6023dd (allows SSH to the controller) |
| Instance profile | smartpick-controller-role (S3 and Lambda invoke permissions) |
| Key pair | smartpick-key (the .pem file stays on your computer) |
| SSH user | ec2-user |
| Lambda memory | version 3 = 1769 MB (default), version 5 = 2048 MB |
| EC2 prices | `data/instance_features.csv` (price_hr, us-east-1 on-demand) |

Safety: stop the controller when idle. On the controller, `sudo shutdown -h +N` stops it after N minutes.
