"""Update only the P11 service after all previous pipeline steps succeed."""
import json
import os
from pathlib import Path
import boto3

ecs=boto3.client("ecs",region_name="us-east-1")
image=f'{os.environ["ECR_REGISTRY"]}/{os.environ["ECR_REPOSITORY"]}:{os.environ["GITHUB_SHA"]}'
task=json.loads(Path("practica16/task-definition.json").read_text())
task["containerDefinitions"][0]["image"]=image
new=ecs.register_task_definition(**task)["taskDefinition"]["taskDefinitionArn"]
ecs.update_service(cluster="repositorio-escolar-p11",service="repositorio-escolar-p11-web",
                   taskDefinition=new,desiredCount=1)
ecs.get_waiter("services_stable").wait(cluster="repositorio-escolar-p11",
    services=["repositorio-escolar-p11-web"],WaiterConfig={"Delay":15,"MaxAttempts":60})
service=ecs.describe_services(cluster="repositorio-escolar-p11",
    services=["repositorio-escolar-p11-web"])["services"][0]
assert service["runningCount"]==1 and service["taskDefinition"]==new
print(json.dumps({"taskDefinition":new,"image":image,"running":service["runningCount"]}))
