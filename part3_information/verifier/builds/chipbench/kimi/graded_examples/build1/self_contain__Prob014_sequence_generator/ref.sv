module RefModule(input clk,rst_n,output reg data);reg [5:0] shift;
 always @(posedge clk or negedge rst_n)begin if(!rst_n)begin shift<=6'b001011;data<=0;end else begin shift<={shift[4:0],shift[5]};data<=shift[5];end end
endmodule
