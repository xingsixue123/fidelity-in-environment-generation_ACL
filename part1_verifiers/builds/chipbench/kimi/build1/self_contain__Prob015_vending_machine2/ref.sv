module RefModule(input logic clk,rst,d1,d2,sel,output logic out1,out2,out3);
    logic [3:0] amount;logic dispense;
    always_comb begin
        out1=rst&&!sel&&(amount>=3);out2=rst&&sel&&(amount>=5);dispense=out1||out2;
        out3=dispense&&((!sel&&amount>3)||(sel&&amount>5));
    end
    always_ff @(posedge clk or negedge rst)begin
        if(!rst)amount<=0;else if(dispense)amount<=0;else if(d1)amount<=amount+1'b1;else if(d2)amount<=amount+2;
    end
endmodule
