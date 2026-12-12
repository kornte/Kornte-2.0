from kornte import _ ,api ,models 


class ProjectPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("project.project")or not self ._model_available ("project.task"):
            return sections 
        Project =self .env ["project.project"]
        Task =self .env ["project.task"]
        project_count =Project .search_count ([("is_template","=",False )])if Project .has_access ("read")else 0 
        task_count =Task .search_count ([("project_id","!=",False ),("has_template_ancestor","=",False )])if Task .has_access ("read")else 0 
        if project_count or task_count :
            sections .append ({
            "key":"projects",
            "name":_ ("Projects"),
            "icon":"fa-tasks",
            "sequence":40 ,
            "items":[
            {"key":"workspace_projects","name":_ ("My Projects"),"url":"/my/projects","icon":"fa-folder-open","sequence":10 },
            {"key":"workspace_tasks","name":_ ("My Tasks"),"url":"/my/tasks","icon":"fa-check-square-o","sequence":20 },
            ],
            })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._model_available ("project.task"):
            return widgets 
        Task =self .env ["project.task"]
        count =Task .search_count ([("project_id","!=",False ),("has_template_ancestor","=",False )])if Task .has_access ("read")else 0 
        if count :
            widgets .append ({
            "key":"tasks",
            "title":_ ("Tasks"),
            "value":count ,
            "subtitle":_ ("Tasks shared with you"),
            "url":"/my/tasks",
            "sequence":40 ,
            })
        return widgets 
