module RefModule(clk,rst_n,a,match);
input wire clk;
input wire rst_n;
input wire a;
output reg match;
reg [7:0] sh;  always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=0; match<=0; end else begin sh<={sh[6:0],a}; match<=sh==8'b01110001; end
endmodule
