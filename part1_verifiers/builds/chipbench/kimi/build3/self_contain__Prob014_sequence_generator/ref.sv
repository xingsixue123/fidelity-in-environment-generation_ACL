module RefModule(input clk,rst_n,output logic data);
    logic[5:0] sequence_reg;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin sequence_reg<=6'b001011;data<=0;end
        else begin data<=sequence_reg[5];sequence_reg<={sequence_reg[4:0],sequence_reg[5]};end
    end
endmodule
