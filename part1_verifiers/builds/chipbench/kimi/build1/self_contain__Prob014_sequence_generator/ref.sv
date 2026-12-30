module RefModule(input logic clk,rst_n,output logic data);logic [5:0] seq_reg;
    always_ff @(posedge clk or negedge rst_n)begin if(!rst_n)begin seq_reg<=6'b001011;data<=0;end else begin data<=seq_reg[5];seq_reg<={seq_reg[4:0],seq_reg[5]};end end
endmodule
