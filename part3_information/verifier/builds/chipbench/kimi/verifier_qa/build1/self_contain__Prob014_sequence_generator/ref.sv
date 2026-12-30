module RefModule(input clk,rst_n,output reg data);reg[5:0]s;always@(posedge clk or negedge rst_n)if(!rst_n)begin s<=6'b001011;data<=0;end else begin data<=s[5];s<={s[4:0],s[5]};end endmodule
