module RefModule(clk,rst_n,valid_in,data_in,valid_out,data_out);
input clk;input rst_n;input valid_in;input [7:0] data_in;
output valid_out;output [15:0] data_out;
reg valid_out; reg [15:0] data_out; reg [7:0] first; reg have; reg pending; reg [15:0] word; always @(posedge clk or negedge rst_n) if(!rst_n) begin valid_out<=0; data_out<=0; first<=0; have<=0; pending<=0; word<=0; end else begin valid_out<=pending; if(pending) data_out<=word; pending<=0; if(valid_in) begin if(!have) begin first<=data_in; have<=1; end else begin word<={first,data_in}; pending<=1; have<=0; end end end
endmodule
