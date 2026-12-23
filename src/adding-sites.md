---
title: 'Adding sites'
icon: square-plus
---

## Site analysis

To add sites to Sherlock is relatively straight forward.  But, there is some background that will help
you in your task.

Sherlock relies on the site's designers providing a unique URL for a registered username.  To determine
if a username is available, Sherlock queries that URL, and uses the response to understand if there is
a claimed username already there.

The [data.json](https://github.com/sherlock-project/sherlock/blob/master/sherlock_project/resources/data.json) file contains all of the
information about which sites Sherlock will query usernames for, and how that query should be 
carried out.

Here is an illustrative entry for one site in the 
[data.json](https://github.com/sherlock-project/sherlock/blob/master/sherlock_project/resources/data.json) file.  Following this, is a
more detailed description of each entry.

```json
  "Some Cool Site That Everyone Loves": {
    "errorType": "status_code",
    "regexCheck": "^[a-zA-Z][a-zA-Z0-9_-]*$",
    "url": "https://somecoolsitethateveryoneloves.com/members/{}",
    "urlMain": "https://somecoolsitethateveryoneloves.com",
    "username_claimed": "blue",
    "username_unclaimed": "noonewouldeverusethis7"
  },
```

- **errorType**

  Required field that defines the detection method.
  See the Detection Algorithms section below for more details about the options here.

- **regexCheck**

  Optional field that specifies a regular expression that only matches on a valid username.
  This is used to flag usernames that may not be allowable on a given site.  Note that
  a username that is valid on one site may not be allowed on another site.
- **url**

  Required field that defines the format of a member's URL on the site.
  Use the curly brackets (i.e. "{}") to record where the username appears in the URL.
- **urlMain**

  Required field that defines the site's URL.
- **username_claimed**

  Optional field that defines a username that is claimed.  This is used for tests.
  Note that even though this field is optional for Sherlock functionality, the tests
  will fail if a proper value is not supplied.
- **username_unclaimed**

  Optional field that defines a username that has not been claimed.  This is used for tests.
  Note that even though this field is optional for Sherlock functionality, the tests
  will fail if a proper value is not supplied.

- **urlProbe**

  Optional field that defines a special URL which should be used to determine if a username is supported (this is normally an API call).  If this is not given, then **url** will be used to check for the existence of a username.  This field is useful if detecting the username using **url** is not reliable.  Note that only unauthenticated API calls are supported.

- **request_method**

  Optional field specifying the HTTP method used for the probe request (for example, `GET`, `POST`, `HEAD`, or `PUT`). Defaults to `HEAD` when `errorType` is `"status_code"`, or `GET` otherwise.
- **request_payload**

  Optional JSON payload sent with the request when querying an API endpoint that requires a request body (commonly used with `POST` requests).
- **headers**

  Optional dictionary of custom HTTP headers (such as `Accept-Language` or `Content-Type`) required for the endpoint to return a consistent response.

## Detection algorithms
With the large variety of websites, there are many different ways that detection of the availability of a username can go off the rails.  So, it is important when a new site is added to configure the detection as robustly as possible.  Likewise, it is crucial that tests are written for the site so that we can understand if the detection starts failing for certain sites.

There are three detection algorithms supported at the current time.
### HTTP status
This is the most reliable detection method.  In this detection method, Sherlock does a request of the specific site URL which should exist if the desired username has been taken.  If the username is unclaimed, then the site returns an HTTP Status code (typically a [404 Not Found](https://en.wikipedia.org/wiki/HTTP_404)).

This is by far the most reliable method to detect if a username is available or not.  Unfortunately, it is not supported by all sites.

Here are some examples of what a site using this detection method would be configured:

* Claimed:   https://buzzfeed.com/blue
* Unclaimed: https://buzzfeed.com/noonewouldeverusethis77

Site JSON Data
```json
  "BuzzFeed": {
    "errorType": "status_code",
    "url": "https://buzzfeed.com/{}",
    "urlMain": "https://buzzfeed.com/",
    "username_claimed":   "blue",
    "username_unclaimed": "noonewouldeverusethis77"
  }
```

### Error message
This is the least reliable detection method.  In this detection method, Sherlock does a request of the specific site URL which should exist if the desired username has been taken.  If the username is unclaimed, then the site does not return any discernible HTTP Status code.  Sites with this design will display some error message, or perhaps directly offer the user a chance to sign-up for the site.

For this detection method, Sherlock looks for specific error text.  Since the error message might change with minor updates on the site, this mechanism is the most fragile.

Here are some examples of what a site using this detection method would be configured:

* Claimed:   https://blue.basecamphq.com
* Unclaimed: https://noonewouldeverusethis7.basecamphq.com

Site JSON Data
```json
  "Basecamp": {
    "errorMsg": "The account you were looking for doesn't exist",
    "errorType": "message",
    "url": "https://{}.basecamphq.com",
    "urlMain": "https://basecamp.com/",
    "username_claimed":   "blue",
    "username_unclaimed": "noonewouldeverusethis7"
  }
```

#### Response URL
Some sites redirect unclaimed usernames to a generic page (such as a login page, age gate, or homepage) instead of returning a `404` status code. In this case, configure `"errorType": "response_url"` and set `errorUrl` to the redirect destination URL so Sherlock can detect when a profile does not exist.

### SSR and client-rendered sites (Fetch/XHR API detection)
Sherlock performs plain HTTP requests and does not execute JavaScript. For sites that rely on Server-Side Rendering (SSR) shells or client-side hydration, the initial HTML returned from the profile `url` may not contain any user-specific data.

When HTML inspection fails to distinguish claimed and unclaimed usernames, look for an underlying internal API endpoint instead:

1. Open the profile page in your browser and launch **Developer Tools** (`F12`).
2. Switch to the **Network** tab and filter requests by **Fetch/XHR**.
3. Refresh the page or trigger the username lookup to capture API requests returning JSON data.
4. Identify an **unauthenticated** endpoint whose response clearly differs between a claimed username and an unclaimed username.
5. Map that endpoint into `data.json` using `urlProbe` (and `request_method`, `request_payload`, or `headers` if required).

> **Note:** Only unauthenticated public requests are supported. Do not rely on endpoints that require logins, CAPTCHAs, or anti-bot bypasses. Always verify both a claimed and an unclaimed test username locally to avoid false positives and false negatives.
