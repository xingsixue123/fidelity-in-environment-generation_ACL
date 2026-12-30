`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [11:0] data_out);
reg [7:0] previous;
integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin previous<=0; count<=0; valid_out<=0; data_out<=0; end
 else begin
  valid_out<=0;
  if(valid_in) begin
   previous<=data_in;
   case(count)
    0:count<=1;
    1:begin count<=2; data_out<={previous,data_in[7:4]}; valid_out<=1; end
    2:begin count<=0; data_out<={previous[3:0],data_in}; valid_out<=1; end
   endcase
  end
 end
endmodule
