// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag
);
integer state;
assign flag=rst && state==4;
always @(posedge clk or negedge rst) begin
 if(!rst) state<=0;
 else if(state==4) state<=data?1:0;
 else if(data) state<=state+1;
end
endmodule
