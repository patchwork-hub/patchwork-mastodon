# frozen_string_literal: true

# The RedisConfiguration unit specs construct fresh config objects and
# assert the default port with no Redis environment variables. Rails has
# already initialized its own isolated worktree connections at this point.
RSpec.configure do |config|
  config.around(:each, file_path: %r{/spec/lib/mastodon/redis_configuration_spec\.rb$}) do |example|
    ClimateControl.modify(REDIS_PORT: nil) { example.run }
  end
end
