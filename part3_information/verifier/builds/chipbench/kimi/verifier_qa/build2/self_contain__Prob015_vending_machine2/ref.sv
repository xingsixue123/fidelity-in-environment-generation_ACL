module RefModule(input clk,rst,d1,d2,sel,output out1,out2,out3);reg[3:0]amount;
wire sell1=!sel&&(amount>=3),sell2=sel&&(amount>=5);assign out1=rst&&sell1;assign out2=rst&&sell2;assign out3=rst&&((sell1&&amount>3)||(sell2&&amount>5));
always @(posedge clk or negedge rst)if(!rst)amount<=0;else if(sell1||sell2)amount<=0;else if(d1)amount<=amount+1;else if(d2)amount<=amount+2;endmodule
