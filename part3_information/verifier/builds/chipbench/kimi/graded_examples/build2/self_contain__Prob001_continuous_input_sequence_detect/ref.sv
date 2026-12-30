module RefModule(input clk,rst_n,a,output reg match);reg[7:0]a_tem;
always @(posedge clk or negedge rst_n)if(!rst_n)begin a_tem<=0;match<=0;end
else begin match<=(a_tem==8'b01110001);a_tem<={a_tem[6:0],a};end endmodule
