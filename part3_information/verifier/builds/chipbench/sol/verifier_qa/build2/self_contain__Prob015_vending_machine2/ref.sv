module RefModule(clk,rst,d1,d2,sel,out1,out2,out3);
input clk;input rst;input d1;input d2;input sel;
output out1;output out2;output out3;
reg [3:0] amount; wire vend = rst && amount >= (sel?5:3); wire out1=vend && !sel; wire out2=vend && sel; wire out3=vend && amount>(sel?5:3); always @(posedge clk or negedge rst) if(!rst) amount<=0; else if(vend) amount<=0; else if(d1) amount<=amount+1'b1; else if(d2) amount<=amount+2'd2;
endmodule
