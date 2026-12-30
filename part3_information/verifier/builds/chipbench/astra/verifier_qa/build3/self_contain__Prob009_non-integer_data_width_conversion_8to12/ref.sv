module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [11:0] data_out
);
reg [7:0] previous_byte;
integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin previous_byte<=0;count<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) begin
   previous_byte<=data_in;
   case(count)
    0:count<=1;
    1:begin data_out<={previous_byte,data_in[7:4]};valid_out<=1;count<=2;end
    2:begin data_out<={previous_byte[3:0],data_in};valid_out<=1;count<=0;end
   endcase
  end
 end
endmodule
