module RefModule(clk,rst_n,data_in,valid_a,ready_b,ready_a,valid_b,data_out);
input clk;input rst_n;input [7:0] data_in;input valid_a;input ready_b;
output ready_a;output valid_b;output [9:0] data_out;
reg [9:0] data_out; reg valid_b; reg [1:0] count; wire ready_a = rst_n && (!valid_b || ready_b); always @(posedge clk or negedge rst_n) if(!rst_n) begin data_out<=0; valid_b<=0; count<=0; end else if(ready_a) begin if(valid_a) begin if(count==0) data_out<=data_in; else data_out<=data_out+data_in; if(count==3) begin valid_b<=1; count<=0; end else begin valid_b<=0; count<=count+1'b1; end end else if(ready_b) valid_b<=0; end
endmodule
