#!/bin/bash
# Script to set up permanent API key access

NEW_KEY="$1"

if [ -z "$NEW_KEY" ]; then
    echo "❌ Usage: ./setup_permanent_api_key.sh <your-new-api-key>"
    exit 1
fi

echo "🔧 Setting up permanent API key access..."

# Test the key first
echo "🧪 Testing API key..."
python3 test_api_key.py "$NEW_KEY"

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Key works! Setting up permanent access..."

    # Add to .zshrc (since user is on zsh)
    echo "" >> ~/.zshrc
    echo "# OpenAI API Key - Auto-added by CocoIndex setup" >> ~/.zshrc
    echo "export OPENAI_API_KEY=\"$NEW_KEY\"" >> ~/.zshrc

    # Update current .env file
    sed -i.bak "s/OPENAI_API_KEY=.*/OPENAI_API_KEY=$NEW_KEY/" .env

    # Set for current session
    export OPENAI_API_KEY="$NEW_KEY"

    echo "✅ API key installed in:"
    echo "   • ~/.zshrc (permanent for all future sessions)"
    echo "   • .env file (for this project)"
    echo "   • Current session"
    echo ""
    echo "🎯 Ready to run BAML extraction!"

else
    echo ""
    echo "❌ API key test failed. Please get a working key first."
    echo "   Go to: https://platform.openai.com/account/api-keys"
fi