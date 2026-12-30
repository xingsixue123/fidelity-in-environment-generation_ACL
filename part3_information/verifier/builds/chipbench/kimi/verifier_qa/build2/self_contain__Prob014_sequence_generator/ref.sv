module RefModule(input clk,rst_n,output reg data);reg[5:0]seq_reg;
always @(posedge clk or negedge rst_n)if(!rst_n)begin data<=0;seq_reg<=6'b001011;end else begin data<=seq_reg[5];seq_reg<={seq_reg[4:0],seq_reg[5]};end endmodule
