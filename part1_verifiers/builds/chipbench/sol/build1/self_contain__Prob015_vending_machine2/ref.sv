module RefModule (input clk, input rst, input d1, input d2, input sel, output wire out1, output wire out2, output wire out3);

reg [5:0] amount;
wire [5:0] price=sel?5:3;
assign out1=rst&&!sel&&amount>=price;
assign out2=rst&&sel&&amount>=price;
assign out3=rst&&amount>price;
always @(posedge clk or negedge rst) begin
 if(!rst) amount<=0;
 else begin
  if(amount>=price) amount<=0;
  else if(d1) amount<=amount+1;
  else if(d2) amount<=amount+2;
 end
end
endmodule
