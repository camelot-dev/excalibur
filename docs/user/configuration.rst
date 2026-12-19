.. _configuration:

Configuration
=============

Excalibur stores its settings in an INI file. By default, the file is
``~/excalibur/excalibur.cfg`` and the metadata database is stored in the same
directory. On first start, Excalibur creates the configuration file from its
built-in template if it does not already exist.

Configuration location
----------------------

Two environment variables control where Excalibur looks for configuration:

``EXCALIBUR_HOME``
    The default Excalibur home directory, ``~/excalibur``. This is also used
    when expanding ``{EXCALIBUR_HOME}`` in the generated configuration.

``EXCALIBUR_CONFIG``
    The full path to a specific configuration file. This is useful when the
    configuration is stored outside the Excalibur home directory.

Values are read from the configuration file and then from Excalibur's built-in
defaults. Environment variables and ``~`` in configuration values are expanded
when the values are read.

The web server host and port can also be overridden for the
``excalibur webserver`` command with ``EXCALIBUR_WEB_HOST`` and
``EXCALIBUR_WEB_PORT``. These environment variables take precedence over the
``[webserver]`` section.

Default configuration
---------------------

The following example is the default configuration template shipped with
Excalibur. It includes every available setting and the inline comments from
the template:

.. literalinclude:: ../../excalibur/config_templates/default_excalibur.cfg
   :language: ini

The main settings are:

``[core] executor``
    The task executor. Use ``SequentialExecutor`` for local processing or
    ``CeleryExecutor`` with the worker and broker settings below.

``[core] sql_alchemy_conn``
    The SQLAlchemy connection URL for the metadata database. SQLite is used by
    default. The configuration validation requires a non-SQLite database when
    ``CeleryExecutor`` is selected.

``[webserver] web_server_host`` and ``web_server_port``
    The interface and port used by ``excalibur webserver``.

``[webserver] secret_key``
    The Flask secret key. Change the default value before exposing the web
    interface to other users or to a network beyond localhost.

``[celery]``
    The Celery application, worker concurrency, broker URL, queue, and
    configuration import path. These settings apply when using
    ``CeleryExecutor`` together with ``excalibur worker``.

For example, to keep the default sequential executor but listen on port 8080,
use:

.. code-block:: ini

    [webserver]
    web_server_host = 127.0.0.1
    web_server_port = 8080

After changing the configuration, restart the Excalibur web server.
