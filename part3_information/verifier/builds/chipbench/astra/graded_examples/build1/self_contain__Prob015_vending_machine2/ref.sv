// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst,
  input wire d1,
  input wire d2,
  input wire sel,
  output logic out1,
  output logic out2,
  output logic out3
);
integer amount;wire [3:0] price=sel?5:3;
always @* begin out1=0;out2=0;out3=0;if(rst && amount>=price) begin out1=!sel;out2=sel;out3=amount>price;end end
always @(posedge clk or negedge rst) if(!rst) amount<=0;else if(amount>=price) amount<=0;else if(d1) amount<=amount+1;else if(d2) amount<=amount+2;
endmodule
