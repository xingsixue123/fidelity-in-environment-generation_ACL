module RefModule(clk,rst,d1,d2,sel,out1,out2,out3);
input wire clk;
input wire rst;
input wire d1;
input wire d2;
input wire sel;
output wire out1;
output wire out2;
output wire out3;
reg [3:0] amount; wire sell=(sel?amount>=5:amount>=3); assign out1=rst&&!sel&&sell; assign out2=rst&&sel&&sell; assign out3=rst&&sell&&(sel?amount>5:amount>3); always @(posedge clk or negedge rst) if(!rst) amount<=0; else if(sell)amount<=0; else if(d1)amount<=amount+1'b1; else if(d2)amount<=amount+2'd2;
endmodule
