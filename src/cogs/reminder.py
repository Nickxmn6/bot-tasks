import discord
from discord.ext import commands, tasks
from discord import ButtonStyle, TextStyle
from discord.ui import Button, View, Modal, TextInput
from datetime import datetime, timedelta
import json
import asyncio
import io
import calendar

class TaskStatus:
    PENDING = "⏳ Pending"
    COMPLETED = "✅ Completed"

class TaskPriority:
    LOW = "🟢 Low"
    MEDIUM = "🟡 Medium"
    HIGH = "🔴 High"

class TaskCategory:
    STUDY = "📚 Study"
    WORK = "💼 Work"
    PERSONAL = "🏠 Personal"
    OTHER = "📌 Other"

class AddTaskModal(Modal):
    def __init__(self):
        super().__init__(title="Add New Task")
        
        self.task_name = TextInput(
            label="Task Description",
            placeholder="Enter your task description",
            style=TextStyle.paragraph,
            required=True
        )
        self.add_item(self.task_name)

        self.deadline_date = TextInput(
            label="Deadline Date",
            placeholder="YYYY-MM-DD",
            style=TextStyle.short,
            required=True
        )
        self.add_item(self.deadline_date)

        self.deadline_time = TextInput(
            label="Deadline Time",
            placeholder="HH:MM",
            style=TextStyle.short,
            required=True
        )
        self.add_item(self.deadline_time)

        self.category = TextInput(
            label="Category",
            placeholder="study/work/personal/other",
            style=TextStyle.short,
            required=True
        )
        self.add_item(self.category)

        self.priority = TextInput(
            label="Priority",
            placeholder="low/medium/high",
            style=TextStyle.short,
            required=True
        )
        self.add_item(self.priority)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            task = self.task_name.value
            date = self.deadline_date.value
            time = self.deadline_time.value
            category = self.category.value
            priority = self.priority.value
            
            await interaction.response.defer()
            await interaction.client.get_cog('Reminder').add_task_from_modal(
                interaction, 
                date, 
                time, 
                task,
                category,
                priority
            )
            
        except Exception as e:
            if not interaction.response.is_done():
                await interaction.response.send_message(f"Error: {str(e)}", ephemeral=True)
            else:
                await interaction.followup.send(f"Error: {str(e)}", ephemeral=True)

class TaskView(View):
    def __init__(self):
        super().__init__(timeout=None)
        
        add_button = Button(
            style=ButtonStyle.green,
            label="Add New Task",
            emoji="📝",
            custom_id="add_task"
        )
        add_button.callback = self.add_task_callback
        
        view_button = Button(
            style=ButtonStyle.blurple,
            label="View Active Tasks",
            emoji="📋",
            custom_id="view_tasks"
        )
        view_button.callback = self.view_tasks_callback

        history_button = Button(
            style=ButtonStyle.gray,
            label="View Completed Tasks",
            emoji="✅",
            custom_id="view_history"
        )
        history_button.callback = self.view_history_callback
        
        self.add_item(add_button)
        self.add_item(view_button)
        self.add_item(history_button)

    async def add_task_callback(self, interaction: discord.Interaction):
        modal = AddTaskModal()
        await interaction.response.send_modal(modal)

    async def view_tasks_callback(self, interaction: discord.Interaction):
        await interaction.client.get_cog('Reminder').list_tasks_button(interaction)

    async def view_history_callback(self, interaction: discord.Interaction):
        await interaction.client.get_cog('Reminder').list_completed_tasks(interaction)

class TaskSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(TaskFilterSelect())

class TaskFilterSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="All Tasks", description="View all tasks", emoji="📋", value="all"),
            discord.SelectOption(label="Due Today", description="Tasks due today", emoji="⏰", value="today"),
            discord.SelectOption(label="Due This Week", description="Tasks due this week", emoji="📅", value="week"),
            discord.SelectOption(label="Overdue", description="Overdue tasks", emoji="⚠️", value="overdue")
        ]
        super().__init__(placeholder="Filter tasks...", options=options)

class Reminder(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.tasks_file = "tasks.json"
        self.completed_tasks_file = "completed_tasks.json"
        self.tasks = self.load_tasks()
        self.completed_tasks = self.load_completed_tasks()
        self.check_reminders.start()

    def load_tasks(self):
        try:
            with open(self.tasks_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def save_tasks(self):
        with open(self.tasks_file, 'w') as f:
            json.dump(self.tasks, f, indent=4)

    def load_completed_tasks(self):
        try:
            with open(self.completed_tasks_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def save_completed_tasks(self):
        with open(self.completed_tasks_file, 'w') as f:
            json.dump(self.completed_tasks, f, indent=4)

    @commands.command(name="addtask")
    async def add_task(self, ctx, date: str, time: str, *, task: str):
        """Add a task with deadline. Format: !addtask YYYY-MM-DD HH:MM task_description"""
        try:
            deadline = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
            current_time = datetime.now()

            if deadline < current_time:
                await ctx.send("Cannot set deadline for past time!")
                return

            user_id = str(ctx.author.id)
            if user_id not in self.tasks:
                self.tasks[user_id] = []

            task_data = {
                "task": task,
                "deadline": deadline.strftime("%Y-%m-%d %H:%M"),
                "status": TaskStatus.PENDING,
                "channel_id": ctx.channel.id,
                "completed_at": None,
                "last_reminder": None,
                "reminder_count": 0
            }

            self.tasks[user_id].append(task_data)
            self.save_tasks()

            embed = discord.Embed(
                title="✨ New Task Added",
                color=discord.Color.green()
            )
            embed.add_field(name="Task", value=task, inline=False)
            embed.add_field(name="Deadline", value=f"📅 {date} ⏰ {time}", inline=False)
            embed.add_field(name="Status", value=TaskStatus.PENDING, inline=False)
            
            await ctx.send(embed=embed)

        except ValueError:
            await ctx.send("❌ Invalid date/time format! Use: YYYY-MM-DD HH:MM")

    @commands.command(name="tasks")
    async def list_tasks(self, ctx):
        """List active tasks"""
        user_id = str(ctx.author.id)
        if user_id not in self.tasks or not self.tasks[user_id]:
            embed = discord.Embed(
                title="📋 Your Tasks",
                description="You have no active tasks!",
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title="📋 Your Active Tasks",
            color=discord.Color.blue()
        )

        # Only show pending tasks
        pending_tasks = [task for task in self.tasks[user_id] if task["status"] == TaskStatus.PENDING]
        
        if not pending_tasks:
            embed.description = "You have no active tasks!"
            await ctx.send(embed=embed)
            return

        for idx, task in enumerate(pending_tasks, 1):
            deadline = datetime.strptime(task["deadline"], "%Y-%m-%d %H:%M")
            time_left = deadline - datetime.now()

            value = f"📝 {task['task']}\n"
            value += f"📂 Category: {task.get('category', TaskCategory.OTHER)}\n"
            value += f"🎯 Priority: {task.get('priority', TaskPriority.MEDIUM)}\n"
            value += f"⏰ Deadline: {task['deadline']}\n"

            if time_left.days < 0:
                value += "⚠️ OVERDUE!\n"
            else:
                value += f"⏳ Time left: {time_left.days} days {time_left.seconds//3600} hours\n"

            embed.add_field(
                name=f"Task {idx}",
                value=value,
                inline=False
            )

        await ctx.send(embed=embed)

    @commands.command(name="complete")
    async def complete_task(self, ctx, task_number: int):
        """Mark a task as completed and move it to completed tasks"""
        user_id = str(ctx.author.id)
        
        # Get only pending tasks
        pending_tasks = [task for task in self.tasks[user_id] if task["status"] == TaskStatus.PENDING]
        
        if not pending_tasks:
            await ctx.send("You have no active tasks!")
            return

        if task_number < 1 or task_number > len(pending_tasks):
            await ctx.send("Invalid task number!")
            return

        # Find and remove the task from active tasks
        task_to_complete = pending_tasks[task_number-1]
        self.tasks[user_id].remove(task_to_complete)
        
        # Update task status and completion time
        task_to_complete["status"] = TaskStatus.COMPLETED
        task_to_complete["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # Add to completed tasks
        if user_id not in self.completed_tasks:
            self.completed_tasks[user_id] = []
        self.completed_tasks[user_id].append(task_to_complete)

        # Save both task lists
        self.save_tasks()
        self.save_completed_tasks()

        embed = discord.Embed(
            title="🎉 Task Completed!",
            description=f"Task: {task_to_complete['task']}",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)

        # Show updated task list
        await self.list_tasks(ctx)

    @tasks.loop(minutes=1)
    async def check_reminders(self):
        current_time = datetime.now()
        
        for user_id, tasks in self.tasks.items():
            for task in tasks:
                if task["status"] == TaskStatus.COMPLETED:
                    continue

                deadline = datetime.strptime(task["deadline"], "%Y-%m-%d %H:%M")
                time_until_deadline = deadline - current_time
                
                # Reset reminder count at the start of each day
                if task["last_reminder"]:
                    last_reminder = datetime.strptime(task["last_reminder"], "%Y-%m-%d %H:%M")
                    if current_time.date() > last_reminder.date():
                        task["reminder_count"] = 0

                should_remind = False
                # Reminder logic based on time until deadline
                if time_until_deadline.days > 1:
                    # Daily reminder for tasks more than 1 day away
                    if task["reminder_count"] == 0:
                        should_remind = True
                elif time_until_deadline.days == 1:
                    # Every 10 minutes when 1 day remaining
                    minutes_since_last = float('inf')
                    if task["last_reminder"]:
                        last_reminder = datetime.strptime(task["last_reminder"], "%Y-%m-%d %H:%M")
                        minutes_since_last = (current_time - last_reminder).total_seconds() / 60
                    
                    if minutes_since_last >= 10:  # Remind every 10 minutes
                        should_remind = True
                elif time_until_deadline.days < 1 and time_until_deadline.seconds > 0:
                    # Every 5 minutes in last 24 hours
                    minutes_since_last = float('inf')
                    if task["last_reminder"]:
                        last_reminder = datetime.strptime(task["last_reminder"], "%Y-%m-%d %H:%M")
                        minutes_since_last = (current_time - last_reminder).total_seconds() / 60
                    
                    if minutes_since_last >= 5:  # Remind every 5 minutes
                        should_remind = True

                if should_remind:
                    channel = self.bot.get_channel(task["channel_id"])
                    if channel:
                        task["reminder_count"] += 1
                        task["last_reminder"] = current_time.strftime("%Y-%m-%d %H:%M")
                        self.save_tasks()

                        embed = discord.Embed(
                            title="⚠️ URGENT Task Reminder" if time_until_deadline.days <= 1 else "⏰ Task Reminder",
                            description=f"<@{user_id}>, don't forget your task!",
                            color=discord.Color.red() if time_until_deadline.days <= 1 else discord.Color.gold()
                        )
                        embed.add_field(name="Task", value=task["task"], inline=False)
                        embed.add_field(name="Deadline", value=task["deadline"], inline=False)
                        
                        # Format time left message
                        if time_until_deadline.days > 0:
                            time_left = f"{time_until_deadline.days} days, {time_until_deadline.seconds//3600} hours"
                        else:
                            hours = time_until_deadline.seconds//3600
                            minutes = (time_until_deadline.seconds%3600)//60
                            time_left = f"{hours} hours, {minutes} minutes"
                        
                        embed.add_field(
                            name="⚠️ Time Left",
                            value=time_left,
                            inline=False
                        )
                        await channel.send(embed=embed)

    @check_reminders.before_loop
    async def before_check_reminders(self):
        await self.bot.wait_until_ready()

    @commands.command(name="dashboard")
    async def show_dashboard(self, ctx):
        """Shows the task management dashboard"""
        embed = discord.Embed(
            title="📋 Task Management Dashboard",
            description="Use the buttons below to manage your tasks",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed, view=TaskView())

    async def add_task_from_modal(self, interaction, date, time, task, category, priority):
        """Handle task addition from modal submission"""
        try:
            deadline = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
            current_time = datetime.now()

            if deadline < current_time:
                await interaction.followup.send("Cannot set deadline for past time!", ephemeral=True)
                return

            user_id = str(interaction.user.id)
            if user_id not in self.tasks:
                self.tasks[user_id] = []

            # Convert category string to TaskCategory
            category_map = {
                "study": TaskCategory.STUDY,
                "work": TaskCategory.WORK,
                "personal": TaskCategory.PERSONAL,
                "other": TaskCategory.OTHER
            }
            
            priority_map = {
                "low": TaskPriority.LOW,
                "medium": TaskPriority.MEDIUM,
                "high": TaskPriority.HIGH
            }

            task_category = category_map.get(category.lower(), TaskCategory.OTHER)
            task_priority = priority_map.get(priority.lower(), TaskPriority.MEDIUM)

            task_data = {
                "task": task,
                "deadline": deadline.strftime("%Y-%m-%d %H:%M"),
                "status": TaskStatus.PENDING,
                "channel_id": interaction.channel_id,
                "completed_at": None,
                "last_reminder": None,
                "reminder_count": 0,
                "category": task_category,
                "priority": task_priority,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
            }

            self.tasks[user_id].append(task_data)
            self.save_tasks()

            embed = discord.Embed(
                title="✨ New Task Added",
                color=discord.Color.green()
            )
            embed.add_field(name="Task", value=task, inline=False)
            embed.add_field(name="Category", value=task_category, inline=True)
            embed.add_field(name="Priority", value=task_priority, inline=True)
            embed.add_field(name="Deadline", value=f"📅 {date} ⏰ {time}", inline=False)
            embed.add_field(name="Status", value=TaskStatus.PENDING, inline=False)
            
            await interaction.followup.send(embed=embed)

        except ValueError:
            await interaction.followup.send("❌ Invalid date/time format! Use: YYYY-MM-DD HH:MM", ephemeral=True)

    async def list_tasks_button(self, interaction):
        """Handle task listing from button press"""
        user_id = str(interaction.user.id)
        if user_id not in self.tasks or not self.tasks[user_id]:
            await interaction.response.send_message("You have no tasks!", ephemeral=True)
            return

        embed = self.create_task_list_embed(user_id)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    def create_task_list_embed(self, user_id: str):
        """Create embed for task list"""
        embed = discord.Embed(
            title="📋 Your Active Tasks",
            color=discord.Color.blue()
        )
        
        pending_tasks = [task for task in self.tasks[user_id] if task["status"] == TaskStatus.PENDING]
        
        if not pending_tasks:
            embed.description = "You have no active tasks!"
            return embed

        for idx, task in enumerate(pending_tasks, 1):
            deadline = datetime.strptime(task["deadline"], "%Y-%m-%d %H:%M")
            time_left = deadline - datetime.now()

            value = f"📝 {task['task']}\n"
            value += f"📂 Category: {task.get('category', TaskCategory.OTHER)}\n"
            value += f"🎯 Priority: {task.get('priority', TaskPriority.MEDIUM)}\n"
            value += f"⏰ Deadline: {task['deadline']}\n"

            if time_left.days < 0:
                value += "⚠️ OVERDUE!\n"
            else:
                value += f"⏳ Time left: {time_left.days} days {time_left.seconds//3600} hours\n"

            embed.add_field(
                name=f"Task {idx}",
                value=value,
                inline=False
            )
        
        return embed

    @commands.command(name="history")
    async def show_completed_tasks(self, ctx):
        """Show completed tasks history"""
        await self.list_completed_tasks_embed(ctx)

    async def list_completed_tasks(self, interaction):
        """Handle completed tasks listing from button press"""
        user_id = str(interaction.user.id)
        if user_id not in self.completed_tasks or not self.completed_tasks[user_id]:
            await interaction.response.send_message("You have no completed tasks!", ephemeral=True)
            return

        embed = self.create_completed_tasks_embed(user_id)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def list_completed_tasks_embed(self, ctx):
        """Handle completed tasks listing from command"""
        user_id = str(ctx.author.id)
        if user_id not in self.completed_tasks or not self.completed_tasks[user_id]:
            await ctx.send("You have no completed tasks!")
            return

        embed = self.create_completed_tasks_embed(user_id)
        await ctx.send(embed=embed)

    def create_completed_tasks_embed(self, user_id: str):
        """Create embed for completed tasks list"""
        embed = discord.Embed(
            title="✅ Completed Tasks History",
            color=discord.Color.green()
        )
        
        for idx, task in enumerate(self.completed_tasks[user_id], 1):
            value = f"📝 {task['task']}\n"
            value += f"⏰ Deadline was: {task['deadline']}\n"
            value += f"✅ Completed on: {task['completed_at']}\n"

            embed.add_field(
                name=f"Task {idx}",
                value=value,
                inline=False
            )
        
        return embed

    # Command to send formatted embed in Discord
    @commands.command(name="taskhelp")
    async def show_help(self, ctx):
        embed = discord.Embed(
            title="🤖 Task Bot Command Guide",
            description="All available commands for the Task Management Bot",
            color=discord.Color.blue()
        )

        # Main Dashboard Section
        embed.add_field(
            name="🎛️ Main Dashboard",
            value="```!dashboard```\n• Opens interactive dashboard with buttons for all functions",
            inline=False
        )

        # Task Management Section
        embed.add_field(
            name="📝 Task Management",
            value=(
                "**Add Task**\n"
                "```!addtask YYYY-MM-DD HH:MM Your task description```\n"
                "Example: `!addtask 2025-09-26 14:30 Complete math homework`\n\n"
                "**View Tasks**\n"
                "```!tasks```View all tasks\n"
                "```!tasks pending```View pending tasks\n"
                "```!tasks completed```View completed tasks\n\n"
                "**Complete Task**\n"
                "```!complete [task number]```\n"
                "Example: `!complete 1`"
            ),
            inline=False
        )

        # History Section
        embed.add_field(
            name="📋 History",
            value="```!history```\n• View your completed tasks history",
            inline=False
        )

        # Tips Section
        embed.add_field(
            name="💡 Tips",
            value=(
                "• Use `!dashboard` for the easiest interaction\n"
                "• Tasks will automatically be reminded:\n"
                "  - Daily for tasks > 24h away\n"
                "  - Up to 10 times in last 24h before deadline\n"
                "• Completed tasks are automatically archived"
            ),
            inline=False
        )

        # Time Format Section
        embed.add_field(
            name="🕒 Time Format",
            value=(
                "• Date: YYYY-MM-DD (Example: 2025-09-25)\n"
                "• Time: HH:MM (Example: 14:30)"
            ),
            inline=False
        )

        await ctx.send(embed=embed)

    def create_progress_bar(time_left: timedelta, total_time: timedelta) -> str:
        progress = 1 - (time_left.total_seconds() / total_time.total_seconds())
        bar_length = 10
        filled = int(bar_length * progress)
        bar = "▰" * filled + "▱" * (bar_length - filled)
        return bar

    def create_task_embed(self, task, index):
        embed = discord.Embed(
            title=f"Task #{index}: {task['task']}",
            color=self.get_priority_color(task['priority'])
        )
        
        # Add progress bar
        total_time = task['deadline'] - task['created_at']
        time_left = task['deadline'] - datetime.now()
        progress = self.create_progress_bar(time_left, total_time)
        
        embed.add_field(
            name="Progress",
            value=f"{progress} {int((1 - time_left.total_seconds() / total_time.total_seconds()) * 100)}%",
            inline=False
        )
        
        embed.add_field(name="Category", value=task['category'], inline=True)
        embed.add_field(name="Priority", value=task['priority'], inline=True)
        embed.add_field(name="Due", value=f"<t:{int(task['deadline'].timestamp())}:R>", inline=True)
        
        return embed

    async def add_task_reactions(self, message):
        await message.add_reaction("✅")  # Complete
        await message.add_reaction("📝")  # Edit
        await message.add_reaction("🗑️")  # Delete
        await message.add_reaction("⏰")  # Snooze

    @commands.command(name="export")
    async def export_tasks(self, ctx, format="csv"):
        """Export tasks to file"""
        user_id = str(ctx.author.id)
        if format == "csv":
            file_content = self.export_to_csv(user_id)
            file = discord.File(io.StringIO(file_content), filename="tasks.csv")
            await ctx.send("Here are your tasks:", file=file)

class TaskTemplate:
    TEMPLATES = {
        "assignment": {
            "category": TaskCategory.STUDY,
            "priority": TaskPriority.HIGH,
            "reminder_schedule": "1d,12h,6h,1h"
        },
        "meeting": {
            "category": TaskCategory.WORK,
            "priority": TaskPriority.MEDIUM,
            "reminder_schedule": "1h,30m,10m"
        }
    }

class DateSelectView(View):
    def __init__(self):
        super().__init__()
        
        # Year Select
        years = [str(datetime.now().year + i) for i in range(3)]  # Current year + 2 years
        self.year_select = discord.ui.Select(
            placeholder="Select Year",
            options=[discord.SelectOption(label=year) for year in years],
            custom_id="year_select"
        )
        
        # Month Select
        months = [
            ("01", "January"), ("02", "February"), ("03", "March"),
            ("04", "April"), ("05", "May"), ("06", "June"),
            ("07", "July"), ("08", "August"), ("09", "September"),
            ("10", "October"), ("11", "November"), ("12", "December")
        ]
        self.month_select = discord.ui.Select(
            placeholder="Select Month",
            options=[discord.SelectOption(label=name, value=num) for num, name in months],
            custom_id="month_select"
        )
        
        # Day Select (will be updated based on month)
        self.day_select = discord.ui.Select(
            placeholder="Select Day",
            options=[discord.SelectOption(label=str(i).zfill(2)) for i in range(1, 32)],
            custom_id="day_select"
        )
        
        # Time Select
        hours = [str(i).zfill(2) for i in range(24)]
        minutes = ["00", "15", "30", "45"]
        self.time_select = discord.ui.Select(
            placeholder="Select Time",
            options=[
                discord.SelectOption(label=f"{h}:{m}")
                for h in hours
                for m in minutes
            ],
            custom_id="time_select"
        )

        # Confirm Button
        self.confirm_button = discord.ui.Button(
            style=discord.ButtonStyle.green,
            label="Confirm",
            custom_id="confirm_date"
        )

        # Add all components
        self.add_item(self.year_select)
        self.add_item(self.month_select)
        self.add_item(self.day_select)
        self.add_item(self.time_select)
        self.add_item(self.confirm_button)

        # Store selected values
        self.selected_date = None
        self.selected_time = None

        # Add callbacks
        self.year_select.callback = self.year_callback
        self.month_select.callback = self.month_callback
        self.day_select.callback = self.day_callback
        self.time_select.callback = self.time_callback
        self.confirm_button.callback = self.confirm_callback

    async def year_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        self.update_days()

    async def month_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        self.update_days()

    async def day_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()

    async def time_callback(self, interaction: discord.Interaction):
        await interaction.response.defer()

    def update_days(self):
        year = int(self.year_select.values[0]) if self.year_select.values else datetime.now().year
        month = int(self.month_select.values[0]) if self.month_select.values else datetime.now().month
        
        # Get number of days in selected month
        _, days_in_month = calendar.monthrange(year, month)
        
        # Update day options
        self.day_select.options = [
            discord.SelectOption(label=str(i).zfill(2))
            for i in range(1, days_in_month + 1)
        ]

    async def confirm_callback(self, interaction: discord.Interaction):
        if not all([self.year_select.values, self.month_select.values, 
                   self.day_select.values, self.time_select.values]):
            await interaction.response.send_message("Please select all date/time values!", ephemeral=True)
            return

        date_str = f"{self.year_select.values[0]}-{self.month_select.values[0]}-{self.day_select.values[0]}"
        time_str = self.time_select.values[0]
        
        # Store the selected date/time
        self.selected_date = date_str
        self.selected_time = time_str
        
        # Disable all selects and button
        self.year_select.disabled = True
        self.month_select.disabled = True
        self.day_select.disabled = True
        self.time_select.disabled = True
        self.confirm_button.disabled = True
        
        await interaction.response.edit_message(view=self)

async def setup(bot):
    await bot.add_cog(Reminder(bot))