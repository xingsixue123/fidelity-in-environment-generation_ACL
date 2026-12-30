module RefModule(input clk,rst_n,input[3:0]mul_a,mul_b,output reg[7:0]mul_out);reg[7:0]product;
always @(posedge clk or negedge rst_n)if(!rst_n)begin product<=0;mul_out<=0;end else begin product<=mul_a*mul_b;mul_out<=product;end endmodule
