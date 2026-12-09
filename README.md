# mock-attest

`mock-attest` is a bundle of mock plugins to generate some types of Statement of in-toto Attestation.
You can easily integrate Attestation Generation feature into your mock build environment.

You can easily install `mock-attest` package from Fedora Copr, following above instruction

Note That, `mock-attest` now only support fedora45 or later.

`mock-attest` was introduced at Open Source Summit Japan 2026:
 - Session information: https://sched.co/2YNTW
 - Repository: https://github.com/KAWAHARA-souta/OSSJ2026

## How to install 

You can easily install `mock-attest` package from Fedora Copr.

[![Copr build status](https://copr.fedorainfracloud.org/coprs/khwarizmi/mock-attest/package/mock-attest/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/khwarizmi/mock-attest/package/mock-attest/)

```
### activate mock-attest repository on copr
$ sudo dnf copr enable khwarizmi/mock-attest

### install mock-attest pakcage
$ sudo dnf install mock-attest
``` 

## How to use mock-attest

There are three type of plugins in mock-attest package:
 - attest_link
 - attest_release
 - attest_slsa_prov

You can enable there plugin link following:
```
$ mock -r [config] --enable-plugin=attest_link --rebuild [SRPM]
```

