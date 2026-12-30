module RefModule(clk,rst_n,valid_in,data_in,valid_out,data_out);
input wire clk;
input wire rst_n;
input wire valid_in;
input wire [23:0] data_in;
output reg valid_out;
output reg [127:0] data_out;
 reg [127:0] sh; reg [3:0] cnt; always @(posedge clk or negedge rst_n) if(!rst_n) begin valid_out<=0; data_out<=0; sh<=0; cnt<=0; end else begin valid_out<=0; if(valid_in) begin sh<={sh[103:0],data_in}; if(cnt==5) begin data_out<={sh[119:0],data_in[23:16]}; valid_out<=1; end if(cnt==10) begin data_out<={sh[111:0],data_in[23:8]}; valid_out<=1; end if(cnt==15) begin data_out<={sh[103:0],data_in}; valid_out<=1; end cnt<=cnt+1'b1; end end
endmodule
