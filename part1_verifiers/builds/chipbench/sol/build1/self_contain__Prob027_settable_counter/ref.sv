module RefModule (input clk, input rst_n, input set, input [3:0] set_num, output reg zero, output reg [3:0] number);

reg [3:0] counter;

always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin counter<=0;number<=0;zero<=0;end
 else begin
  counter<=set?set_num:counter+1;
  number<=counter;
  zero<=counter==0;
 end
end
endmodule
