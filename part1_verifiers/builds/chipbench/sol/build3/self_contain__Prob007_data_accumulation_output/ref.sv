module RefModule(clk,rst_n,data_in,valid_a,ready_b,ready_a,valid_b,data_out);
input wire clk;
input wire rst_n;
input wire [7:0] data_in;
input wire valid_a;
input wire ready_b;
output wire ready_a;
output reg valid_b;
output reg [9:0] data_out;
  reg [1:0] cnt; assign ready_a=!(valid_b&&!ready_b); always @(posedge clk or negedge rst_n) if(!rst_n) begin valid_b<=0; data_out<=0; cnt<=0; end else begin if(valid_b&&ready_b) valid_b<=0; if(valid_a&&ready_a) begin if(cnt==0) data_out<=data_in; else data_out<=data_out+data_in; if(cnt==3) begin cnt<=0; valid_b<=1; end else cnt<=cnt+1'b1; end end
endmodule
