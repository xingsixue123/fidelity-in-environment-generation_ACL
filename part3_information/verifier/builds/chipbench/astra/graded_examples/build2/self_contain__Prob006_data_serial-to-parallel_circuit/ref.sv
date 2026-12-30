// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_a,
    input wire data_a,
    output logic ready_a,
    output logic valid_b,
    output logic [5:0] data_b);
reg [5:0] bits;integer pos;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin ready_a<=0;valid_b<=0;data_b<=0;bits<=0;pos<=0; end
  else begin ready_a<=1;valid_b<=0;
if(valid_a && ready_a) begin
bits[pos]<=data_a;
if(pos==5)begin data_b<={data_a,bits[4:0]};valid_b<=1;pos<=0;end else pos<=pos+1;
end end
end
endmodule
