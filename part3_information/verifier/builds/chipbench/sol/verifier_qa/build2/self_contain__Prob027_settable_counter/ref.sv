module RefModule(clk,rst_n,set,set_num,zero,number);
input clk;input rst_n;input set;input [3:0] set_num;
output zero;output [3:0] number;
reg [3:0] count,number; reg zero; always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0; number<=0; zero<=0; end else begin count<=set?set_num:count+1'b1; number<=count; zero<=count==0; end
endmodule
