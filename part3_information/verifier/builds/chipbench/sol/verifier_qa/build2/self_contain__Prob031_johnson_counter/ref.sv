module RefModule(clk,rst_n,Q);
input clk;input rst_n;
output [3:0] Q;
reg [3:0] Q; always @(posedge clk or negedge rst_n) if(!rst_n) Q<=0; else Q<={~Q[0],Q[3:1]};
endmodule
