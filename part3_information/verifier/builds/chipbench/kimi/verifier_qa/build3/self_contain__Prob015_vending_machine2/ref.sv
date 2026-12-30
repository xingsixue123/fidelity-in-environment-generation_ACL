module RefModule(input clk,rst,d1,d2,sel,output reg out1,out2,out3);
    reg [3:0] amount;
    always @*begin
        out1=rst&&!sel&&(amount>=3);out2=rst&&sel&&(amount>=5);
        out3=(out1&&amount>3)||(out2&&amount>5);
    end
    always @(posedge clk or negedge rst)begin
        if(!rst)amount<=0;
        else if((!sel&&amount>=3)||(sel&&amount>=5))amount<=0;
        else if(d1)amount<=amount+1;
        else if(d2)amount<=amount+2;
    end
endmodule
