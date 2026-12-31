local deep = require("parts.deep")
return { shout = function(s) return s:upper() .. deep.mark end, fail = function() error("in utils") end }
