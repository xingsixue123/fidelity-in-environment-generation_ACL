// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst,
    input wire d1,
    input wire d2,
    input wire sel,
    output logic out1,
    output logic out2,
    output logic out3);
integer amount;wire sale=amount >= (sel?5:3);
assign out1=rst && !sel && sale;assign out2=rst && sel && sale;
assign out3=rst && amount > (sel?5:3);
always @(posedge clk or negedge rst) begin
  if(!rst) begin amount<=0; end
  else begin if(sale)amount<=0;else if(d1)amount<=amount+1;else if(d2)amount<=amount+2; end
end
endmodule
