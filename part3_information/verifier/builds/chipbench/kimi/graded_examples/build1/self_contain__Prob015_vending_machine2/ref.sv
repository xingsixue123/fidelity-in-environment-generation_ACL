module RefModule(input clk,rst,d1,d2,sel,output reg out1,out2,out3);
 reg [15:0] amount;
 always @*begin
  if(!rst)begin out1=0;out2=0;out3=0;end
  else if(!sel)begin out1=(amount>=3);out2=0;out3=(amount>3);end
  else begin out1=0;out2=(amount>=5);out3=(amount>5);end
 end
 always @(posedge clk or negedge rst)begin
  if(!rst)amount<=0;
  else if((!sel&&amount>=3)||(sel&&amount>=5))amount<=0;
  else if(d1)amount<=amount+1;else if(d2)amount<=amount+2;
 end
endmodule
