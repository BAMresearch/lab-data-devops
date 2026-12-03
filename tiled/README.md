# Tiled streaming data server setup

## Create a local user for isolation

    sudo useradd -m --shell /usr/sbin/nologin tiled
    sudo passwd -d -l tiled
    sudo loginctl enable-linger tiled

Use that account to setup tiled.

## Create the data path

Assuming data base path at `/data`:

    sudo mkdir -p /data/tiled

Add it to `host.env` (expected in root dir of this repo):

    sudo sh -c 'echo TILED_DATA=/data/tiled > host.env'

## Create directories

    . /opt/lab-data-devops/host.env  # for $TILED_DATA
    sudo install -d -o tiled -g tiled $TILED_DATA/{db,config,storage}

optional (TODO):

    sudo install -d -m 700 $TILED_DATA/backup-db    # root-owned, written by pre-backup

### Configuration for simple setup with single user

    . /opt/lab-data-devops/host.env  # for $TILED_DATA
    cp single_catalog_single_user.yml $TILED_DATA/config

An API key needs to be generated then

    openssl rand -hex 32 | tr -d '\n' | podman secret create "tiled-apikey" -

### Configuration for multi-user setup

    . /opt/lab-data-devops/host.env  # for $TILED_DATA
    cp config/single_catalog_multi_user.yml $TILED_DATA/config

## Generate secrets

    sudo machinectl shell tiled@ /bin/bash
    openssl rand -hex 32 | tr -d '\n' | podman secret create tiled-db-pass -
    openssl rand -hex 32 | tr -d '\n' | podman secret create tiled-secret-key -

## Create users for multi-user setup

    # copy the auth folder from this repo to the config folder
    sudo cp -R config/auth ${TILED_DATA}/config/
    sudo chown -R tiled:tiled ${TILED_DATA}/config/
    # create the userdb file in the `auth` folder
    cd ${TILED_DATA}/config/auth
    python3 file_auth.py admin > users.txt

## Install container definitions and start up

    mkdir -p ~/.config/containers/systemd/
    ln -sf $(realpath tiled.network) ~/.config/containers/systemd/
    ln -sf $(realpath tiled-db.container) ~/.config/containers/systemd/
    ln -sf $(realpath tiled.container) ~/.config/containers/systemd/

    podman pull <all four images>
    systemctl --user daemon-reload
    systemctl --user start tiled.service
