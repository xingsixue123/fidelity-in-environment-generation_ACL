module RefModule(input logic clk,rst,d1,d2,sel,output logic out1,out2,out3);
    logic [7:0] amount;logic dispense;logic [7:0] price;
    always_comb begin
        price=sel?8'd5:8'd3;dispense=rst&&(amount>=price);
        out1=dispense&&!sel;out2=dispense&&sel;out3=dispense&&(amount>price);
    end
    always_ff @(posedge clk or negedge rst)begin
        if(!rst)amount<=0;
        else if(amount>=price)amount<=0;
        else if(d1)amount<=amount+1'b1;
        else if(d2)amount<=amount+2'd2;
    end
endmodule
