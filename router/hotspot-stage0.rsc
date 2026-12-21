# dec/21/2026 18:00:12 by RouterOS 6.49.23
# software id = MJ4L-PSQ0
#
# model = RB941-2nD
# serial number = D11B0DE5ADF5
/interface bridge
add admin-mac=08:55:31:A5:41:98 auto-mac=no comment=defconf name=bridge
add comment="Student hotspot" name=bridge-hotspot
/interface list
add comment=defconf name=WAN
add comment=defconf name=LAN
/interface wireless security-profiles
set [ find default=yes ] supplicant-identity=MikroTik
add name=open-hotspot supplicant-identity=MikroTik
add authentication-types=wpa2-psk mode=dynamic-keys name=lab-admin \
    supplicant-identity=MikroTik
/interface wireless
set [ find default-name=wlan1 ] band=2ghz-b/g/n channel-width=20/40mhz-XX \
    disabled=no distance=indoors frequency=2462 installation=indoor mode=\
    ap-bridge security-profile=lab-admin ssid=Lab-Admin station-roaming=\
    enabled wireless-protocol=802.11
add disabled=no mac-address=0A:55:31:A5:41:9C master-interface=wlan1 name=\
    wlan-blockA security-profile=open-hotspot ssid=Hostel-BlockA
add disabled=no mac-address=0A:55:31:A5:41:9D master-interface=wlan1 name=\
    wlan-blockB security-profile=open-hotspot ssid=Hostel-BlockB
/ip hotspot profile
add dns-name=login.hostel.lan hotspot-address=10.10.10.1 name=hsprof1
/ip pool
add name=default-dhcp ranges=192.168.88.10-192.168.88.254
add name=hs-pool-8 ranges=10.10.10.10-10.10.10.250
/ip dhcp-server
add address-pool=default-dhcp disabled=no interface=bridge name=defconf
add address-pool=hs-pool-8 disabled=no interface=bridge-hotspot lease-time=1h \
    name=dhcp1
/ip hotspot
add address-pool=hs-pool-8 disabled=no interface=bridge-hotspot name=hotspot1 \
    profile=hsprof1
/user group
set full policy="local,telnet,ssh,ftp,reboot,read,write,policy,test,winbox,pas\
    sword,web,sniff,sensitive,api,romon,dude,tikapp"
add name=api-backend policy="read,write,test,api,!local,!telnet,!ssh,!ftp,!reb\
    oot,!policy,!winbox,!password,!web,!sniff,!sensitive,!romon,!dude,!tikapp"
/interface bridge port
add bridge=bridge comment=defconf interface=ether2
add bridge=bridge comment=defconf interface=ether3
add bridge=bridge comment=defconf interface=ether4
add bridge=bridge comment=defconf interface=pwr-line1
add bridge=bridge comment=defconf interface=wlan1
add bridge=bridge-hotspot interface=wlan-blockA
add bridge=bridge-hotspot interface=wlan-blockB
/ip neighbor discovery-settings
set discover-interface-list=LAN
/interface list member
add comment=defconf interface=bridge list=LAN
add comment=defconf interface=ether1 list=WAN
add interface=bridge-hotspot list=LAN
/ip address
add address=192.168.88.1/24 comment=defconf interface=bridge network=\
    192.168.88.0
add address=10.10.10.1/24 comment="hotspot network" interface=bridge-hotspot \
    network=10.10.10.0
/ip dhcp-client
add comment=defconf disabled=no interface=ether1
/ip dhcp-server network
add address=10.10.10.0/24 comment="hotspot network" gateway=10.10.10.1
add address=192.168.88.0/24 comment=defconf gateway=192.168.88.1
/ip dns
set allow-remote-requests=yes
/ip dns static
add address=192.168.88.1 comment=defconf name=router.lan
/ip firewall address-list
add address=192.168.0.0/16 list=private-nets
add address=172.16.0.0/12 list=private-nets
/ip firewall filter
add action=drop chain=forward comment=\
    "Hotspot cannot reach household or lab networks" dst-address-list=\
    private-nets src-address=10.10.10.0/24
add action=passthrough chain=unused-hs-chain comment=\
    "place hotspot rules here" disabled=yes
add action=accept chain=input comment=\
    "defconf: accept established,related,untracked" connection-state=\
    established,related,untracked
add action=drop chain=input comment="defconf: drop invalid" connection-state=\
    invalid
add action=accept chain=input comment="defconf: accept ICMP" protocol=icmp
add action=accept chain=input comment=\
    "defconf: accept to local loopback (for CAPsMAN)" dst-address=127.0.0.1
add action=drop chain=input comment="defconf: drop all not coming from LAN" \
    in-interface-list=!LAN
add action=accept chain=forward comment="defconf: accept in ipsec policy" \
    ipsec-policy=in,ipsec
add action=accept chain=forward comment="defconf: accept out ipsec policy" \
    ipsec-policy=out,ipsec
add action=fasttrack-connection chain=forward comment="defconf: fasttrack" \
    connection-state=established,related disabled=yes
add action=accept chain=forward comment=\
    "defconf: accept established,related, untracked" connection-state=\
    established,related,untracked
add action=drop chain=forward comment="defconf: drop invalid" \
    connection-state=invalid
add action=drop chain=forward comment=\
    "defconf: drop all from WAN not DSTNATed" connection-nat-state=!dstnat \
    connection-state=new in-interface-list=WAN
/ip firewall nat
add action=passthrough chain=unused-hs-chain comment=\
    "place hotspot rules here" disabled=yes
add action=masquerade chain=srcnat comment="defconf: masquerade" \
    ipsec-policy=out,none out-interface-list=WAN
add action=masquerade chain=srcnat comment="masquerade hotspot network" \
    src-address=10.10.10.0/24
/ip hotspot user
add name=test
/ip service
set telnet disabled=yes
set ftp disabled=yes
set ssh address=192.168.88.0/24
set api address=192.168.88.0/24
set winbox address=192.168.88.0/24
/system clock
set time-zone-name=Africa/Nairobi
/tool mac-server
set allowed-interface-list=LAN
/tool mac-server mac-winbox
set allowed-interface-list=LAN
