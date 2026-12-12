%global name kornte
%global unmangled_version %{version}
%global __requires_exclude ^.*kornte/addons/mail/static/scripts/kornte-mailgate.py$

Summary: Kornte Server
Name: %{name}
Version: %{version}
Release: %{release}
Source0: %{name}-%{unmangled_version}.tar.gz
License: LGPL-3
Group: Development/Libraries
BuildRoot: %{_tmppath}/%{name}-%{version}-%{release}-buildroot
Prefix: %{_prefix}
BuildArch: noarch
Vendor: Kornte S.A. <info@orbinet.com>
Requires: sassc
BuildRequires: python3-devel
BuildRequires: pyproject-rpm-macros
Url: https://www.orbinet.com

%description
Kornte is a complete ERP and CRM. The main features are accounting (analytic
and financial), stock management, sales and purchases management, tasks
automation, marketing campaigns, help desk, POS, etc. Technical features include
a distributed server, an object database, a dynamic GUI,
customizable reports, and XML-RPC interfaces.

%generate_buildrequires
%pyproject_buildrequires

%prep
%autosetup

%build
%py3_build

%install
%py3_install

%post
#!/bin/sh

set -e

KORNTE_CONFIGURATION_DIR=/etc/kornte
KORNTE_CONFIGURATION_FILE=$KORNTE_CONFIGURATION_DIR/kornte.conf
KORNTE_DATA_DIR=/var/lib/kornte
KORNTE_GROUP="kornte"
KORNTE_LOG_DIR=/var/log/kornte
KORNTE_LOG_FILE=$KORNTE_LOG_DIR/kornte-server.log
KORNTE_USER="kornte"

if ! getent passwd | grep -q "^kornte:"; then
    groupadd $KORNTE_GROUP
    adduser --system --no-create-home $KORNTE_USER -g $KORNTE_GROUP
fi
# Register "$KORNTE_USER" as a postgres user with "Create DB" role attribute
su - postgres -c "createuser -d -R -S $KORNTE_USER" 2> /dev/null || true
# Configuration file
mkdir -p $KORNTE_CONFIGURATION_DIR
# can't copy debian config-file as addons_path is not the same
if [ ! -f $KORNTE_CONFIGURATION_FILE ]
then
    echo "[options]
; This is the password that allows database operations:
; admin_passwd = admin
db_host = False
db_port = False
db_user = $KORNTE_USER
db_password = False
addons_path = %{python3_sitelib}/kornte/addons
default_productivity_apps = True
" > $KORNTE_CONFIGURATION_FILE
    chown $KORNTE_USER:$KORNTE_GROUP $KORNTE_CONFIGURATION_FILE
    chmod 0640 $KORNTE_CONFIGURATION_FILE
fi
# Log
mkdir -p $KORNTE_LOG_DIR
chown $KORNTE_USER:$KORNTE_GROUP $KORNTE_LOG_DIR
chmod 0750 $KORNTE_LOG_DIR
# Data dir
mkdir -p $KORNTE_DATA_DIR
chown $KORNTE_USER:$KORNTE_GROUP $KORNTE_DATA_DIR

INIT_FILE=/lib/systemd/system/kornte.service
touch $INIT_FILE
chmod 0700 $INIT_FILE
cat << EOF > $INIT_FILE
[Unit]
Description=Kornte Open Source ERP and CRM
After=network.target

[Service]
Type=simple
User=kornte
Group=kornte
ExecStart=/usr/bin/kornte --config $KORNTE_CONFIGURATION_FILE --logfile $KORNTE_LOG_FILE
KillMode=mixed

[Install]
WantedBy=multi-user.target
EOF

%files
%{_bindir}/kornte
%{python3_sitelib}/%{name}-*.egg-info
%{python3_sitelib}/%{name}
%pycached %exclude %{python3_sitelib}/doc/cla/stats.py
%pycached %exclude %{python3_sitelib}/setup/*.py
%exclude %{python3_sitelib}/setup/kornte

%changelog
* %{build_date} Christophe Monniez <moc@orbinet.com> - %{version}-%{release}
- Latest updates
