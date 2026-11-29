# ベースイメージ: https://github.com/devcontainers/images/tree/main/src/python
# Python 3.15（サポート期限 2031-10）/ Debian 13 trixie（サポート期限 2030-06）
ARG VARIANT="3.15-trixie"
FROM mcr.microsoft.com/devcontainers/python:3-${VARIANT}

# requirements.txt の変更が少ない場合は、イメージに含めておくこともできます。
# COPY requirements.txt /tmp/pip-tmp/
# RUN pip3 --disable-pip-version-check --no-cache-dir install -r /tmp/pip-tmp/requirements.txt \
#    && rm -rf /tmp/pip-tmp
