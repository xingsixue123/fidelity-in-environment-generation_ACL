module RefModule(clk,rst_n,valid_a,data_a,ready_a,valid_b,data_b);
input wire clk;
input wire rst_n;
input wire valid_a;
input wire data_a;
output reg ready_a;
output reg valid_b;
output reg [5:0] data_b;
 reg [5:0] sh; reg [2:0] cnt; always @(posedge clk or negedge rst_n) if(!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; sh<=0; cnt<=0; end else begin ready_a<=1; valid_b<=0; if(valid_a&&ready_a) begin sh[cnt]<=data_a; if(cnt==5) begin data_b<={data_a,sh[4:0]}; cnt<=0; valid_b<=1; end else cnt<=cnt+1'b1; end end
endmodule
