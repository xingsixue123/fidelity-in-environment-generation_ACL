module RefModule(input wire clk,
input wire rst_n,
input wire valid_in,
input wire [7:0] data_in,
output logic valid_out,
output logic [15:0] data_out);
reg [7:0] first; reg have; reg pending; reg [15:0] word_; always @(posedge clk or negedge rst_n) if(!rst_n) begin first<=0;have<=0;pending<=0;word_<=0;valid_out<=0;data_out<=0;end else begin valid_out<=pending; if(pending) data_out<=word_; pending<=0; if(valid_in) if(!have) begin first<=data_in;have<=1;end else begin word_<={first,data_in};pending<=1;have<=0;end end
endmodule
