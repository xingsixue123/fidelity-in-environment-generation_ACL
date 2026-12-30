// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag);
integer state;
always @(posedge clk or negedge rst)
 if(!rst) state<=0;
 else if(state==4) state<=data ? 1:0;
 else if(data) state<=state+1;
assign flag=rst && state==4;
endmodule
