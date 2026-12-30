module RefModule(input wire clk,
input wire rst,
input wire d1,
input wire d2,
input wire sel,
output logic out1,
output logic out2,
output logic out3);
reg [4:0] amount;wire [4:0] price_=sel?5:3;always @* begin out1=rst && !sel && amount>=3;out2=rst && sel && amount>=5;out3=rst && amount>price_;end always @(posedge clk or negedge rst) if(!rst) amount<=0;else if(amount>=price_) amount<=0;else if(d1) amount<=amount+1'b1;else if(d2) amount<=amount+2'd2;
endmodule
