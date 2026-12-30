module RefModule(input clk,rst,d1,d2,sel,output reg out1,out2,out3);reg[15:0]amt;
always @*if(!rst)begin out1=0;out2=0;out3=0;end else if(!sel)begin out1=(amt>=3);out2=0;out3=(amt>3);end
else begin out1=0;out2=(amt>=5);out3=(amt>5);end
always @(posedge clk or negedge rst)if(!rst)amt<=0;else if((!sel&&amt>=3)||(sel&&amt>=5))amt<=0;
else if(d1)amt<=amt+1;else if(d2)amt<=amt+2;endmodule
