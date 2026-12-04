# Vendored from github.com/GoogleCloudPlatform/open-knowledge-format
# (Apache License 2.0 - see LICENSE in this directory).
# Source tree: src/reference_agent/viewer/__init__.py
# Local modifications vs upstream: internal imports rewritten to the
# self-contained `okf_viewer` package, plus the link-normalization patch
# in generator.py (_normalize_body_links/_normalize_resource, anchor-preserving;
# see ../../../references/generator-patch.md). Re-sync by re-applying.
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from okf_viewer.generator import generate_visualization

__all__ = ["generate_visualization"]
