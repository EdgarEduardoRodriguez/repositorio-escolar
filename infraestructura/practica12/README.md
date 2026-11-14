# Práctica 12 — Infraestructura como código

Red de laboratorio del Repositorio Escolar inspirada en las dos zonas de la P5. La plantilla declara una VPC y dos subredes privadas sin asignación automática de IP pública. CloudFormation conserva el estado en AWS y no escribe un archivo de estado local.

## Requisitos

AWS CLI v2 con sesión autorizada en la cuenta del proyecto y región us-east-1, o AWS CloudShell. Usar una zona distinta para cada subred. Los bloques CIDR, las zonas, el entorno y las etiquetas se parametrizan en red.json.

## Previsualizar y aplicar

Ejecutar en Bash desde esta carpeta. El conjunto de cambios debe mostrar exclusivamente tres operaciones Add antes de ejecutarlo.

```bash
stack=repositorio-escolar-p12-red
region=us-east-1
params=(ParameterKey=ZoneA,ParameterValue=us-east-1a ParameterKey=ZoneB,ParameterValue=us-east-1b)
aws cloudformation validate-template --region "$region" --template-body file://red.json
aws cloudformation create-change-set --region "$region" --stack-name "$stack" --change-set-name p12-plan --change-set-type CREATE --template-body file://red.json --parameters "${params[@]}"
aws cloudformation wait change-set-create-complete --region "$region" --stack-name "$stack" --change-set-name p12-plan
aws cloudformation describe-change-set --region "$region" --stack-name "$stack" --change-set-name p12-plan --query 'Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType]'
aws cloudformation execute-change-set --region "$region" --stack-name "$stack" --change-set-name p12-plan
aws cloudformation wait stack-create-complete --region "$region" --stack-name "$stack"
```

Para idempotencia, crear un conjunto UPDATE con los mismos parámetros efectivos. CloudFormation debe devolver el motivo «The submitted information didn't contain changes». Para la prueba de etiqueta, crear otro UPDATE con ParameterKey=Revision,ParameterValue=v2 y verificar Modify, Replacement=False antes de ejecutarlo.

Para recrear, registrar los CIDR, zonas y etiquetas. Verificar por ARN que el stack administra únicamente la VPC y sus dos subredes de laboratorio y comprobar que la VPC no tiene interfaces ni conexiones adjuntas. Registrar el inicio y fin en Events. Borrar ese ARN, esperar DELETE_COMPLETE y aplicar la misma plantilla con Revision=v2. Comparar los CIDR, las zonas, la asignación de IP y las etiquetas tras obtener CREATE_COMPLETE. Los identificadores físicos son nuevos.

El archivo .gitignore excluye estados y credenciales locales. Para auditar el contenido publicado usar git ls-tree -r HEAD infraestructura/practica12.
