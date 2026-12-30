# start from AWS's pre-built base
FROM public.ecr.aws/lambda/python:3.12 

# copy and install dependencies inside the image
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# copy app code inside the image
COPY classic_ml/index.html classic_ml/app.py classic_ml/predict.py ${LAMBDA_TASK_ROOT}/classic_ml/
COPY shared/llm.py shared/router.py ${LAMBDA_TASK_ROOT}/shared/
# copy trained model inside the image
COPY model/classic_pipeline.joblib ${LAMBDA_TASK_ROOT}/model/classic_pipeline.joblib

# tell Lambda what to run when started: "classic_ml.app.handler" = handler variable inside app.py
CMD ["classic_ml.app.handler"]