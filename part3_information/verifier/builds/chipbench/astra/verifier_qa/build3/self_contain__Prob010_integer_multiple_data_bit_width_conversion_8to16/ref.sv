module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [15:0] data_out
);
reg pending;
reg [7:0] first_byte;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin pending<=0;first_byte<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) begin
   pending<=!pending;
   if(pending) begin data_out<={first_byte,data_in};valid_out<=1;end
   else first_byte<=data_in;
  end
 end
endmodule
