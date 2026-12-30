module RefModule(clk,rst,data,flag);
input wire clk;
input wire rst;
input wire data;
output reg flag;
reg [3:0] sh; reg [2:0] n; reg accept; always @(posedge clk or negedge rst) if(!rst) begin sh<=0;n<=0;accept<=0;flag<=0;end else begin sh<={sh[2:0],data}; if(n<4)n<=n+1'b1; accept<= n>=3 && {sh[2:0],data}==4'b1011; flag<=accept; end
endmodule
