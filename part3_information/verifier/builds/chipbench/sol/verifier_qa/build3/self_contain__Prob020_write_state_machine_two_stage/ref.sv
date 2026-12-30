module RefModule (input wire clk, input wire rst, input wire data, output logic flag);
integer s; always @(posedge clk or negedge rst) if(!rst) s<=0; else if(s==4) s<=data?1:0; else if(data) s<=s+1; always @* flag=rst && s==4;
endmodule
