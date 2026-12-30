module RefModule(clk,rst_n,valid_a,data_a,ready_a,valid_b,data_b);
input clk;input rst_n;input valid_a;input data_a;
output ready_a;output valid_b;output [5:0] data_b;
reg ready_a,valid_b; reg [5:0] data_b,sh; reg [2:0] count; always @(posedge clk or negedge rst_n) if(!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; sh<=0; count<=0; end else begin ready_a<=1; valid_b<=0; if(valid_a && ready_a) begin sh[count]<=data_a; if(count==5) begin data_b<={data_a,sh[4:0]}; valid_b<=1; count<=0; end else count<=count+1'b1; end end
endmodule
