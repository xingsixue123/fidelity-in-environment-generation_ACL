module RefModule(input clk,rst,d1,d2,sel,output logic out1,out2,out3);
    logic[7:0] amount;wire dispense=rst&&(amount>=(sel?8'd5:8'd3));
    always_comb begin
        out1=dispense&&!sel;out2=dispense&&sel;
        out3=dispense&&(amount>(sel?8'd5:8'd3));
        if(!rst)begin out1=0;out2=0;out3=0;end
    end
    always @(posedge clk or negedge rst)begin
        if(!rst)amount<=0;
        else if(dispense)amount<=0;
        else if(d1)amount<=amount+1;
        else if(d2)amount<=amount+2;
    end
endmodule
