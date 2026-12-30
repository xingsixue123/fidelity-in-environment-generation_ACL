// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out);
reg [127:0] buffer;reg [3:0] count;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin buffer<=0;count<=0;data_out<=0;valid_out<=0; end
  else begin valid_out<=0;if(valid_in)begin
buffer<={buffer[103:0],data_in};count<=count+1'b1;
case(count)
5:begin data_out<={buffer[119:0],data_in[23:16]};valid_out<=1;end
10:begin data_out<={buffer[111:0],data_in[23:8]};valid_out<=1;end
15:begin data_out<={buffer[103:0],data_in};valid_out<=1;end
endcase end end
end
endmodule
