module RefModule(clk,rst_n,valid_in,data_in,valid_out,data_out);
input wire clk;
input wire rst_n;
input wire valid_in;
input wire [7:0] data_in;
output reg valid_out;
output reg [15:0] data_out;
  reg [7:0] first; reg half; always @(posedge clk or negedge rst_n) if(!rst_n) begin valid_out<=0; data_out<=0; first<=0; half<=0; end else begin valid_out<=0; if(valid_in) begin if(!half) first<=data_in; else begin data_out<={first,data_in}; valid_out<=1; end half<=~half; end end
endmodule
