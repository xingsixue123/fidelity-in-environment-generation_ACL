module RefModule(clk,rst,data,flag);
input clk;input rst;input data;
output flag;
reg [2:0] state; wire flag=rst && state==4; always @(posedge clk or negedge rst) if(!rst) state<=0; else if(state==4) state<=data?1:0; else if(data) state<=state+1'b1;
endmodule
