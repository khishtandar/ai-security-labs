#!/bin/sh
# Lab K3: sign in to Open WebUI as the lab admin and print a session token for its API. Written for this course.
curl -s lab-webui:8080/api/v1/auths/signin -H "Content-Type: application/json" \
  -d "{\"email\":\"admin@lab.local\",\"password\":\"$WEBUI_ADMIN_PASSWORD\"}" | jq -r '.token // "sign-in failed: is Open WebUI running (start Lab K3)?"'
