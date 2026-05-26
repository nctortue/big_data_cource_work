#!/usr/bin/env bash
set -euo pipefail
docker stop spark-worker-2
echo "spark-worker-2 stopped. Spark keeps accepting jobs with the remaining workers."
echo "Restore it with: docker start spark-worker-2"
