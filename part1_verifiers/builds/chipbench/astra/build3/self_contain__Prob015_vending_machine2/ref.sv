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
integer amount;wire [2:0] price=sel?5:3;
assign out1=rst && !sel && amount>=price;
assign out2=rst && sel && amount>=price;
assign out3=rst && amount>price;
always @(posedge clk or negedge rst)
if(!rst) amount<=0;
else if(amount>=price) amount<=0;
else if(d1) amount<=amount+1;
else if(d2) amount<=amount+2;
endmodule
